<template>
  <div class="overview" :aria-busy="loading">
    <section class="hero" aria-labelledby="overview-title">
      <div class="stage">
        <EarthGlobe ref="globeRef" class="sphere" :home="[66, -7]" :markers="markers" :routes="showRoads ? SILK_ROADS : []" :selected="selected" :spin="spin" @select="showHost">
          <template #detail="{ marker }">
            <strong class="d-title">{{ marker.city }}<small>{{ marker.country }}</small></strong>
            <dl class="d-list">
              <div><dt>主办会议</dt><dd>{{ marker.count }} 场</dd></div>
              <div><dt>落实承诺</dt><dd>{{ marker.total ? `${marker.total} 项` : '暂无' }}</dd></div>
              <template v-if="marker.total">
                <div><dt>平均进度</dt><dd>{{ marker.rate }}%</dd></div>
                <div><dt>已经逾期</dt><dd :class="{ overdue: marker.late }">{{ marker.late }} 项</dd></div>
              </template>
            </dl>
            <p class="d-tip">点击查看会议</p>
          </template>
        </EarthGlobe>
        <div class="roads" data-clear>
          <button type="button" role="switch" :aria-checked="showRoads" @click="showRoads = !showRoads"><i></i>“一带一路”走向示意</button>
          <p v-show="showRoads"><i class="land"></i>丝绸之路经济带</p>
          <p v-show="showRoads"><i class="sea"></i>21世纪海上丝绸之路</p>
        </div>
        <button type="button" class="spin" data-clear :aria-label="spin ? '暂停转动' : '继续转动'" :title="spin ? '暂停转动' : '继续转动'" @click="spin = !spin">
          <svg viewBox="0 0 14 14" aria-hidden="true"><path :d="spin ? 'M2.5 1.5h3v11h-3zM8.5 1.5h3v11h-3z' : 'M3 1.2 12.4 7 3 12.8z'" /></svg>
        </button>
      </div>
      <div class="lead">
        <h1 id="overview-title">每一份会议承诺<br>都有人盯到底</h1>
        <dl class="kpi">
          <div v-for="k in kpis" :key="k.label">
            <dt>{{ k.label }}</dt>
            <dd :class="k.tone"><router-link :to="k.to">{{ k.value }}</router-link></dd>
          </div>
        </dl>
        <div class="years" role="group" aria-label="按年份查看">
          <button type="button" :aria-pressed="!year" @click="setYear('')">全部</button>
          <button v-for="y in years" :key="y" type="button" :aria-pressed="year === y" @click="setYear(y)">{{ y }}</button>
        </div>
        <p v-if="failed" class="failed" role="alert">部分数据没有读取成功。<button type="button" class="link" @click="load">重新加载</button></p>
      </div>
    </section>

    <section class="desk">
      <div v-if="host" class="dossier" @keydown.esc="closeHost">
        <header>
          <h2 ref="hostTitle" tabindex="-1">{{ host.city }}<small>{{ host.country }}，{{ hostSummary }}</small></h2>
          <button type="button" class="link" @click="closeHost">返回</button>
        </header>
        <div class="columns">
          <router-link v-if="focusAction" class="item" :to="traceOf(focusAction)">
            <span class="state" :class="focusAction.state"><em v-if="focusAction.risk_level === 'red'">高风险</em>{{ daysText(focusAction) }}</span>
            <strong>{{ focusAction.title }}</strong>
            <span class="foot">{{ mechanismOf(focusAction) }}<b>{{ focusAction.percent }}%</b></span>
          </router-link>
          <router-link v-for="c in host.events.slice(0, focusAction ? 3 : 4)" :key="c.id" class="item" :to="`/trace/${c.id}`">
            <span class="state">{{ c.start_date }}</span>
            <strong>{{ c.title }}</strong>
            <span class="foot">{{ c.doc_count }} 份成果，{{ c.action_count }} 项承诺</span>
          </router-link>
        </div>
      </div>
      <template v-else>
        <div class="urgent">
          <h2>最急的四项</h2>
          <div class="columns">
            <router-link v-for="a in urgent" :key="a.id" class="item" :to="traceOf(a)" :title="a.title">
              <span class="state" :class="a.state"><em>高风险</em>{{ daysText(a) }}</span>
              <strong>{{ a.title }}</strong>
              <span class="foot">{{ mechanismOf(a) }}<b>{{ a.percent }}%</b></span>
            </router-link>
            <p v-if="!urgent.length" class="note">{{ commitments ? '这一年没有高风险的承诺' : loading ? '正在读取…' : '暂时无法读取' }}</p>
          </div>
        </div>
        <div v-if="plan.length" class="proposal">
          <h2>中国方案写进了哪些成果</h2>
          <router-link v-for="p in plan" :key="p.id" class="plan" to="/china" :title="`${p.name}：${p.count} 份成果文件`">
            <span>{{ p.short }}</span><i><i :style="{ width: p.share + '%' }"></i></i><b>{{ p.count }}</b>
          </router-link>
        </div>
      </template>
    </section>

    <section class="band" aria-labelledby="progress-title">
      <div class="band-inner">
        <header>
          <h2 id="progress-title">{{ commitments ? `${scoped.length} 项承诺，按到期日排列` : '承诺进度' }}<small v-if="commitments">一根柱子是一项承诺，高度是进度</small></h2>
          <ul v-if="commitments" class="tally">
            <li class="completed"><b>{{ count('completed') }}</b> 已完成</li>
            <li class="overdue"><b>{{ count('overdue') }}</b> 已逾期</li>
            <li class="ongoing"><b>{{ count('ongoing') }}</b> 推进中</li>
          </ul>
        </header>
        <div ref="barsRef" class="bars" role="group" aria-label="各项承诺的进度，左右方向键切换"
          @mouseleave="hoverBar = null" @keydown="onBarKey">
          <button v-for="(a, i) in commitments || []" :key="a.id" type="button" class="bar"
            :class="[a.state, { out: !inScope(a), on: probe?.id === a.id }]"
            :tabindex="i === barIndex ? 0 : -1" :aria-label="a.description" :aria-pressed="focusAction?.id === a.id"
            @mouseenter="hoverBar = a" @focus="barIndex = i; hoverBar = a" @blur="hoverBar = null" @click="locateAction(a)">
            <i :style="{ height: barsUp ? Math.max(a.percent, 2) + '%' : 0 }"></i>
          </button>
          <p v-if="hoverBar" class="tip" :style="tipStyle">
            <strong>{{ hoverBar.title }}</strong>
            <span>进度<b>{{ hoverBar.percent }}%</b></span><span>截止日期<b>{{ hoverBar.due_date }}</b></span><span>状态<b :class="hoverBar.state">{{ daysText(hoverBar) }}</b></span>
          </p>
        </div>
        <div v-if="commitments?.length" class="axis">
          <span>{{ monthText(commitments[0]) }}</span>
          <span v-if="todayText" class="today" :class="{ flip: todayAt > 80 }" :style="{ left: todayAt + '%' }">今天　{{ todayText }}</span>
          <span>{{ monthText(commitments.at(-1)) }}</span>
        </div>
      </div>
    </section>
  </div>
</template>

<script setup>
import { computed, nextTick, onBeforeUnmount, onMounted, ref, shallowRef } from 'vue'
import http from '@/api/http'
import EarthGlobe from '@/components/EarthGlobe.vue'
import { SILK_ROADS } from '@/utils/silkRoads'

// 接口只有主办国中心点。这里补主办城市的经纬度，未收录的城市退回国家中心点。
const CITY = {
  约翰内斯堡: [28.05, -26.2], 庆州: [129.22, 35.86], 里约热内卢: [-43.2, -22.91], 利马: [-77.04, -12.05],
  巴库: [49.87, 40.41], 喀山: [49.11, 55.79], 万象: [102.63, 17.97], 纽约: [-74.01, 40.71],
  北京: [116.4, 39.9], 阿斯塔纳: [71.43, 51.13], 迪拜: [55.27, 25.2], 旧金山: [-122.42, 37.77],
  新德里: [77.21, 28.61], 巴厘岛: [115.17, -8.8], 西安: [108.94, 34.34], 天津: [117.2, 39.08], 长沙: [112.94, 28.23],
  深圳: [114.06, 22.54], 吉隆坡: [101.69, 3.14], 贝伦: [-48.5, -1.45], 安塔利亚: [30.71, 36.9], 布拉柴维尔: [15.27, -4.27],
  亚的斯亚贝巴: [38.75, 9.02], 曼彻斯特: [-2.24, 53.48], 比什凯克: [74.59, 42.87], 迈阿密: [-80.19, 25.76]
}
const SHORT = { 构建人类命运共同体: '人类命运共同体', 全球人工智能治理倡议: '人工智能治理' }

const stats = shallowRef(null)
const actions = shallowRef(null)
const conferences = shallowRef(null)
const china = shallowRef(null)
const loading = ref(false)
const failed = ref(false)
const year = ref('')

// ---------- 会议 ----------
const years = computed(() => [...new Set((conferences.value || []).map((c) => c.year))].sort((a, b) => a - b))
const byId = computed(() => new Map((conferences.value || []).map((c) => [c.id, c])))
const meetings = computed(() => (conferences.value || []).filter((c) => !year.value || c.year === year.value))
const mechanismOf = (a) => (byId.value.get(a.conference_id)?.mechanism_name || a.mechanism_code || '').replace(/(合作)?机制$/, '')

// ---------- 承诺 ----------
const clampPct = (n) => Math.min(100, Math.max(0, Number(n) || 0))
const daysText = (a) => {
  if (a.state === 'completed') return '已完成'
  if (a.days_remaining < 0) return `逾期 ${-a.days_remaining} 天`
  return a.days_remaining === 0 ? '今天到期' : `还剩 ${a.days_remaining} 天`
}
const STATES = { completed: '已完成', overdue: '已逾期', ongoing: '推进中' }
const commitments = computed(() => actions.value && actions.value.map((a) => {
  const state = a.status === 'completed' ? 'completed' : a.days_remaining < 0 ? 'overdue' : 'ongoing'
  const percent = clampPct(a.progress_pct)
  return { ...a, state, percent, description: `${a.title}，${percent}%，${STATES[state]}` }
}).sort((a, b) => a.due_date.localeCompare(b.due_date)))
const inScope = (a) => !year.value || byId.value.get(a.conference_id)?.year === year.value
const scoped = computed(() => (commitments.value || []).filter(inScope))
const count = (state) => scoped.value.filter((a) => a.state === state).length
const average = computed(() => {
  const rows = scoped.value
  return rows.length ? Math.round(rows.reduce((sum, a) => sum + a.percent, 0) / rows.length) : 0
})
// 高风险（红色）的未完成承诺里，进度最低的四项
const urgent = computed(() => scoped.value
  .filter((a) => a.state !== 'completed' && a.risk_level === 'red')
  .sort((a, b) => a.percent - b.percent || a.days_remaining - b.days_remaining).slice(0, 4))
const traceOf = (a) => ({ path: `/trace/${a.conference_id}`, query: { actionId: a.id } })

const kpis = computed(() => {
  const ready = conferences.value
  const hosted = meetings.value.filter((c) => c.host_country_name === '中国').length
  return [
    { label: '场国际会议', value: ready ? meetings.value.length : '–', to: '/conferences' },
    { label: '承诺平均进度', value: commitments.value ? `${average.value}%` : '–', to: '/trace' },
    { label: '项已经逾期', value: commitments.value ? count('overdue') : '–', to: '/audit-risk', tone: count('overdue') ? 'overdue' : '' },
    { label: '场由中国主办', value: ready ? hosted : '–', to: '/china', tone: 'china' }
  ]
})

// ---------- 中国方案 ----------
const plan = computed(() => {
  const rows = [...(china.value?.initiatives || [])].sort((a, b) => b.doc_count - a.doc_count).slice(0, 5)
  return rows.map((p) => ({
    id: p.initiative_id, name: p.name, short: SHORT[p.name] || p.name, count: p.doc_count,
    share: (p.doc_count / Math.max(1, rows[0].doc_count)) * 100
  }))
})

// ---------- 时间轴。“今天”取服务端计算剩余天数时所用的日期，与列表里的天数始终一致 ----------
const todayText = computed(() => {
  const a = commitments.value?.[0]
  if (!a) return ''
  const [y, m, d] = a.due_date.split('-').map(Number)
  const day = new Date(y, m - 1, d - a.days_remaining)
  return [day.getFullYear(), day.getMonth() + 1, day.getDate()].map((n) => String(n).padStart(2, '0')).join('-')
})
const todayAt = computed(() => {
  const rows = commitments.value || []
  return (rows.filter((a) => a.days_remaining < 0).length / Math.max(1, rows.length)) * 100
})
const monthText = (a) => `${a.due_date.slice(0, 4)} 年 ${Number(a.due_date.slice(5, 7))} 月`

// ---------- 地球仪与主办城市 ----------
const globeRef = ref(null)
const spin = ref(!window.matchMedia('(prefers-reduced-motion: reduce)').matches)
const showRoads = ref(true)
const hostTitle = ref(null)
const selected = ref('')
const focusAction = shallowRef(null)
const centre = computed(() => new Map((stats.value?.world_heatmap || []).map((h) => [h.name_zh, h])))
const placeOf = (c) => CITY[c.host_city] || centre.value.get(c.host_country_name)?.coords.slice(0, 2).map(Number)
const markers = computed(() => {
  const map = new Map()
  for (const c of meetings.value) {
    const at = placeOf(c)
    if (!at) continue
    const id = `${c.host_country_name}/${c.host_city}`
    if (!map.has(id)) map.set(id, { id, city: c.host_city, country: c.host_country_name, at, china: c.host_country_name === '中国', count: 0, events: [] })
    const m = map.get(id)
    m.count++
    m.events.push(c)
  }
  for (const m of map.values()) {
    const ids = new Set(m.events.map((c) => c.id))
    const rows = (commitments.value || []).filter((a) => ids.has(a.conference_id))
    m.total = rows.length
    m.rate = rows.length ? Math.round(rows.reduce((n, a) => n + a.percent, 0) / rows.length) : 0
    m.late = rows.filter((a) => a.state === 'overdue').length
  }
  return [...map.values()]
})
const host = computed(() => markers.value.find((m) => m.id === selected.value))
const hostSummary = computed(() => {
  const { count: n, total, rate } = host.value
  return `主办 ${n} 场，` + (total ? `${total} 项承诺，平均进度 ${rate}%` : '暂无承诺记录')
})
const showHost = (marker, action = null) => {
  if (selected.value === marker.id && !action) return closeHost()
  selected.value = marker.id
  focusAction.value = action
  globeRef.value?.focus(marker.at)
  nextTick(() => hostTitle.value?.focus({ preventScroll: true }))
}
const closeHost = () => {
  selected.value = ''
  focusAction.value = null
}
const locateAction = (action) => {
  const conference = byId.value.get(action.conference_id)
  if (!conference) return
  if (year.value && conference.year !== year.value) setYear('')
  nextTick(() => {
    const marker = markers.value.find((m) => m.id === `${conference.host_country_name}/${conference.host_city}`)
    if (marker) showHost(marker, action)
  })
}
const setYear = (value) => {
  if (year.value === value) return
  year.value = value
  closeHost()
}

// ---------- 承诺细柱 ----------
const barsRef = ref(null)
const barsUp = ref(false)
const barIndex = ref(0)
const hoverBar = shallowRef(null)
const probe = computed(() => hoverBar.value || focusAction.value)
const tipStyle = computed(() => {
  const at = ((commitments.value.indexOf(hoverBar.value) + 0.5) / commitments.value.length) * 100
  return { left: at + '%', transform: `translateX(-${at}%)` }
})
const onBarKey = (e) => {
  const last = commitments.value.length - 1
  const next = { ArrowRight: barIndex.value + 1, ArrowLeft: barIndex.value - 1, Home: 0, End: last }[e.key]
  if (next === undefined) return
  e.preventDefault()
  barsRef.value.querySelectorAll('.bar')[Math.min(last, Math.max(0, next))].focus()
}

let alive = true
const load = async () => {
  if (loading.value) return
  loading.value = true
  const results = await Promise.allSettled([
    http.get('/analytics/dashboard'), http.get('/audit/risks'), http.get('/conferences'), http.get('/china/overview')
  ])
  if (!alive) return
  const [dash, risks, confs, plans] = results
  if (dash.status === 'fulfilled') stats.value = dash.value
  if (risks.status === 'fulfilled') actions.value = risks.value.items
  if (confs.status === 'fulfilled') conferences.value = confs.value
  if (plans.status === 'fulfilled') china.value = plans.value
  failed.value = results.some((r) => r.status === 'rejected')
  loading.value = false
  // 先以零高度渲染一帧，细柱才会升起
  await nextTick()
  requestAnimationFrame(() => requestAnimationFrame(() => (barsUp.value = true)))
}
onMounted(load)
onBeforeUnmount(() => (alive = false))
</script>

<style scoped>
/* 上：主张与半露的地球；中：四项最急的承诺；下：全部承诺。各段只用一根细线分开 */
.overview { display: flex; flex-direction: column; min-height: calc(100dvh - var(--mast-height)); line-height: 1.5; }
.hero, .desk, .band-inner { width: 100%; max-width: calc(var(--page-width) + 2 * var(--page-gutter)); margin-inline: auto; padding-inline: var(--page-gutter); }
button { padding: 0; border: 0; background: none; color: inherit; cursor: pointer; }
ul { margin: 0; padding: 0; list-style: none; }
h2 { font-size: 18px; font-weight: 700; line-height: 1.5; }
.note { color: var(--ink-3); }
.link { min-height: 32px; font-weight: 500; text-decoration: underline; text-decoration-color: var(--border-strong); text-underline-offset: 5px; white-space: nowrap; }
.link:hover { text-decoration-color: currentColor; }
.overdue { color: var(--accent-overdue); }

/* ---------- 上 ---------- */
.hero { position: relative; flex: 1 0 380px; display: flex; overflow: hidden; border-bottom: 1px solid var(--ink-1); }
/* 地球只露出上半，从右下方升起；下缘被横线裁齐 */
.stage { --g: clamp(640px, (100dvh - 452px) * 2.12, 1180px); position: absolute; inset: 0 0 0 35%; overflow: hidden; }
.sphere { position: absolute; top: calc(var(--g) * -.018); left: 50%; width: var(--g); margin-left: calc(var(--g) * -.46); }
.lead { position: relative; z-index: 1; width: min(100%, 560px); display: flex; flex-direction: column; justify-content: center; gap: clamp(18px, 3.8dvh, 38px); padding: 24px 0; pointer-events: none; }
.lead a, .lead button { pointer-events: auto; }
h1 { font-size: clamp(42px, 4.1vw, 66px); font-weight: 900; line-height: 1.24; letter-spacing: -.01em; }
.kpi { display: flex; flex-wrap: wrap; gap: 14px 34px; margin: 0; }
.kpi div { display: flex; flex-direction: column-reverse; align-items: flex-start; }
.kpi dt { color: var(--ink-2); font-size: 16px; font-weight: 500; white-space: nowrap; }
.kpi dd { margin: 0; font-size: 48px; font-weight: 700; line-height: 1.1; }
.kpi a:hover { text-decoration: underline; text-decoration-thickness: 2px; text-underline-offset: 6px; }
.years { display: flex; flex-wrap: wrap; gap: 4px; }
.years button { min-width: 56px; min-height: 42px; padding: 0 12px; border-radius: 2px; background: rgba(255, 255, 255, .86); color: var(--ink-2); font-size: 16px; font-weight: 600; transition: background-color var(--dur-fast); }
.years button:hover { background: var(--bg-subtle); }
.years [aria-pressed=true], .years [aria-pressed=true]:hover { background: var(--ink-1); color: #fff; }

/* 路线图例，放在地球右上方的留白处 */
.roads { position: absolute; top: 16px; right: var(--page-gutter); display: grid; gap: 2px; padding: 8px 14px 10px; border: 1px solid var(--border-hair); background: #fff; color: var(--ink-2); font-size: 14px; }
.roads button { display: flex; align-items: center; gap: 10px; min-height: 32px; color: var(--ink-1); font-size: 15px; font-weight: 600; }
.roads button i { position: relative; width: 34px; height: 18px; border-radius: 9px; background: #c3cad5; transition: background-color var(--dur-fast); }
.roads button i::after { content: ''; position: absolute; top: 2px; left: 2px; width: 14px; height: 14px; border-radius: 50%; background: #fff; transition: transform var(--dur-fast); }
.roads [aria-checked=true] i { background: #e87a00; }
.roads [aria-checked=true] i::after { transform: translateX(16px); }
.spin { position: absolute; right: var(--page-gutter); bottom: 14px; display: grid; place-items: center; width: 36px; height: 36px; border: 1px solid var(--border-hair); border-radius: 50%; background: #fff; color: var(--ink-1); }
.spin:hover { border-color: var(--ink-1); }
.spin svg { width: 14px; height: 14px; fill: currentColor; }
.roads p { display: flex; align-items: center; gap: 10px; }
.roads p i { width: 34px; height: 3px; background: #e87a00; box-shadow: 0 0 7px 1px #ffab3d; }
.roads p .sea { background: repeating-linear-gradient(90deg, #e87a00 0 7px, transparent 7px 13px); box-shadow: none; filter: drop-shadow(0 0 3px #ff9d1c); }

/* 悬停卡片 */
.d-title { display: block; margin-bottom: 8px; font-size: 18px; }
.d-title small { margin-left: 10px; color: var(--ink-3); font-size: 14px; font-weight: 400; }
.d-list { margin: 0; }
.d-list div { display: flex; justify-content: space-between; gap: 24px; font-size: 14px; line-height: 26px; }
.d-list dt { color: var(--ink-3); }
.d-list dd { margin: 0; font-weight: 600; }
.d-tip { margin-top: 6px; color: var(--ink-3); font-size: 13px; }

/* ---------- 中 ---------- */
.desk { display: flex; gap: 44px; padding-block: 18px 20px; }
.urgent, .dossier { flex: 1; min-width: 0; }
.columns { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); margin-top: 12px; }
.item { display: flex; flex-direction: column; gap: 8px; min-height: 126px; padding: 0 20px; border-left: 1px solid var(--border-hair); }
.item:first-child { padding-left: 0; border-left: 0; }
.state { display: flex; align-items: center; gap: 10px; color: var(--ink-2); font-size: 15px; font-weight: 600; }
.state.overdue { color: var(--accent-overdue); }
.state em { padding: 0 8px; border-radius: 2px; background: var(--accent-overdue); color: #fff; font-size: 13px; font-style: normal; line-height: 24px; }
.item strong { display: -webkit-box; overflow: hidden; font-size: 16px; font-weight: 600; line-height: 1.5; -webkit-box-orient: vertical; -webkit-line-clamp: 2; }
.item:hover strong { text-decoration: underline; text-underline-offset: 4px; }
.foot { display: flex; align-items: baseline; justify-content: space-between; gap: 10px; margin-top: auto; color: var(--ink-3); font-size: 14px; }
.foot b { color: var(--ink-1); font-size: 20px; line-height: 1.2; }
.proposal { flex: 0 0 330px; padding-left: 28px; border-left: 1px solid var(--ink-1); }
.proposal h2 { margin-bottom: 8px; }
.plan { display: grid; grid-template-columns: 120px minmax(0, 1fr) 24px; align-items: center; gap: 10px; padding: 2.5px 0; font-size: 15px; line-height: 21px; }
.plan i { display: block; height: 6px; background: var(--track); }
.plan i i { background: var(--accent-done); }
.plan b { text-align: right; }
.plan:hover span { text-decoration: underline; text-underline-offset: 4px; }
.dossier header { display: flex; align-items: baseline; justify-content: space-between; gap: 12px; }
.dossier h2 { outline: none; }
.dossier small { margin-left: 12px; color: var(--ink-3); font-size: 15px; font-weight: 400; }

/* ---------- 下 ---------- */
.band { background: var(--bg-band); }
.band-inner { padding-block: 14px 18px; }
.band header { display: flex; flex-wrap: wrap; align-items: baseline; justify-content: space-between; gap: 6px 24px; }
.band h2 small { margin-left: 14px; color: var(--ink-3); font-size: 14px; font-weight: 400; }
.tally { display: flex; flex-wrap: wrap; gap: 22px; color: var(--ink-2); font-size: 15px; }
.tally li::before { content: ''; display: inline-block; width: 10px; height: 10px; margin-right: 8px; background: var(--accent-ongoing); }
.tally .completed::before { background: var(--accent-done); }
.tally .overdue::before { background: var(--accent-overdue-soft); }
.bars { position: relative; display: flex; align-items: flex-end; gap: 5px; height: 72px; margin-top: 12px; }
.bar { position: relative; flex: 1; min-width: 0; height: 100%; display: flex; align-items: flex-end; background: #e4e8ed; transition: opacity var(--dur-base); }
.bar::before { content: ''; position: absolute; inset: 0 -2.5px; }
.bar i { display: block; width: 100%; background: var(--accent-ongoing); transition: height 620ms var(--ease-out); }
.bar.completed i { background: var(--accent-done); }
.bar.overdue i { background: var(--accent-overdue-soft); }
.bar.out { opacity: .22; }
.bar.on { outline: 2px solid var(--ink-1); outline-offset: 1px; }
.tip { position: absolute; bottom: calc(100% + 12px); z-index: 3; width: max-content; max-width: min(480px, 84vw); padding: 14px 18px; border: 1px solid var(--ink-1); border-radius: 2px; background: #fff; box-shadow: 0 12px 32px rgba(17, 28, 48, .16); pointer-events: none; }
.tip strong { display: block; margin-bottom: 6px; font-size: 16px; }
.tip span { margin-right: 22px; color: var(--ink-3); font-size: 14px; }
.tip span b { margin-left: 8px; color: var(--ink-1); font-size: 15px; }
.tip span b.overdue { color: var(--accent-overdue); }
.axis { position: relative; display: flex; justify-content: space-between; margin-top: 8px; color: var(--ink-3); font-size: 14px; }
.today { position: absolute; top: -12px; padding: 12px 0 0 8px; border-left: 2px solid var(--ink-1); color: var(--ink-1); font-weight: 600; white-space: nowrap; }
.today.flip { padding: 12px 8px 0 0; border-right: 2px solid var(--ink-1); border-left: 0; transform: translateX(-100%); }

@media (max-width: 1180px) {
  .stage { inset: 0 -12% 0 42%; }
  .desk { flex-direction: column; gap: 22px; }
  .proposal { flex: none; padding: 18px 0 0; border-top: 1px solid var(--ink-1); border-left: 0; }
}
/* 笔记本常见的矮窗口 */
@media (min-width: 1181px) and (max-height: 800px) {
  h1 { font-size: 42px; }
  .hero { flex-basis: 284px; }
  .lead { gap: 14px; padding: 8px 0; }
  .kpi dd { font-size: 40px; }
  /* 矮屏上地球让到图例左边 */
  .stage { --g: 640px; left: 32%; }
  .sphere { left: auto; right: calc(var(--page-gutter) + 170px); margin-left: 0; }
  .desk { padding-block: 12px 12px; }
  .columns { margin-top: 8px; }
  .item { min-height: 102px; gap: 4px; }
  .plan { padding: 1px 0; }
  .band-inner { padding-block: 10px 12px; }
  .bars { height: 48px; margin-top: 8px; }
}
@media (max-width: 760px) {
  .hero { flex-direction: column-reverse; }
  .stage { position: relative; inset: auto; height: 300px; --g: 560px; margin-inline: calc(var(--page-gutter) * -1); }
  h1 { font-size: 34px; }
  .columns { grid-template-columns: 1fr; }
  .item, .item:first-child { min-height: 0; padding: 14px 0; border-left: 0; border-top: 1px solid var(--border-hair); }
  .bars { gap: 2px; }
  .bar::before { inset: 0 -1px; }
}
</style>
