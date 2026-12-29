<template>
  <!-- 地图集式的平面地球：缓慢自转，可拖动，可被外框裁切；主办过会议的国家涂深色，红点为主办 2 场及以上的国家。只填颜色，不画国界 -->
  <div ref="rootRef" class="earth" :class="{ dragging }" role="group" :aria-label="label"
    @pointerdown="onDown" @pointermove="onMove" @pointerup="onUp" @pointercancel="onUp" @pointerleave="over = false">
    <canvas ref="canvasRef" aria-hidden="true"></canvas>
    <div v-if="failed" class="plain" aria-hidden="true"></div>
    <canvas v-if="routes.length" ref="roadRef" aria-hidden="true"></canvas>
    <button v-for="m in markers" :key="m.id" :ref="(el) => setPin(m.id, el)" type="button" class="pin"
      :class="{ major: m.major, on: selected === m.id }" :aria-pressed="selected === m.id"
      :aria-label="`${m.city}，${m.country}主办 ${m.count} 场`" @click="emit('select', m)"
      @pointerenter="hover(m)" @pointerleave="hover(null)" @focus="reveal(m); hover(m)" @blur="hover(null)">
      <b class="leader"></b><i></i><span>{{ m.city }}</span>
    </button>
    <div v-if="hovered && !dragging && $slots.detail" ref="detailRef" class="detail" role="status"><slot name="detail" :marker="hovered" /></div>
    <button v-if="moved" type="button" class="home" @click="reset">回到初始视角</button>
  </div>
</template>

<script setup>
import { nextTick, onBeforeUnmount, onMounted, ref, shallowRef, watch } from 'vue'
import landUrl from '@/assets/earth/land.webp'
import countryUrl from '@/assets/earth/countries.webp'
import { COUNTRY_IDS } from '@/utils/countryIds'

const props = defineProps({
  /** [{ id, city, country, at: [经度, 纬度], major, count }]，major 为该国主办 2 场及以上，常显城市名 */
  markers: { type: Array, default: () => [] },
  /** 各国主办场次 { 三位国家代码: 场次 }，决定陆地深浅 */
  hosts: { type: Object, default: () => ({}) },
  selected: { type: String, default: '' },
  home: { type: Array, default: () => [82, 0] },
  /** 发光路线 [{ id, kind: 'land' | 'sea', points: [[经度, 纬度]] }] */
  routes: { type: Array, default: () => [] },
  /** 是否自转。指针停在球上、拖动或选中城市时自动停住 */
  spin: { type: Boolean, default: false },
  label: { type: String, default: '主办城市地球仪，可拖动旋转' }
})
const emit = defineEmits(['select'])

const RADIUS = 0.46 // 球半径占容器边长的比例，四周留给标签
const RAD = Math.PI / 180
const reduced = window.matchMedia('(prefers-reduced-motion: reduce)')
const wrap = (deg) => ((deg + 180) % 360 + 360) % 360 - 180
const clamp = (v, lo, hi) => Math.min(hi, Math.max(lo, v))

const rootRef = ref(null)
const canvasRef = ref(null)
const roadRef = ref(null)
const failed = ref(false)
const dragging = ref(false)
const moved = ref(false)
let alive = true
const view = { lng: props.home[0], lat: props.home[1] }

// ---------- 球面：片元着色器逐像素做正射投影，再查该处是海、陆还是主办国 ----------
const VERT = 'attribute vec2 p;varying vec2 v;void main(){v=p;gl_Position=vec4(p,0.,1.);}'
const FRAG = `#extension GL_OES_standard_derivatives : enable
precision highp float;varying vec2 v;uniform sampler2D map;uniform vec2 eye;uniform float px;
const float R=${(RADIUS * 2).toFixed(3)};const float PI=3.14159265;const float STEP=PI/12.;
uniform vec3 SEA;uniform vec3 LAND;uniform vec3 HOST;uniform vec3 MAJOR;uniform vec3 GRID;uniform vec3 RIM;
float line(float a){float d=abs(fract(a/STEP+.5)-.5)*STEP;return 1.-smoothstep(.3,1.3,d/max(fwidth(a),1e-5));}
void main(){vec2 q=v/R;float r=length(q);float edge=clamp((1.-r)*R/px+.5,0.,1.);if(edge<=0.){gl_FragColor=vec4(0.);return;}
float z=sqrt(max(0.,1.-r*r));float s=sin(eye.y),c=cos(eye.y);
float lat=asin(clamp(z*s+q.y*c,-1.,1.));float turn=atan(q.x,z*c-q.y*s);float lng=eye.x+turn;
vec3 t=texture2D(map,vec2(fract(lng/(2.*PI)+.5),.5-lat/PI)).rgb;vec3 k=smoothstep(.36,.64,t);
float grid=max(line(lat),line(lng)*step(abs(lat),1.32))*smoothstep(.05,.4,z);
vec3 col=mix(SEA,mix(mix(LAND,HOST,k.g),MAJOR,k.b),k.r);col=mix(col,GRID,grid*mix(.36,.1,k.g));
float lit=dot(vec3(q,z),vec3(-.5,.34,.8));col*=mix(.8,1.,smoothstep(-.2,.52,lit));
col=mix(col,RIM,smoothstep(2.2,.8,(1.-r)*R/px));gl_FragColor=vec4(col*edge,edge);}`

let gl = null
let uniforms = null
let ready = false
const setup = () => {
  gl = canvasRef.value.getContext('webgl', { alpha: true, premultipliedAlpha: true, antialias: false })
  if (!gl || !gl.getExtension('OES_standard_derivatives')) return false
  const program = gl.createProgram()
  for (const [type, source] of [[gl.VERTEX_SHADER, VERT], [gl.FRAGMENT_SHADER, FRAG]]) {
    const shader = gl.createShader(type)
    gl.shaderSource(shader, source)
    gl.compileShader(shader)
    if (!gl.getShaderParameter(shader, gl.COMPILE_STATUS)) return false
    gl.attachShader(program, shader)
  }
  gl.linkProgram(program)
  if (!gl.getProgramParameter(program, gl.LINK_STATUS)) return false
  gl.useProgram(program)
  gl.bindBuffer(gl.ARRAY_BUFFER, gl.createBuffer())
  gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 3, -1, -1, 3]), gl.STATIC_DRAW)
  const at = gl.getAttribLocation(program, 'p')
  gl.enableVertexAttribArray(at)
  gl.vertexAttribPointer(at, 2, gl.FLOAT, false, 0, 0)
  uniforms = { eye: gl.getUniformLocation(program, 'eye'), px: gl.getUniformLocation(program, 'px') }
  for (const name of ['SEA', 'LAND', 'HOST', 'MAJOR', 'GRID', 'RIM']) uniforms[name] = gl.getUniformLocation(program, name)
  return true
}
// 纹理三个通道依次为：陆地、主办国、主办 2 场及以上。主办国随数据变化，变了就重新填色
let ground = null // { width, height, land, country }
const pixels = (image, width) => {
  const canvas = Object.assign(document.createElement('canvas'), { width, height: width / 2 })
  const ctx = canvas.getContext('2d', { willReadFrequently: true })
  ctx.imageSmoothingEnabled = false // 国家编号不能插值
  ctx.drawImage(image, 0, 0, width, width / 2)
  return ctx.getImageData(0, 0, width, width / 2).data
}
const loadTexture = async () => {
  const [land, country] = [landUrl, countryUrl].map((src) => Object.assign(new Image(), { src }))
  await Promise.all([land.decode(), country.decode()])
  if (!alive || !gl) return
  const width = Math.min(land.naturalWidth, gl.getParameter(gl.MAX_TEXTURE_SIZE))
  ground = { width, height: width / 2, land: pixels(land, width), country: pixels(country, width) }
  gl.bindTexture(gl.TEXTURE_2D, gl.createTexture())
  // 不用多级纹理：经度 180° 处相邻像素坐标突变，会在球面上留下一条缝
  gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR)
  gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.LINEAR)
  gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.REPEAT)
  gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE)
  paint()
}
const paint = () => {
  if (!ground || !gl) return
  const { width, height, land, country } = ground
  const level = new Uint8Array(256)
  for (const [iso, n] of Object.entries(props.hosts)) if (COUNTRY_IDS[iso]) level[COUNTRY_IDS[iso]] = Math.min(2, n)
  const data = new Uint8Array(width * height * 4)
  for (let i = 0; i < data.length; i += 4) {
    const n = level[country[i]]
    data[i] = land[i]
    data[i + 1] = n > 0 ? 255 : 0
    data[i + 2] = n > 1 ? 255 : 0
    data[i + 3] = 255
  }
  gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, width, height, 0, gl.RGBA, gl.UNSIGNED_BYTE, data)
  ready = true
  draw()
}
watch(() => JSON.stringify(props.hosts), paint)

// ---------- 城市标签 ----------
const pins = new Map()
const setPin = (id, el) => (el ? pins.set(id, el) : pins.delete(id))
// 标签先试这一侧，其余城市朝右标
const LEFT = new Set(['北京', '深圳', '新德里', '阿斯塔纳'])
const place = (at) => {
  const l = (at[0] - view.lng) * RAD
  const p = at[1] * RAD
  const c = view.lat * RAD
  return {
    x: Math.cos(p) * Math.sin(l),
    y: Math.cos(c) * Math.sin(p) - Math.sin(c) * Math.cos(p) * Math.cos(l),
    z: Math.sin(c) * Math.sin(p) + Math.cos(c) * Math.cos(p) * Math.cos(l)
  }
}
// 外框（父元素）可能只露出地球的一部分，换算成地球自身坐标
const frame = () => {
  const own = rootRef.value.getBoundingClientRect()
  const box = rootRef.value.parentElement.getBoundingClientRect()
  return { l: box.left - own.left, r: box.right - own.left, t: box.top - own.top, b: box.bottom - own.top }
}
// 外框里标了 data-clear 的浮层（图例、按钮），圆点和标签都要让开
const blocks = () => {
  const own = rootRef.value.getBoundingClientRect()
  return [...rootRef.value.parentElement.querySelectorAll('[data-clear]')].map((el) => {
    const r = el.getBoundingClientRect()
    return { l: r.left - own.left, r: r.right - own.left, t: r.top - own.top, b: r.bottom - own.top }
  })
}
let roadDots = []
let drag = null
const widths = new Map()
// 标签的候选位置：先左右平放，放不下再上下错开并引一条细线
const SLOTS = [[0, 0], [1, 0], [0, -21], [0, 21], [1, -21], [1, 21], [0, -36], [0, 36], [1, -36], [1, 36]]
const slots = new Map() // 每个城市上一帧用的位置
const layoutPins = (moving) => {
  const size = rootRef.value.clientWidth
  const seen = frame()
  const shown = []
  const covers = blocks()
  for (const m of props.markers) {
    const el = pins.get(m.id)
    if (!el) continue
    const q = place(m.at)
    const x = size * (0.5 + q.x * RADIUS)
    const y = size * (0.5 - q.y * RADIUS)
    const front = q.z > 0.1 && x > seen.l + 8 && x < seen.r - 8 && y > seen.t + 16 && y < seen.b - 16
      && !covers.some((c) => x > c.l - 6 && x < c.r + 6 && y > c.t - 6 && y < c.b + 6)
    el.classList.toggle('back', !front)
    el.style.transform = `translate(${x.toFixed(1)}px, ${y.toFixed(1)}px)`
    if (!front) { slots.delete(m.id); continue }
    if (!widths.has(m.city)) widths.set(m.city, el.lastElementChild.offsetWidth)
    shown.push({ m, el, x, y, w: widths.get(m.city) })
  }
  const dots = shown.map((s) => ({ s, l: s.x - 9, r: s.x + 9, t: s.y - 9, b: s.y + 9 }))
  const taken = [...covers]
  const hits = (a, list) => list.some((b) => b.s !== a.s && a.l < b.r && a.r > b.l && a.t < b.b && a.b > b.t)
  const rank = (s) => (s.m.id === props.selected ? 2 : 0) + (['北京', '西安'].includes(s.m.city) ? 1 : 0) + (moving && slots.has(s.m.id) ? 0.5 : 0)
  const order = [...shown].sort((a, b) => rank(b) - rank(a) || b.m.count - a.m.count)
  for (const s of order) {
    // 只主办过 1 场的国家不常显城市名，悬停或选中时才出现，也不占位置
    const quiet = !s.m.major && s.m.id !== props.selected
    const first = LEFT.has(s.m.city) ? 1 : 0
    const box = ([flip, dy], slot) => {
      const left = (first ^ flip) === 1
      const gap = dy ? 20 : 12
      const l = left ? s.x - gap - s.w : s.x + gap
      return { s, slot, left, dy, gap, l: l - 3, r: l + s.w + 3, t: s.y + dy - 15, b: s.y + dy + 15 }
    }
    // 在放得下的位置里，挑压住路线最少的
    const free = SLOTS.map(box).filter((b) => b.l > seen.l && b.r < seen.r && b.t > seen.t && b.b < seen.b && !hits(b, taken) && !hits(b, dots))
    for (const b of free) b.over = roadDots.filter(([x, y]) => x > b.l && x < b.r && y > b.t && y < b.b).length
    // 转动时尽量留在原来的位置，标签才不会左右乱跳
    const kept = moving && free.find((b) => b.slot === slots.get(s.m.id))
    const spot = kept || free.sort((a, b) => a.over - b.over)[0]
    spot ? slots.set(s.m.id, spot.slot) : slots.delete(s.m.id)
    s.el.classList.toggle('mute', !spot || quiet)
    const use = spot || box([0, 0])
    s.el.classList.toggle('left', use.left)
    s.el.style.setProperty('--gap', use.gap + 'px')
    s.el.style.setProperty('--dy', use.dy + 'px')
    s.el.style.setProperty('--len', (use.dy ? Math.hypot(use.gap, use.dy) : 0) + 'px')
    s.el.style.setProperty('--turn', Math.atan2(use.dy, use.left ? -use.gap : use.gap) + 'rad')
    if (spot && !quiet) taken.push(spot)
  }
  layoutDetail()
}

// ---------- 悬停卡片：贴着圆点，靠右的城市向左展开 ----------
const hovered = shallowRef(null)
const detailRef = ref(null)
const hover = (m) => {
  if (drag) return
  hovered.value = m
  nextTick(layoutDetail)
}
const layoutDetail = () => {
  const card = detailRef.value
  if (!card || !hovered.value) return
  const size = rootRef.value.clientWidth
  const q = place(hovered.value.at)
  const x = size * (0.5 + q.x * RADIUS)
  const y = size * (0.5 - q.y * RADIUS)
  const w = card.offsetWidth
  const h = card.offsetHeight
  const seen = frame()
  // 优先放在圆点左侧，不挡住东侧密集的城市；城市名也在这一侧时，让到名字外面
  const pin = pins.get(hovered.value.id)
  const name = pin && !pin.classList.contains('mute') ? (widths.get(hovered.value.city) || 0) + 24 : 16
  const west = x - w - (pin?.classList.contains('left') ? name : 16)
  const left = west > seen.l ? west : Math.min(x + (pin?.classList.contains('left') ? 16 : name), seen.r - w - 12)
  const top = clamp(y - h / 2, seen.t + 12, seen.b - h - 12)
  card.style.transform = `translate(${left.toFixed(1)}px, ${top.toFixed(1)}px)`
}

const draw = (moving = false) => {
  const canvas = canvasRef.value
  if (!canvas || !alive) return
  moved.value = !props.spin && Math.hypot(wrap(view.lng - props.home[0]), view.lat - props.home[1]) > 1
  drawRoads()
  layoutPins(moving)
  if (!gl || !ready) return
  gl.viewport(0, 0, canvas.width, canvas.height)
  gl.uniform2f(uniforms.eye, view.lng * RAD, view.lat * RAD)
  gl.uniform1f(uniforms.px, 2 / canvas.width)
  // 海、陆、经纬线与边缘的颜色取自样式变量
  const css = getComputedStyle(rootRef.value)
  for (const name of ['SEA', 'LAND', 'HOST', 'MAJOR', 'GRID', 'RIM']) {
    const hex = css.getPropertyValue('--globe-' + name.toLowerCase()).trim()
    gl.uniform3f(uniforms[name], ...[1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16) / 255))
  }
  gl.drawArrays(gl.TRIANGLES, 0, 3)
}

// ---------- 发光路线 ----------
const unit = ([lng, lat]) => [Math.cos(lat * RAD) * Math.cos(lng * RAD), Math.cos(lat * RAD) * Math.sin(lng * RAD), Math.sin(lat * RAD)]
const norm = (v) => { const n = Math.hypot(...v); return v.map((c) => c / n) }
// 途经点之间用样条连成平滑曲线，再贴回球面，按弧长等距取点，光点才会匀速
const smooth = (points) => {
  const p = points.map(unit)
  const dense = []
  for (let i = 0; i < p.length - 1; i++) {
    const [a, b, c, d] = [p[i - 1] || p[i], p[i], p[i + 1], p[i + 2] || p[i + 1]]
    for (let k = 0; k < 24; k++) {
      const t = k / 24
      dense.push(norm([0, 1, 2].map((j) => 0.5 * (2 * b[j] + (c[j] - a[j]) * t + (2 * a[j] - 5 * b[j] + 4 * c[j] - d[j]) * t * t + (3 * b[j] - a[j] - 3 * c[j] + d[j]) * t ** 3))))
    }
  }
  dense.push(p.at(-1))
  const out = [dense[0]]
  let left = 0.008
  for (let i = 1; i < dense.length; i++) {
    const gap = Math.hypot(...dense[i].map((v, j) => v - dense[i - 1][j]))
    left -= gap
    if (left <= 0) { out.push(dense[i]); left = 0.008 }
  }
  return out
}
let roads = []
watch(() => props.routes, (list) => {
  roads = list.map((r) => ({ kind: r.kind, branch: r.branch, line: smooth(r.points) }))
  nextTick(() => { resize(); play() })
}, { immediate: true })

let clock = 0.62 // 减弱动态效果时，光点停在这个位置
const drawRoads = (track = true) => {
  if (track) roadDots = []
  const canvas = roadRef.value
  if (!canvas?.width) return
  const ctx = canvas.getContext('2d')
  const size = canvas.width
  const k = size / rootRef.value.clientWidth
  const [cl, sl, cp, sp] = [Math.cos(view.lng * RAD), Math.sin(view.lng * RAD), Math.cos(view.lat * RAD), Math.sin(view.lat * RAD)]
  const project = ([x, y, z]) => {
    const e = x * cl + y * sl
    return [size * (0.5 + (y * cl - x * sl) * RADIUS), size * (0.5 - (cp * z - sp * e) * RADIUS), sp * z + cp * e]
  }
  ctx.clearRect(0, 0, size, size)
  ctx.lineCap = ctx.lineJoin = 'round'
  const css = getComputedStyle(rootRef.value)
  const glow = css.getPropertyValue('--road-glow').trim()
  const core = { land: css.getPropertyValue('--road-land').trim(), sea: css.getPropertyValue('--road-sea').trim() }
  const spark = css.getPropertyValue('--road-spark').trim()
  const clear = glow + '00'
  for (const road of roads) {
    const pts = road.line.map(project)
    if (track) for (let i = 0; i < pts.length; i += 2) if (pts[i][2] > 0.02) roadDots.push([pts[i][0] / k, pts[i][1] / k])
    const sea = road.kind === 'sea'
    const trace = (from, to) => {
      ctx.beginPath()
      let pen = false
      for (let i = Math.max(0, from); i <= Math.min(pts.length - 1, to); i++) {
        const [x, y, z] = pts[i]
        if (z < 0.02) { pen = false; continue }
        pen ? ctx.lineTo(x, y) : ctx.moveTo(x, y)
        pen = true
      }
    }
    // 末端一段沿走向渐隐，像光散开，不会突然断掉
    const end = pts.length - 1
    const cut = end - Math.min(26, Math.round(end * 0.4))
    const fade = (from, to, a = cut, b = end) => {
      const g = ctx.createLinearGradient(pts[a][0], pts[a][1], pts[b][0], pts[b][1])
      g.addColorStop(0, from); g.addColorStop(1, to)
      return g
    }
    // 支线的柔光从主线上渐起，岔口才不会叠出一块亮斑
    const rise = road.branch ? Math.min(14, cut) : 0
    const parts = [[rise, cut, (c) => c], [cut, end, (c) => fade(c, c + '00')]]
    if (rise) parts.unshift([0, rise, (c) => fade(c + '00', c, 0, rise)])
    // 由宽到窄叠出一圈淡淡的柔光
    ctx.lineCap = 'butt'
    ctx.globalAlpha = 0.068
    for (const [from, to, paintOf] of parts) {
      trace(from, to)
      ctx.strokeStyle = paintOf(glow)
      for (let w = 17; w > 3; w -= 2) { ctx.lineWidth = w * k; ctx.stroke() }
    }
    ctx.globalAlpha = 1
    const color = core[road.kind]
    if (sea) {
      // 海路是细密的圆点，与陆路区分
      ctx.lineCap = 'round'
      ctx.setLineDash([0, 6.2 * k])
      ctx.lineWidth = 2.6 * k
      trace(0, cut); ctx.strokeStyle = color; ctx.stroke()
      // 接着前一段的节奏继续点
      let run = 0
      for (let i = 1; i <= cut; i++) if (pts[i - 1][2] >= 0.02 && pts[i][2] >= 0.02) run += Math.hypot(pts[i][0] - pts[i - 1][0], pts[i][1] - pts[i - 1][1])
      ctx.lineDashOffset = run
      trace(cut, end); ctx.strokeStyle = fade(color, color + '00'); ctx.stroke()
      ctx.lineDashOffset = 0
      ctx.setLineDash([])
    } else {
      trace(0, cut); ctx.strokeStyle = color; ctx.lineWidth = 2.1 * k; ctx.stroke()
      // 末端收细：把线画成一个渐窄的条形
      if (pts[cut][2] > 0.02 && pts[end][2] > 0.02) {
        const left = []
        const right = []
        for (let i = cut; i <= end; i++) {
          const [a, b] = [pts[Math.max(cut, i - 1)], pts[Math.min(end, i + 1)]]
          const [dx, dy] = [b[0] - a[0], b[1] - a[1]]
          const half = (1.05 * k * (1 - 0.75 * (i - cut) / (end - cut))) / (Math.hypot(dx, dy) || 1)
          left.push([pts[i][0] - dy * half, pts[i][1] + dx * half])
          right.unshift([pts[i][0] + dy * half, pts[i][1] - dx * half])
        }
        ctx.beginPath()
        left.concat(right).forEach(([x, y], i) => (i ? ctx.lineTo(x, y) : ctx.moveTo(x, y)))
        ctx.fillStyle = fade(color, color + '00'); ctx.fill()
      }
    }
    // 沿路移动的光点：很小，后面拖一条由淡到亮的长尾巴
    const n = Math.max(1, Math.round(pts.length / 130))
    ctx.lineCap = 'round'
    for (let j = 0; j < n; j++) {
      const head = Math.floor(((clock + j / n) % 1) * (pts.length + 34))
      const dim = clamp((end + 4 - head) / 26, 0, 1) // 走到末端时随路线一起淡出
      ctx.strokeStyle = spark
      ctx.lineWidth = 1.9 * k
      for (let t = 8; t > 0; t--) {
        if (head - t * 4 >= end) continue
        trace(head - t * 4, head)
        ctx.globalAlpha = 0.13 * Math.max(dim, 0.25); ctx.stroke()
      }
      ctx.globalAlpha = dim
      const tip = pts[head]
      if (!tip || tip[2] < 0.02) { ctx.globalAlpha = 1; continue }
      const halo = ctx.createRadialGradient(tip[0], tip[1], 0, tip[0], tip[1], 8 * k)
      halo.addColorStop(0, spark); halo.addColorStop(0.2, core.land); halo.addColorStop(0.45, glow + '99'); halo.addColorStop(1, clear)
      ctx.fillStyle = halo
      ctx.beginPath(); ctx.arc(tip[0], tip[1], 8 * k, 0, 7); ctx.fill()
      ctx.globalAlpha = 1
    }
  }
}
let beat = 0
let last = 0
const play = () => {
  cancelAnimationFrame(beat)
  if (!alive || !(props.spin || (roads.length && !reduced.matches))) return
  const tick = (now) => {
    // 每秒约 30 帧足够顺滑；页面不可见时浏览器会自动停下
    if (now - last > 32) {
      const dt = Math.min(100, now - last)
      last = now
      if (!reduced.matches) clock = (clock + dt / 14000) % 1
      spinBy(dt, now) ? draw(true) : drawRoads(false)
    }
    beat = requestAnimationFrame(tick)
  }
  beat = requestAnimationFrame(tick)
}

// ---------- 自转 ----------
let over = false // 指针停在球面上
let busy = false // 镜头正在飞行或惯性滑行
let rest = 0 // 这个时刻之前先不转
let speed = 0 // 度/秒
const spinBy = (dt, now) => {
  const hold = !props.spin || over || drag || busy || hovered.value || props.selected || now < rest
  // 路线所在的半球转得慢，看得清；转到太平洋和美洲一侧时快一些
  const away = clamp((Math.abs(wrap(view.lng - 82)) - 50) / 50, 0, 1)
  const goal = hold ? 0 : 2.6 + 6.4 * away * away * (3 - 2 * away)
  speed += (goal - speed) * (1 - Math.exp(-dt / (hold ? 140 : 700)))
  if (speed < 0.03) { speed = 0; return false }
  view.lng = wrap(view.lng - speed * dt / 1000) // 与真实地球同向，自西向东
  if (!hold) view.lat += (props.home[1] - view.lat) * (1 - Math.exp(-dt / 2600)) // 拖歪了会慢慢扶正
  return true
}
watch(() => props.spin, () => { play(); draw() })

// ---------- 镜头 ----------
let raf = 0
const flyTo = (lng, lat) => {
  cancelAnimationFrame(raf)
  const from = { ...view }
  const dLng = ((lng - view.lng + 540) % 360 + 360) % 360 - 180
  const dLat = clamp(lat, -75, 75) - view.lat
  busy = false
  if (Math.hypot(dLng, dLat) < 0.5) return
  busy = true
  const time = reduced.matches ? 0 : 600 + Math.min(600, Math.hypot(dLng, dLat) * 4)
  const start = performance.now()
  const step = (now) => {
    const t = time ? clamp((now - start) / time, 0, 1) : 1
    const e = 1 - (1 - t) ** 3
    view.lng = from.lng + dLng * e
    view.lat = from.lat + dLat * e
    draw()
    if (t < 1) raf = requestAnimationFrame(step)
    else busy = false
  }
  raf = requestAnimationFrame(step)
}
const reset = () => flyTo(...props.home)
// 外框只露出上半球时，目标点要落在露出部分的中间，镜头需相应下移
const focus = (at) => {
  const seen = frame()
  const size = rootRef.value.clientWidth
  const middle = (0.5 - (Math.max(0, seen.t) + Math.min(size, seen.b)) / 2 / size) / RADIUS
  flyTo(at[0], at[1] - Math.asin(clamp(middle, -0.8, 0.8)) / RAD)
}
// 用键盘走到背面的城市时，把它转到正面
const reveal = (m) => { if (!drag && pins.get(m.id)?.classList.contains('back')) focus(m.at) }

const onDown = (e) => {
  if (e.button || e.target.closest('button')) return
  const r = rootRef.value.getBoundingClientRect()
  if (Math.hypot(e.clientX - r.left - r.width / 2, e.clientY - r.top - r.height / 2) > r.width * RADIUS) return
  cancelAnimationFrame(raf)
  busy = false
  rootRef.value.setPointerCapture(e.pointerId)
  drag = { x: e.clientX, y: e.clientY, vx: 0, vy: 0, at: performance.now() }
  dragging.value = true
}
const turn = (dx, dy) => {
  const k = 57.3 / (rootRef.value.clientWidth * RADIUS)
  view.lng -= dx * k
  view.lat = clamp(view.lat + dy * k, -75, 75)
  draw()
}
const onMove = (e) => {
  if (e.pointerType === 'mouse') {
    const r = rootRef.value.getBoundingClientRect()
    over = Math.hypot(e.clientX - r.left - r.width / 2, e.clientY - r.top - r.height / 2) < r.width * RADIUS
  }
  if (!drag) return
  const now = performance.now()
  const dx = e.clientX - drag.x
  const dy = e.clientY - drag.y
  const dt = Math.max(1, now - drag.at)
  Object.assign(drag, { x: e.clientX, y: e.clientY, vx: dx / dt, vy: dy / dt, at: now })
  turn(dx, dy)
}
const onUp = () => {
  if (!drag) return
  let { vx, vy } = drag
  const idle = performance.now() - drag.at
  drag = null
  dragging.value = false
  rest = performance.now() + 900
  if (reduced.matches || idle > 60) return
  let last = performance.now()
  const glide = (now) => {
    const dt = Math.min(40, now - last)
    last = now
    vx *= Math.exp(-dt / 260)
    vy *= Math.exp(-dt / 260)
    turn(vx * dt, vy * dt)
    if (Math.hypot(vx, vy) > 0.02) raf = requestAnimationFrame(glide)
    else busy = false
  }
  busy = true
  raf = requestAnimationFrame(glide)
}

// ---------- 生命周期 ----------
let observer
function resize() {
  const canvas = canvasRef.value
  if (!canvas) return
  const side = Math.round(canvas.clientWidth * Math.min(window.devicePixelRatio || 1, 2))
  if (!side) return
  for (const c of [canvas, roadRef.value]) if (c && c.width !== side) c.width = c.height = side
  draw()
}
onMounted(() => {
  rest = performance.now() + 1500
  if (setup()) loadTexture().catch(() => (failed.value = true))
  else failed.value = true
  observer = new ResizeObserver(resize)
  observer.observe(rootRef.value)
  observer.observe(rootRef.value.parentElement)
  // 字体晚于首帧到达时，标签宽度会变，需重新排位
  document.fonts?.ready.then(() => { widths.clear(); draw() })
})
onBeforeUnmount(() => {
  alive = false
  cancelAnimationFrame(raf)
  cancelAnimationFrame(beat)
  observer?.disconnect()
  gl?.getExtension('WEBGL_lose_context')?.loseContext()
})
watch(() => [props.markers, props.selected], () => nextTick(draw))

defineExpose({ focus, reset })
</script>

<style scoped>
.earth { --globe-sea: #ebece7; --globe-land: #fcfdf8; --globe-host: #38393b; --globe-major: #0d0d0d; --globe-grid: #d3d4cf; --globe-rim: #c9cac5; --road-glow: #ffb03a; --road-land: #f59a26; --road-sea: #f08a1c; --road-spark: #fff3cf; position: relative; aspect-ratio: 1; cursor: grab; touch-action: pan-y; user-select: none; }
.earth.dragging { cursor: grabbing; }
canvas { position: absolute; inset: 0; width: 100%; height: 100%; }
/* 浏览器不支持 WebGL 时的退路 */
.plain { position: absolute; inset: 4%; border: 1px solid #9eabbd; border-radius: 50%; background: #f1f3f6; }
.pin { transition: opacity .3s; position: absolute; top: 0; left: 0; width: 0; height: 0; padding: 0; border: 0; background: none; color: #111c30; cursor: pointer; }
.pin i { position: absolute; top: -5px; left: -5px; width: 10px; height: 10px; border: 3px solid #111; border-radius: 50%; background: #fff; box-shadow: 0 0 0 1.5px #fff, 0 0 0 2.5px rgba(17, 28, 48, .4); transition: transform var(--dur-fast) var(--ease-out); }
.pin i::after { content: ''; position: absolute; inset: -12px; }
.pin span { position: absolute; top: calc(var(--dy, 0px) - 13px); left: var(--gap, 12px); height: 26px; padding: 0 8px; border: 1px solid #c3cad5; border-radius: 2px; background: #fff; font-size: 14px; font-weight: 500; line-height: 24px; white-space: nowrap; }
.pin span, .leader { transition: opacity .25s; }
.pin.left span { right: var(--gap, 12px); left: auto; }
.leader { position: absolute; top: -.5px; left: 0; width: var(--len, 0); height: 1px; background: #8794a8; transform: rotate(var(--turn, 0)); transform-origin: 0 50%; }
.pin.major i { top: -4px; left: -4px; width: 8px; height: 8px; border: 0; background: #e0371c; box-shadow: 0 0 0 2px #fff, 0 0 0 3px rgba(17, 28, 48, .35); }
.detail { position: absolute; top: 0; left: 0; z-index: 4; min-width: 216px; padding: 14px 16px; border: 1px solid #111c30; border-radius: 2px; background: #fff; color: var(--ink-1); box-shadow: 0 12px 32px rgba(17, 28, 48, .16); pointer-events: none; }
.pin.back { opacity: 0; pointer-events: none; }
.pin.mute span, .pin.mute .leader { opacity: 0; pointer-events: none; }
.pin:hover, .pin:focus-visible, .pin.on { z-index: 2; }
.pin:hover i, .pin.on i { transform: scale(1.25); }
.pin.mute:hover span, .pin.mute:focus-visible span, .pin.mute.on span { opacity: 1; }
.pin:hover span, .pin.on span { box-shadow: 0 2px 10px rgba(16, 28, 48, .28); }
.pin:focus-visible { outline: none; }
.pin:focus-visible span { outline: 2px solid var(--ink-1); outline-offset: 2px; }
.home { position: absolute; top: 7%; left: 50%; min-height: 34px; padding: 0 14px; border: 1px solid #111c30; border-radius: 2px; background: #fff; color: var(--ink-1); font-size: 14px; transform: translateX(-50%); cursor: pointer; }
.home:hover { background: #111c30; color: #fff; }
</style>
