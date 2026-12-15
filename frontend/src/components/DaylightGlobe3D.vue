<template>
  <div class="globe">
    <canvas
      ref="canvasRef"
      tabindex="0"
      role="application"
      aria-label="可旋转的三维地球仪，标出各场峰会的主办城市。拖动或按方向键旋转，按加减号缩放，按 0 复位。"
      @pointerdown="onPointerDown"
      @pointermove="onPointerMove"
      @pointerup="onPointerUp"
      @pointercancel="onPointerCancel"
      @pointerleave="onPointerLeave"
      @keydown="onKeydown"
      @focus="keyFocus = canvasRef.matches(':focus-visible')"
      @blur="keyFocus = false"
    ></canvas>
    <div ref="tipRef" class="tip" :class="{ on: tip }" aria-hidden="true">
      <template v-if="tip">
        <strong>{{ tip.city }}</strong>
        <span>{{ tip.country }}，{{ tip.count }} 场峰会</span>
      </template>
    </div>
  </div>
</template>

<script>
// 地图几何只下载并换算一次，失败不缓存，便于重试。
const RAD = Math.PI / 180
const TAU = Math.PI * 2
const SEAM = 179.99
const COAST = 1
const BORDER = 2

const clamp = (v, lo, hi) => Math.min(hi, Math.max(lo, v))
const unit = (lng, lat) => {
  const c = Math.cos(lat * RAD)
  return [c * Math.cos(lng * RAD), c * Math.sin(lng * RAD), Math.sin(lat * RAD)]
}
const makeCloud = (points) => {
  const n = points.length
  const xyz = new Float32Array(n * 3)
  points.forEach((p, i) => xyz.set(p, i * 3))
  return { n, xyz, x: new Float32Array(n), y: new Float32Array(n), z: new Float32Array(n) }
}

const buildLand = (features) => {
  const points = []
  const pen = []
  const rings = []
  const shapes = new Map()
  const key = ([x, y]) => `${x.toFixed(3)},${y.toFixed(3)}`
  const edgeKey = (a, b) => {
    const p = key(a)
    const q = key(b)
    return p < q ? `${p}|${q}` : `${q}|${p}`
  }
  const source = features.flatMap(({ properties, geometry }) => {
    const polygons = geometry.type === 'Polygon' ? [geometry.coordinates] : geometry.coordinates
    shapes.set(properties.name, polygons)
    return polygons.flat().map((ring) => ({ name: properties.name, ring }))
  })
  // 相邻两国共用的边是国界，只出现一次的边是海岸线
  const uses = new Map()
  for (const { ring } of source) {
    for (let i = 1; i < ring.length; i++) {
      const k = edgeKey(ring[i - 1], ring[i])
      uses.set(k, (uses.get(k) || 0) + 1)
    }
  }
  const drawn = new Set()
  for (const { name, ring } of source) {
    const start = points.length
    for (let i = 1; i < ring.length; i++) {
      const a = ring[i - 1]
      const b = ring[i]
      const k = edgeKey(a, b)
      let kind = uses.get(k) > 1 ? BORDER : COAST
      if ((Math.abs(a[0]) > SEAM && Math.abs(b[0]) > SEAM) || drawn.has(k)) kind = 0
      drawn.add(k)
      // 长边按经纬度细分，避免北纬 49° 这类边界在球面上被拉成直线
      const steps = Math.max(1, Math.ceil(Math.hypot(b[0] - a[0], b[1] - a[1]) / 3))
      for (let s = 0; s < steps; s++) {
        points.push(unit(a[0] + (b[0] - a[0]) * s / steps, a[1] + (b[1] - a[1]) * s / steps))
        pen.push(kind)
      }
    }
    points.push(unit(...ring[ring.length - 1]))
    pen.push(0)
    rings.push({ name, start, end: points.length })
  }
  return { ...makeCloud(points), pen: Uint8Array.from(pen), rings, shapes }
}

let pending = null
const fetchLand = () => {
  pending ??= fetch('/geo/world.json')
    .then((r) => {
      if (!r.ok) throw new Error(`world.json ${r.status}`)
      return r.json()
    })
    .then(({ features }) => buildLand(features))
    .catch((error) => {
      pending = null
      throw error
    })
  return pending
}

const grid = (() => {
  const points = []
  const pen = []
  const line = (n, at) => {
    for (let i = 0; i <= n; i++) {
      points.push(unit(...at(i / n)))
      pen.push(i < n ? 1 : 0)
    }
  }
  for (let lng = -180; lng < 180; lng += 15) line(40, (t) => [lng, -75 + 150 * t])
  for (let lat = -75; lat <= 75; lat += 15) line(90, (t) => [-180 + 360 * t, lat])
  return { ...makeCloud(points), pen: Uint8Array.from(pen) }
})()
</script>

<script setup>
import { onBeforeUnmount, onMounted, ref, shallowRef, watch } from 'vue'

const props = defineProps({
  /** 主办城市：[{ id, city, country, at: [经度, 纬度], count }] */
  markers: { type: Array, default: () => [] },
  /** 点亮的国家：[{ name: world.json 中的英文名, country, count }] */
  lands: { type: Array, default: () => [] },
  /** 航弧依次经过的坐标：[[经度, 纬度], ...] */
  route: { type: Array, default: () => [] },
  /** 当前选中的国家，与 markers、lands 的 country 对应 */
  selected: { type: String, default: '' },
  /** 球心向右偏移，占画布宽度的比例。给左侧浮卡让位 */
  shift: { type: Number, default: 0 },
  /** 默认朝向 [经度, 纬度] */
  home: { type: Array, default: () => [72, 20] }
})
const emit = defineEmits(['select', 'map-error'])

const INK = '#0b0b0c'
const GRAPHITE = '#2a2a2d'
const VERMILION = '#e63312'
const ZOOM_MAX = 2.4
const CRUISE = -0.003

const canvasRef = ref(null)
const tipRef = ref(null)
const tip = shallowRef(null)
const keyFocus = ref(false)
const reduced = window.matchMedia('(prefers-reduced-motion: reduce)')

const view = { lng: props.home[0], lat: props.home[1], zoom: 1, shift: 0, w: 0, h: 0, cx: 0, cy: 0, r: 0 }
const spin = { x: 0, y: 0 }
let land = null
let ctx = null
let zoomTo = 1
let pins = []
let arcs = []
let lit = new Map()
let groups = { plain: [], one: [], many: [] }
let flight = null
let drag = null
let pointer = null
let hoverPin = null
let hoverCountry = ''
let restUntil = 0
let routeBorn = 0
let wheelPassed = 0
let raf = 0
let last = 0
let onScreen = true
let alive = true
let resizer = null
let watcher = null

// ---------- 场景 ----------
const buildPins = () => {
  const counts = new Map(props.lands.map((l) => [l.country, l.count]))
  pins = props.markers.map((m) => ({ ...m, dir: unit(...m.at), major: (counts.get(m.country) || m.count) > 1 }))
  hoverPin = null
  tip.value = null
}
const buildGroups = () => {
  lit = new Map(props.lands.map((l) => [l.name, l]))
  groups = { plain: [], one: [], many: [] }
  for (const ring of land?.rings || []) {
    const host = lit.get(ring.name)
    groups[!host ? 'plain' : host.count > 1 ? 'many' : 'one'].push(ring)
  }
}
const buildArcs = () => {
  arcs = []
  for (let i = 1; i < props.route.length; i++) {
    const a = unit(...props.route[i - 1])
    const b = unit(...props.route[i])
    const angle = Math.acos(clamp(a[0] * b[0] + a[1] * b[1] + a[2] * b[2], -1, 1))
    if (angle < 0.01) continue
    const lift = 0.02 + 0.16 * angle / Math.PI
    arcs.push(makeCloud(Array.from({ length: 73 }, (_, j) => {
      const t = j / 72
      const p = Math.sin((1 - t) * angle) / Math.sin(angle)
      const q = Math.sin(t * angle) / Math.sin(angle)
      const r = 1 + lift * Math.sin(Math.PI * t)
      return [(a[0] * p + b[0] * q) * r, (a[1] * p + b[1] * q) * r, (a[2] * p + b[2] * q) * r]
    })))
  }
  routeBorn = performance.now()
}

// ---------- 正射投影：x 向右、y 向下、z 朝向观察者，球半径为 1 ----------
let sinL = 0
let cosL = 1
let sinP = 0
let cosP = 1
const aim = () => {
  sinL = Math.sin(view.lng * RAD)
  cosL = Math.cos(view.lng * RAD)
  sinP = Math.sin(view.lat * RAD)
  cosP = Math.cos(view.lat * RAD)
}
const turn = ([px, py, pz]) => {
  const d = cosL * px + sinL * py
  return [cosL * py - sinL * px, sinP * d - cosP * pz, sinP * pz + cosP * d]
}
const turnAll = ({ xyz, x, y, z, n }) => {
  for (let i = 0, j = 0; i < n; i++, j += 3) {
    const d = cosL * xyz[j] + sinL * xyz[j + 1]
    x[i] = cosL * xyz[j + 1] - sinL * xyz[j]
    y[i] = sinP * d - cosP * xyz[j + 2]
    z[i] = sinP * xyz[j + 2] + cosP * d
  }
}
const toLngLat = (sx, sy) => {
  const x = (sx - view.cx) / view.r
  const y = (sy - view.cy) / view.r
  const rr = x * x + y * y
  if (rr > 1) return null
  const z = Math.sqrt(1 - rr)
  const d = cosP * z + sinP * y
  return [Math.atan2(sinL * d + cosL * x, cosL * d - sinL * x) / RAD, Math.asin(clamp(sinP * z - cosP * y, -1, 1)) / RAD]
}

// ---------- 绘制 ----------
// 背面的点沿径向推到球缘。各国的张角都小于 90°，因此填充形状始终正确。
const addRing = ({ start, end }) => {
  const { x, y, z } = land
  let seen = false
  for (let i = start; i < end; i++) if (z[i] > 0) { seen = true; break }
  if (!seen) return
  const { cx, cy, r } = view
  for (let i = start; i < end; i++) {
    const k = z[i] >= 0 ? r : r / (Math.hypot(x[i], y[i]) || 1)
    if (i === start) ctx.moveTo(cx + x[i] * k, cy + y[i] * k)
    else ctx.lineTo(cx + x[i] * k, cy + y[i] * k)
  }
  ctx.closePath()
}
const fillRings = (rings, color) => {
  if (!rings.length) return
  ctx.beginPath()
  rings.forEach(addRing)
  ctx.fillStyle = color
  ctx.fill('evenodd')
}
const strokeLines = (cloud, kind, color, width) => {
  const { x, y, z, pen, n } = cloud
  const { cx, cy, r } = view
  let down = false
  ctx.beginPath()
  for (let i = 0; i < n - 1; i++) {
    if (pen[i] !== kind || z[i] < 0 || z[i + 1] < 0) { down = false; continue }
    if (!down) ctx.moveTo(cx + x[i] * r, cy + y[i] * r)
    ctx.lineTo(cx + x[i + 1] * r, cy + y[i + 1] * r)
    down = true
  }
  ctx.strokeStyle = color
  ctx.lineWidth = width
  ctx.stroke()
}
const radial = (x0, y0, r0, x1, y1, r1, stops) => {
  const g = ctx.createRadialGradient(x0, y0, r0, x1, y1, r1)
  for (const [at, color] of stops) g.addColorStop(at, color)
  return g
}
const fillDisc = (style) => {
  ctx.beginPath()
  ctx.arc(view.cx, view.cy, view.r, 0, TAU)
  ctx.fillStyle = style
  ctx.fill()
}

const drawShadow = () => {
  const { cx, cy, r } = view
  for (const [width, flat, alpha, drop] of [[1.02, 0.13, 0.1, 1.065], [0.5, 0.06, 0.2, 1.035]]) {
    ctx.save()
    ctx.translate(cx + r * 0.05, cy + r * drop)
    ctx.scale(1, flat / width)
    ctx.fillStyle = radial(0, 0, 0, 0, 0, r * width, [
      [0, `rgba(11,11,12,${alpha})`], [0.5, `rgba(11,11,12,${alpha * 0.42})`], [1, 'rgba(11,11,12,0)']
    ])
    ctx.beginPath()
    ctx.arc(0, 0, r * width, 0, TAU)
    ctx.fill()
    ctx.restore()
  }
}

const drawSphere = () => {
  const { cx, cy, r } = view
  drawShadow()
  // 左上自然顶光的漫反射
  fillDisc(radial(cx - r * 0.4, cy - r * 0.46, 0, cx - r * 0.12, cy - r * 0.14, r * 1.2, [
    [0, '#ffffff'], [0.3, '#f9f9f7'], [0.62, '#f1f2ee'], [1, '#dfe1dc']
  ]))
  turnAll(grid)
  strokeLines(grid, 1, 'rgba(11,11,12,.065)', 0.8)

  if (land) {
    turnAll(land)
    ctx.lineJoin = 'round'
    // 近岸一圈极淡的灰，让陆地像釉面浮雕一样微微凸起
    strokeLines(land, COAST, 'rgba(60,60,52,.055)', r * 0.016)
    fillRings(groups.plain, '#faf9f6')
    strokeLines(land, BORDER, '#dcdcd5', 0.7)
    fillRings(groups.one, GRAPHITE)
    fillRings(groups.many, INK)
    const picked = land.rings.filter((ring) => {
      const country = lit.get(ring.name)?.country
      return country && (country === props.selected || country === hoverCountry)
    })
    fillRings(picked, INK)
    strokeLines(land, COAST, '#c6c6bd', 0.8)
    // 相邻两个主办国之间仍需看得出国界
    ctx.save()
    ctx.beginPath()
    for (const ring of [...groups.one, ...groups.many]) addRing(ring)
    ctx.clip('evenodd')
    strokeLines(land, BORDER, 'rgba(255,255,255,.5)', 1)
    ctx.restore()
  }

  // 右下明暗交界与左上釉光
  fillDisc(radial(cx - r * 0.34, cy - r * 0.4, r * 0.72, cx - r * 0.2, cy - r * 0.24, r * 1.34, [
    [0, 'rgba(48,48,42,0)'], [0.6, 'rgba(48,48,42,.05)'], [1, 'rgba(48,48,42,.2)']
  ]))
  fillDisc(radial(cx - r * 0.42, cy - r * 0.5, 0, cx - r * 0.42, cy - r * 0.5, r * 0.85, [
    [0, 'rgba(255,255,255,.13)'], [1, 'rgba(255,255,255,0)']
  ]))
  ctx.beginPath()
  ctx.arc(cx, cy, r, 0, TAU)
  ctx.strokeStyle = 'rgba(11,11,12,.17)'
  ctx.lineWidth = 0.9
  ctx.stroke()
}

const trail = (cloud, from, to) => {
  const { x, y, z } = cloud
  const { cx, cy, r } = view
  let down = false
  ctx.beginPath()
  for (let i = from; i < to; i++) {
    // 绕到背面的一段只在球缘之外可见
    if (z[i] < 0 && x[i] * x[i] + y[i] * y[i] < 1) { down = false; continue }
    if (!down) ctx.moveTo(cx + x[i] * r, cy + y[i] * r)
    ctx.lineTo(cx + x[i + 1] * r, cy + y[i + 1] * r)
    down = true
  }
  ctx.stroke()
}
const drawArcs = (now) => {
  if (!arcs.length) return
  const still = reduced.matches
  const reveal = still ? arcs.length : (now - routeBorn - 250) / 170
  ctx.lineCap = 'butt'
  ctx.lineWidth = 1.1
  ctx.setLineDash([4, 4])
  arcs.forEach((cloud, i) => {
    const shown = clamp(reveal - i, 0, 1)
    if (!shown) return
    turnAll(cloud)
    // 虚线空隙处补白：浅色球面上看不出，经过深色主办国时航线仍然连贯
    ctx.lineDashOffset = 4
    ctx.strokeStyle = 'rgba(255,255,255,.75)'
    trail(cloud, 0, Math.round(72 * shown))
    ctx.lineDashOffset = 0
    ctx.strokeStyle = 'rgba(42,42,45,.72)'
    trail(cloud, 0, Math.round(72 * shown))
  })
  ctx.setLineDash([])
  // 一点朱红依次走完全程，指明会期先后
  if (still || reveal <= arcs.length) return
  const leg = ((now - routeBorn) / 2200) % arcs.length
  const cloud = arcs[Math.floor(leg)]
  const at = (leg % 1) * 72
  const i = Math.floor(at)
  ctx.lineCap = 'round'
  ctx.lineWidth = 1.5
  ctx.strokeStyle = 'rgba(230,51,18,.5)'
  trail(cloud, Math.max(0, i - 9), i)
  if (cloud.z[i] < 0 && cloud.x[i] ** 2 + cloud.y[i] ** 2 < 1) return
  const f = at - i
  ctx.beginPath()
  ctx.arc(view.cx + (cloud.x[i] + (cloud.x[i + 1] - cloud.x[i]) * f) * view.r, view.cy + (cloud.y[i] + (cloud.y[i + 1] - cloud.y[i]) * f) * view.r, 2.6, 0, TAU)
  ctx.fillStyle = VERMILION
  ctx.fill()
}

const drawPins = (now) => {
  const { cx, cy, r } = view
  ctx.textBaseline = 'middle'
  ctx.font = '600 12px "Helvetica Neue",Helvetica,Arial,"PingFang SC","Microsoft YaHei",sans-serif'
  const taken = []
  for (const pin of pins) {
    const [x, y, z] = turn(pin.dir)
    pin.x = cx + x * r
    pin.y = cy + y * r
    pin.z = z
    pin.seen = z > 0.05
  }
  for (const pin of pins) {
    if (!pin.seen) continue
    const chosen = pin.country === props.selected
    const red = pin.major || chosen
    const fade = clamp((pin.z - 0.05) / 0.2, 0, 1)
    const size = (red ? 5 : 3.2) + (pin === hoverPin ? 1.4 : 0)
    if (red && !reduced.matches) {
      const t = ((now / 2400) + pin.dir[0]) % 1
      const p = t < 0 ? t + 1 : t
      ctx.globalAlpha = fade * (1 - p) * (chosen ? 0.75 : 0.42)
      ctx.strokeStyle = VERMILION
      ctx.lineWidth = 1.3
      ctx.beginPath()
      ctx.arc(pin.x, pin.y, size + (chosen ? 19 : 12) * (1 - (1 - p) ** 3), 0, TAU)
      ctx.stroke()
    }
    ctx.globalAlpha = fade
    ctx.beginPath()
    ctx.arc(pin.x, pin.y, size + 1.7, 0, TAU)
    ctx.fillStyle = red ? '#fff' : INK
    ctx.fill()
    ctx.beginPath()
    ctx.arc(pin.x, pin.y, size, 0, TAU)
    ctx.fillStyle = red ? VERMILION : '#fff'
    ctx.fill()
  }
  // 城市名先试右侧，再试左侧，都会压字或压点就不写。重点主办国优先。
  for (const pin of [...pins].sort((a, b) => b.major - a.major)) {
    if (!pin.seen || pin === hoverPin || pin.z < 0.3) continue
    const wide = (pin.width ??= ctx.measureText(pin.city).width)
    const x = [pin.x + 11, pin.x - 11 - wide].find((left) => left > 4 && left + wide < view.w - 4 &&
      !taken.some((t) => Math.abs(t.y - pin.y) < 19 && left < t.x + t.wide + 10 && t.x < left + wide + 10) &&
      !pins.some((p) => p !== pin && p.seen && Math.abs(p.y - pin.y) < 15 && p.x > left - 8 && p.x < left + wide + 8))
    if (x === undefined) continue
    taken.push({ x, y: pin.y, wide })
    ctx.globalAlpha = clamp((pin.z - 0.3) / 0.15, 0, 1)
    ctx.fillStyle = 'rgba(255,255,255,.94)'
    ctx.beginPath()
    ctx.roundRect(x - 5, pin.y - 9.5, wide + 10, 19, 9.5)
    ctx.fill()
    ctx.fillStyle = INK
    ctx.fillText(pin.city, x, pin.y + 0.5)
  }
  ctx.globalAlpha = 1
}

const moveTip = () => {
  const show = hoverPin?.seen ? hoverPin : null
  if (tip.value !== show) tip.value = show
  if (show && tipRef.value) {
    const x = clamp(show.x, 84, view.w - 84)
    tipRef.value.style.transform = `translate(${x.toFixed(1)}px, ${(show.y - 16).toFixed(1)}px) translate(-50%, -100%)`
  }
}

const inDisc = () => pointer && Math.hypot(pointer.x - view.cx, pointer.y - view.cy) < view.r
// 与 cubic-bezier(.16, 1, .3, 1) 等效的指数缓出
const easeOut = (t) => (t >= 1 ? 1 : 1 - 2 ** (-10 * t))

const tick = (now) => {
  raf = requestAnimationFrame(tick)
  const dt = clamp(now - last, 0, 50)
  last = now
  if (!ctx || !view.w || !view.h) return
  const still = reduced.matches

  if (flight) {
    const t = still ? 1 : clamp((now - flight.start) / flight.time, 0, 1)
    const e = easeOut(t)
    view.lng = flight.lng + flight.dLng * e
    view.lat = flight.lat + flight.dLat * e
    if (t === 1) {
      flight = null
      restUntil = now + 3000
    }
  } else if (!drag) {
    const rest = still || now < restUntil || props.selected || keyFocus.value || inDisc()
    const cruise = rest ? 0 : CRUISE
    const decay = Math.exp(-dt / 460)
    spin.x = cruise + (spin.x - cruise) * decay
    spin.y *= decay
    view.lng += spin.x * dt
    view.lat = clamp(view.lat + spin.y * dt, -85, 85)
    // 自转时纬度缓缓回到多数主办国可见的位置
    if (!rest) view.lat += (props.home[1] - view.lat) * (1 - Math.exp(-dt / 6000))
  }
  view.lng = ((view.lng + 540) % 360 + 360) % 360 - 180
  const follow = still ? 1 : 1 - Math.exp(-dt / 130)
  view.zoom += (zoomTo - view.zoom) * follow

  const { w, h } = view
  const base = Math.min(w * 0.445, h * 0.405)
  // 让位时不把球缘推出画布
  view.shift += (clamp(props.shift, 0, Math.max(0, 0.485 - base / w)) - view.shift) * follow
  view.r = base * view.zoom
  view.cx = w * (0.5 + view.shift)
  view.cy = h * 0.5

  aim()
  ctx.clearRect(0, 0, w, h)
  drawSphere()
  drawArcs(now)
  drawPins(now)
  moveTip()
}
// 滚出视口后停止绘制
const run = () => {
  cancelAnimationFrame(raf)
  if (!onScreen || !alive) return
  last = performance.now()
  raf = requestAnimationFrame(tick)
}
const layout = () => {
  const canvas = canvasRef.value
  if (!canvas) return
  const dpr = Math.min(window.devicePixelRatio || 1, 2)
  view.w = canvas.clientWidth
  view.h = canvas.clientHeight
  canvas.width = Math.round(view.w * dpr)
  canvas.height = Math.round(view.h * dpr)
  ctx = canvas.getContext('2d')
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0)
}

// ---------- 镜头 ----------
const flyTo = (lng, lat, { zoom = Math.max(1, zoomTo) } = {}) => {
  const dLng = ((lng - view.lng + 540) % 360 + 360) % 360 - 180
  const dLat = clamp(lat, -70, 70) - view.lat
  // 近处 650 毫秒，跨半球适当延长，避免转得过猛
  flight = {
    start: performance.now(), time: 650 + Math.min(550, Math.hypot(dLng, dLat) * 3.6),
    lng: view.lng, lat: view.lat, dLng, dLat
  }
  spin.x = spin.y = 0
  zoomTo = clamp(zoom, 1, ZOOM_MAX)
}
const reset = () => flyTo(props.home[0], props.home[1], { zoom: 1 })
const zoomBy = (factor) => { zoomTo = clamp(zoomTo * factor, 1, ZOOM_MAX) }

// ---------- 指针与键盘 ----------
const contains = (polygons, [x, y]) => {
  let inside = false
  for (const ring of polygons.flat()) {
    for (let i = 0, j = ring.length - 1; i < ring.length; j = i++) {
      const [xi, yi] = ring[i]
      const [xj, yj] = ring[j]
      if ((yi > y) !== (yj > y) && x < (xj - xi) * (y - yi) / (yj - yi) + xi) inside = !inside
    }
  }
  return inside
}
const hit = ({ x, y }, reach) => {
  let pin = null
  let near = reach
  for (const p of pins) {
    const d = p.seen ? Math.hypot(p.x - x, p.y - y) : Infinity
    if (d < near) { near = d; pin = p }
  }
  if (pin) return pin
  const at = land && toLngLat(x, y)
  if (!at) return null
  for (const [name, host] of lit) {
    if (contains(land.shapes.get(name) || [], at)) return pins.find((p) => p.country === host.country && p.seen) || { country: host.country }
  }
  return null
}
const local = (e) => {
  const box = canvasRef.value.getBoundingClientRect()
  return { x: e.clientX - box.left, y: e.clientY - box.top }
}
const setHover = (found) => {
  hoverPin = found?.dir ? found : null
  hoverCountry = found?.country || ''
}
const onPointerDown = (e) => {
  if (e.button) return
  const at = local(e)
  drag = { ...at, startX: at.x, startY: at.y, moved: false, time: e.timeStamp }
  pointer = at
  flight = null
  spin.x = spin.y = 0
  canvasRef.value.setPointerCapture(e.pointerId)
}
const onPointerMove = (e) => {
  const at = local(e)
  pointer = at
  if (!drag) {
    const found = hit(at, 18)
    setHover(found)
    canvasRef.value.style.cursor = found ? 'pointer' : inDisc() ? 'grab' : 'default'
    return
  }
  if (!drag.moved && Math.hypot(at.x - drag.startX, at.y - drag.startY) < 5) return
  drag.moved = true
  setHover(null)
  canvasRef.value.style.cursor = 'grabbing'
  const scale = 1 / (view.r * RAD)
  const dx = -(at.x - drag.x) * scale
  const dy = (at.y - drag.y) * scale
  const dt = Math.max(e.timeStamp - drag.time, 1)
  view.lng += dx
  view.lat = clamp(view.lat + dy, -85, 85)
  spin.x = spin.x * 0.6 + clamp(dx / dt, -0.4, 0.4) * 0.4
  spin.y = spin.y * 0.6 + clamp(dy / dt, -0.12, 0.12) * 0.4
  Object.assign(drag, at, { time: e.timeStamp })
}
const onPointerUp = (e) => {
  if (!drag) return
  const { moved, time } = drag
  drag = null
  if (moved) {
    // 停住后再松手，不带惯性
    if (reduced.matches || e.timeStamp - time > 80) spin.x = spin.y = 0
    restUntil = performance.now() + 2400
    canvasRef.value.style.cursor = 'grab'
  } else {
    const found = hit(local(e), e.pointerType === 'mouse' ? 18 : 26)
    emit('select', found?.country || '', found?.at)
  }
  if (e.pointerType !== 'mouse') { pointer = null; setHover(null) }
}
const onPointerCancel = () => { drag = pointer = null; setHover(null) }
const onPointerLeave = () => { if (!drag) { pointer = null; setHover(null) } }

// 球面上滚轮缩放。已是最小比例还向下滚，或页面尚未回到顶部时，把滚轮还给页面。
const onWheel = (e) => {
  pointer = local(e)
  const zoomIn = e.deltaY < 0
  if (!e.ctrlKey) {
    const scrolling = window.scrollY > 0 || e.timeStamp - wheelPassed < 260
    if (!inDisc() || (zoomTo <= 1 && (!zoomIn || scrolling))) {
      wheelPassed = e.timeStamp
      return
    }
  }
  e.preventDefault()
  const pixels = e.deltaMode ? e.deltaY * 32 : e.deltaY
  zoomBy(Math.exp(-pixels * (e.ctrlKey ? 0.008 : 0.0014)))
}
const onKeydown = (e) => {
  const move = { ArrowLeft: [-8, 0], ArrowRight: [8, 0], ArrowUp: [0, 6], ArrowDown: [0, -6] }[e.key]
  if (move) {
    flight = null
    view.lng += move[0]
    view.lat = clamp(view.lat + move[1], -85, 85)
  } else if (e.key === '+' || e.key === '=') zoomBy(1.2)
  else if (e.key === '-') zoomBy(1 / 1.2)
  else if (e.key === '0') reset()
  else return
  e.preventDefault()
}

const loadMap = async () => {
  if (land) return
  try {
    const data = await fetchLand()
    if (!alive) return
    land = data
    buildGroups()
  } catch {
    if (alive) emit('map-error')
  }
}

watch(() => [props.markers, props.lands], () => { buildGroups(); buildPins() }, { immediate: true })
watch(() => props.route, buildArcs, { immediate: true })

onMounted(() => {
  layout()
  resizer = new ResizeObserver(layout)
  resizer.observe(canvasRef.value)
  watcher = new IntersectionObserver(([entry]) => {
    onScreen = entry.isIntersecting
    run()
  })
  watcher.observe(canvasRef.value)
  canvasRef.value.addEventListener('wheel', onWheel, { passive: false })
  loadMap()
})
onBeforeUnmount(() => {
  alive = false
  cancelAnimationFrame(raf)
  resizer?.disconnect()
  watcher?.disconnect()
  canvasRef.value?.removeEventListener('wheel', onWheel)
})

defineExpose({ flyTo, reset, zoomBy, loadMap })
</script>

<style scoped>
.globe { position: relative; overflow: hidden; }
canvas {
  display: block;
  width: 100%;
  height: 100%;
  border-radius: inherit;
  touch-action: pan-y;
  user-select: none;
}
canvas:focus-visible { outline-offset: -6px; }
.tip {
  position: absolute;
  top: 0;
  left: 0;
  display: grid;
  padding: 8px 14px;
  border: 1px solid var(--border-hair);
  border-radius: 14px;
  background: #fff;
  box-shadow: var(--shadow-popover);
  color: var(--ink-2);
  font-size: 12px;
  line-height: 1.55;
  white-space: nowrap;
  pointer-events: none;
  visibility: hidden;
}
.tip.on { visibility: visible; }
.tip strong { color: var(--ink-1); font-size: 14px; }
</style>
