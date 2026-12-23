<template>
  <div class="overview" :aria-busy="loading">
    <div class="hero">
      <section class="module figure rise" aria-labelledby="overview-title">
        <div class="figure-top">
          <div v-if="years.length" class="pills" role="group" aria-label="按年份查看" :style="{ '--n': years.length + 1, '--i': yearIndex }">
            <button type="button" :aria-pressed="!year" @click="setYear('')">全部</button>
            <button v-for="y in years" :key="y" type="button" :aria-pressed="year === y" @click="setYear(y)">{{ y }}</button>
          </div>
          <p class="as-of">
            <button type="button" class="round" :disabled="loading" :title="today ? `刷新数据，当前截至 ${todayText}` : '刷新数据'" aria-label="刷新数据" @click="load">
              <el-icon :size="15" :class="{ 'is-loading': loading }"><Refresh /></el-icon>
            </button>
          </p>
        </div>
        <template v-if="figures">
          <h1 id="overview-title" :aria-label="`${year ? year + ' 年 ' : ''}${figures.summits} 场国际会议`">
            <span class="giant" aria-hidden="true">{{ shown.summits }}</span>
            <span aria-hidden="true">场国际会议</span>
          </h1>
          <router-link v-if="commitments" class="alert" to="/audit-risk">
            <span :class="{ red: scopedOverdue.length }">{{ scopedOverdue.length }} 项已逾期</span>
            <i aria-hidden="true">·</i>
            <span>{{ scopedSoon.length }} 项即将到期</span>
            <el-icon><Right /></el-icon>
          </router-link>
          <router-link v-if="hostedByChina" class="china" to="/china">
            <span>其中中国主办 <b>{{ hostedByChina }}</b> 场，查看中国方案落地情况</span><el-icon><Right /></el-icon>
          </router-link>
        </template>
        <div v-else class="empty">
          <h1 id="overview-title">{{ loading ? '正在读取会议数据' : '会议数据暂时无法读取' }}</h1>
          <button v-if="!loading" type="button" class="link" @click="load">重新加载</button>
        </div>
      </section>

      <section class="module spotlight rise" aria-labelledby="progress-title">
        <h2 id="progress-title">承诺平均进度</h2>
        <template v-if="commitments?.length">
          <div class="rate">
            <p class="giant" :aria-label="`平均进度 ${average}%`"><span aria-hidden="true">{{ shown.average }}<small>%</small></span></p>
            <ul class="tally">
              <li class="completed">已完成<b>{{ shown.completed }}</b></li>
              <li class="overdue">已逾期<b>{{ shown.overdue }}</b></li>
              <li class="ongoing">推进中<b>{{ shown.ongoing }}</b></li>
            </ul>
          </div>
          <div ref="barsRef" class="bars" :class="{ probing: probe }" role="group"
            :aria-label="`${commitments.length} 项承诺的进度，按到期日排序，左右方向键切换`"
            @mouseleave="hoverBar = null" @keydown="onBarKey">
            <button v-for="(a, i) in commitments" :key="a.id" type="button" class="bar"
              :class="[a.state, { out: !inScope(a), on: probe?.id === a.id }]" :style="{ '--i': i }"
              :tabindex="i === barIndex ? 0 : -1" :aria-label="a.description" :aria-pressed="focusAction?.id === a.id"
              @mouseenter="hoverBar = a" @focus="barIndex = i; hoverBar = a" @blur="hoverBar = null"
              @click="locateAction(a)">
              <i :style="{ height: barsUp ? Math.max(a.percent, 3) + '%' : 0 }"></i>
            </button>
          </div>
          <div class="readout" aria-live="polite">
            <p v-if="probe">
              <strong>{{ probe.title }}</strong>
              <span>{{ probe.percent }}%，{{ probe.due_date }} 到期<template v-if="probe.state !== 'completed'">，<b :class="{ late: probe.state === 'overdue' }">{{ daysText(probe) }}</b></template></span>
            </p>
            <p v-else><span>点击细柱，在地球仪上定位主办国</span></p>
            <router-link :to="probe ? traceOf(probe) : '/trace'">{{ probe ? '溯源此项' : '履约溯源' }}</router-link>
          </div>
        </template>
        <p v-else class="empty">{{ commitments ? '暂无承诺记录' : loading ? '正在读取承诺…' : '承诺暂时无法读取，请刷新重试。' }}</p>
      </section>

      <section class="module stage rise" aria-labelledby="globe-title">
        <DaylightGlobe3D ref="globeRef" class="sphere" :markers="markers" :lands="lands" :route="route" :selected="selected"
          :shift="card && !compact ? 0.075 : 0" @select="onGlobeSelect" @map-error="mapFailed = true" />
        <header class="stage-head">
          <h2 id="globe-title">主办国分布</h2>
          <p v-if="mapFailed" role="status">地图轮廓加载失败，主办城市仍可查看。<button type="button" class="link" @click="retryMap">重试</button></p>
        </header>
        <div class="controls">
          <span>{{ year ? `${year} 年` : yearSpan }}</span>
          <button type="button" class="round" aria-label="缩小" title="缩小" @click="globeRef.zoomBy(1 / 1.3)"><el-icon><Minus /></el-icon></button>
          <button type="button" class="round" aria-label="放大" title="放大" @click="globeRef.zoomBy(1.3)"><el-icon><Plus /></el-icon></button>
          <button type="button" class="round" aria-label="复位地球仪" title="复位" @click="resetGlobe"><el-icon><RefreshLeft /></el-icon></button>
        </div>
        <div v-if="hosts.length" class="stage-foot">
          <button type="button" class="directory" :aria-expanded="card === 'list'" @click="openDirectory">主办国名录<b>{{ hosts.length }}</b></button>
          <p class="legend"><i class="one"></i>主办 1 场<i class="many"></i>2 场及以上<span v-if="route.length > 1" class="order"><i></i>{{ year ? '当年' : '最近' }} {{ route.length }} 场会期顺序</span></p>
        </div>
        <Transition name="card">
          <section v-if="card" class="dossier" :aria-label="card === 'host' ? host.country : '主办国名录'" @keydown.esc="closeCard">
            <button type="button" class="round close" aria-label="关闭" @click="closeCard"><el-icon><Close /></el-icon></button>
            <template v-if="card === 'host'">
              <button type="button" class="back" @click="openDirectory"><el-icon><Back /></el-icon>全部主办国</button>
              <h3>{{ host.country }}<small>{{ host.count }} 场</small></h3>
              <p class="summary">{{ hostSummary }}</p>
              <router-link v-if="focusAction" class="focus-action" :to="traceOf(focusAction)">
                <span :class="{ late: focusAction.state === 'overdue' }">{{ focusAction.state === 'completed' ? '已完成' : daysText(focusAction) }}</span>
                <strong>{{ focusAction.title }}</strong>
              </router-link>
              <router-link v-for="c in host.events" :key="c.id" class="event" :to="`/trace/${c.id}`">
                <span>{{ c.start_date }}，{{ c.host_city }}</span>
                <strong>{{ c.title }}</strong>
                <el-icon><ArrowRight /></el-icon>
              </router-link>
            </template>
            <template v-else>
              <h3>主办国名录</h3>
              <button v-for="h in hosts" :key="h.country" type="button" class="host-row" @click="showHost(h.country)">
                {{ h.country }}<span>{{ h.count }} 场</span><el-icon><ArrowRight /></el-icon>
              </button>
            </template>
          </section>
        </Transition>
      </section>
    </div>

    <nav class="index rise" aria-label="功能入口">
      <router-link v-for="e in entries" :key="e.to" :to="e.to">
        <span class="no" aria-hidden="true">{{ e.no }}</span>
        <strong>{{ e.label }}</strong>
        <span class="count" :class="{ red: e.alert }">{{ e.count }}</span>
      </router-link>
    </nav>
  </div>
</template>

<script setup>
import { computed, nextTick, onBeforeUnmount, onMounted, reactive, ref, shallowRef, watch } from 'vue'
import http from '@/api/http'
import DaylightGlobe3D from '@/components/DaylightGlobe3D.vue'

const DUE_SOON_DAYS = 14
const RECENT = 8
// 接口只有主办国中心点。这里补主办城市的经纬度，未收录的城市退回国家中心点。
const CITY = {
  约翰内斯堡: [28.05, -26.2], 庆州: [129.22, 35.86], 里约热内卢: [-43.2, -22.91], 利马: [-77.04, -12.05],
  巴库: [49.87, 40.41], 喀山: [49.11, 55.79], 万象: [102.63, 17.97], 纽约: [-74.01, 40.71],
  北京: [116.4, 39.9], 阿斯塔纳: [71.43, 51.13], 迪拜: [55.27, 25.2], 旧金山: [-122.42, 37.77],
  新德里: [77.21, 28.61], 巴厘岛: [115.17, -8.8], 西安: [108.94, 34.34], 天津: [117.2, 39.08], 长沙: [112.94, 28.23],
  深圳: [114.06, 22.54], 吉隆坡: [101.69, 3.14], 贝伦: [-48.5, -1.45], 安塔利亚: [30.71, 36.9], 布拉柴维尔: [15.27, -4.27],
  亚的斯亚贝巴: [38.75, 9.02], 曼彻斯特: [-2.24, 53.48], 比什凯克: [74.59, 42.87], 迈阿密: [-80.19, 25.76]
}
const reduced = window.matchMedia('(prefers-reduced-motion: reduce)')

const stats = shallowRef(null)
const actions = shallowRef(null)
const conferences = shallowRef(null)
const loading = ref(false)
const mapFailed = ref(false)
const year = ref('')

// ---------- 会议。年份筛选上方三个模块，底部入口始终显示全部 ----------
const years = computed(() => [...new Set((conferences.value || []).map((c) => c.year))].sort((a, b) => b - a))
const yearIndex = computed(() => years.value.indexOf(year.value) + 1)
const yearSpan = computed(() => years.value.length > 1 ? `${years.value.at(-1)} – ${years.value[0]}` : years.value[0])
const byId = computed(() => new Map((conferences.value || []).map((c) => [c.id, c])))
const meetings = computed(() => (conferences.value || []).filter((c) => !year.value || c.year === year.value))

const hostedByChina = computed(() => meetings.value.filter((c) => c.host_country_name === '中国').length)

// ---------- 行动 ----------
const clampPct = (n) => Math.min(100, Math.max(0, Number(n) || 0))
const daysText = (a) => {
  if (a.days_remaining < 0) return `逾期 ${-a.days_remaining} 天`
  return a.days_remaining === 0 ? '今天到期' : `剩余 ${a.days_remaining} 天`
}
const states = { completed: '已完成', overdue: '已逾期', ongoing: '推进中' }
const commitments = computed(() => actions.value && actions.value.map((a) => {
  const state = a.status === 'completed' ? 'completed' : a.days_remaining < 0 ? 'overdue' : 'ongoing'
  const percent = clampPct(a.progress_pct)
  return { ...a, state, percent, description: `${a.title}，${percent}%，${states[state]}` }
}).sort((a, b) => a.due_date.localeCompare(b.due_date)))
const inScope = (a) => !year.value || byId.value.get(a.conference_id)?.year === year.value
const isDueSoon = (a) => a.days_remaining >= 0 && (a.days_remaining <= DUE_SOON_DAYS || a.risk_level === 'red')
const openActions = computed(() => (commitments.value || []).filter((a) => a.state !== 'completed'))
const overdue = computed(() => openActions.value.filter((a) => a.state === 'overdue'))
const dueSoon = computed(() => openActions.value.filter(isDueSoon))
const scoped = computed(() => (commitments.value || []).filter(inScope))
const scopedOverdue = computed(() => overdue.value.filter(inScope))
const scopedSoon = computed(() => dueSoon.value.filter(inScope))
const average = computed(() => {
  const rows = scoped.value
  return rows.length ? Math.round(rows.reduce((sum, a) => sum + a.percent, 0) / rows.length) : 0
})
const traceOf = (a) => ({ path: `/trace/${a.conference_id}`, query: { actionId: a.id } })

// “今天”取服务端计算剩余天数时所用的日期，与列表里的天数始终一致。
// 日期按本地零点解析，避免 UTC 偏移一天。
const parseDate = (s) => {
  const [y, m, d] = s.split('-').map(Number)
  return new Date(y, m - 1, d)
}
const today = computed(() => {
  const a = actions.value?.[0]
  if (!a) return null
  const d = parseDate(a.due_date)
  d.setDate(d.getDate() - a.days_remaining)
  return d
})
const todayText = computed(() => `${today.value.getFullYear()}年${today.value.getMonth() + 1}月${today.value.getDate()}日`)

// ---------- 数字：切换年份时从当前值平滑过渡 ----------
const figures = computed(() => {
  const total = !year.value && stats.value?.kpi.conference_count
  if (!total && !conferences.value) return null
  return { summits: total || meetings.value.length }
})
const targets = computed(() => {
  const count = (state) => scoped.value.filter((a) => a.state === state).length
  return {
    summits: figures.value?.summits || 0,
    average: average.value, completed: count('completed'), overdue: count('overdue'), ongoing: count('ongoing')
  }
})
const shown = reactive({ summits: 0, average: 0, completed: 0, overdue: 0, ongoing: 0 })
let tween = 0
watch(targets, (to) => {
  cancelAnimationFrame(tween)
  if (reduced.matches) return Object.assign(shown, to)
  const from = { ...shown }
  const start = performance.now()
  const step = (now) => {
    const t = Math.min(1, Math.max(0, (now - start) / 560))
    const e = 1 - (1 - t) ** 3
    for (const k in to) shown[k] = Math.round(from[k] + (to[k] - from[k]) * e)
    if (t < 1) tween = requestAnimationFrame(step)
  }
  tween = requestAnimationFrame(step)
})

// ---------- 地球仪 ----------
const globeRef = ref(null)
const card = ref('')
const selected = ref('')
const focusAction = shallowRef(null)
const narrow = window.matchMedia('(max-width: 850px)')
const compact = ref(narrow.matches)
const syncCompact = () => (compact.value = narrow.matches)

const centre = computed(() => new Map((stats.value?.world_heatmap || []).map((h) => [h.name_zh, h])))
const placeOf = (c) => CITY[c.host_city] || centre.value.get(c.host_country_name)?.coords.slice(0, 2).map(Number)
const hosts = computed(() => {
  const map = new Map()
  for (const c of meetings.value) {
    const country = c.host_country_name
    if (!map.has(country)) map.set(country, { country, name: centre.value.get(country)?.name, count: 0, events: [] })
    const h = map.get(country)
    h.count++
    h.events.push(c)
  }
  return [...map.values()].sort((a, b) => b.count - a.count)
})
const host = computed(() => hosts.value.find((h) => h.country === selected.value))
const lands = computed(() => hosts.value.filter((h) => h.name))
const markers = computed(() => {
  const map = new Map()
  for (const c of meetings.value) {
    const at = placeOf(c)
    if (!at) continue
    const id = `${c.host_country_name}/${c.host_city}`
    if (!map.has(id)) map.set(id, { id, city: c.host_city, country: c.host_country_name, at, count: 0 })
    map.get(id).count++
  }
  return [...map.values()]
})
const route = computed(() => meetings.value.slice()
  .sort((a, b) => a.start_date.localeCompare(b.start_date))
  .slice(year.value ? 0 : -RECENT).map(placeOf).filter(Boolean))
const hostSummary = computed(() => {
  const { events } = host.value
  const ids = new Set(events.map((c) => c.id))
  const rows = (commitments.value || []).filter((a) => ids.has(a.conference_id))
  const docs = events.reduce((n, c) => n + c.doc_count, 0)
  const rate = rows.length && Math.round(rows.reduce((n, a) => n + a.percent, 0) / rows.length)
  return `${docs} 份成果文件，` + (rows.length ? `${rows.length} 项承诺，平均进度 ${rate}%` : '暂无承诺记录')
})

// 浮卡在左下角，让主办国停在球面中心偏右上的位置
const flyTo = (at) => at && globeRef.value?.flyTo(at[0] - (compact.value ? 0 : 14), at[1] - (compact.value ? 0 : 10))
const showHost = (country, { at, action = null } = {}) => {
  const target = hosts.value.find((h) => h.country === country)
  if (!target) return
  selected.value = country
  focusAction.value = action
  card.value = 'host'
  flyTo(at || placeOf(target.events[0]))
}
const closeCard = () => {
  card.value = ''
  selected.value = ''
  focusAction.value = null
}
const openDirectory = () => {
  const open = card.value === 'list'
  closeCard()
  if (!open) card.value = 'list'
}
const onGlobeSelect = (country, at) => {
  if (country) showHost(country, { at })
  else closeCard()
}
const resetGlobe = () => { closeCard(); globeRef.value.reset() }
const retryMap = () => { mapFailed.value = false; globeRef.value.loadMap() }

const locateAction = (action) => {
  const conference = byId.value.get(action.conference_id)
  if (!conference) return
  if (year.value && conference.year !== year.value) setYear('')
  nextTick(() => showHost(conference.host_country_name, { at: placeOf(conference), action }))
}

const setYear = (value) => {
  if (year.value === value) return
  year.value = value
  closeCard()
  if (!value) return
  nextTick(() => {
    const latest = route.value.at(-1)
    if (latest && !selected.value) globeRef.value?.flyTo(latest[0], latest[1] * 0.7)
  })
}

// ---------- 承诺细柱 ----------
const barsRef = ref(null)
const barsUp = ref(false)
const barIndex = ref(0)
const hoverBar = shallowRef(null)
const probe = computed(() => hoverBar.value || focusAction.value)
const onBarKey = (e) => {
  const last = commitments.value.length - 1
  const next = { ArrowRight: barIndex.value + 1, ArrowLeft: barIndex.value - 1, Home: 0, End: last }[e.key]
  if (next === undefined) return
  e.preventDefault()
  barsRef.value.children[Math.min(last, Math.max(0, next))].focus()
}

// ---------- 底部入口 ----------
const entries = computed(() => {
  const tell = (n, unit) => (n === undefined ? '' : `${n} ${unit}`)
  return [
    { no: '02', to: '/conferences', label: '会议台账', count: tell(conferences.value?.length, '场') },
    { no: '03', to: '/trace', label: '履约溯源', count: tell(commitments.value?.length, '项承诺') },
    { no: '04', to: '/ai-parser', label: '公报解析', count: 'AI 拆解' },
    { no: '05', to: '/radar', label: '机制对比', count: tell(stats.value?.kpi.mechanism_count, '大机制') },
    { no: '06', to: '/audit-risk', label: '风险审计', count: tell(commitments.value && overdue.value.length, '项逾期'), alert: overdue.value.length > 0 },
    { no: '07', to: '/activities', label: '外交活动', count: tell(stats.value?.kpi.activity_count, '项') },
    { no: '08', to: '/china', label: '中国方案', count: '7 项倡议' },
    { no: '09', to: '/queries', label: '核心查询', count: '12 条' }
  ]
})

let alive = true
const load = async () => {
  if (loading.value) return
  loading.value = true
  const [dash, risks, confs] = await Promise.allSettled([
    http.get('/analytics/dashboard'), http.get('/audit/risks'), http.get('/conferences')
  ])
  if (!alive) return
  if (dash.status === 'fulfilled') stats.value = dash.value
  if (risks.status === 'fulfilled') {
    actions.value = risks.value.items
    // 刷新后沿用新数据里的同一项
    focusAction.value = focusAction.value && commitments.value.find((a) => a.id === focusAction.value.id)
  }
  if (confs.status === 'fulfilled') {
    conferences.value = confs.value
    if (!years.value.includes(year.value)) year.value = ''
    if (selected.value && !host.value) closeCard()
  }
  if (mapFailed.value) retryMap()
  loading.value = false
  // 先以零高度渲染一帧，细柱才会升起
  await nextTick()
  requestAnimationFrame(() => requestAnimationFrame(() => (barsUp.value = true)))
}

onMounted(() => {
  narrow.addEventListener('change', syncCompact)
  load()
})
onBeforeUnmount(() => {
  alive = false
  cancelAnimationFrame(tween)
  narrow.removeEventListener('change', syncCompact)
})
</script>

﻿<style scoped>
/* 首屏一屏放完：三个模块占满剩余高度，入口条贴底 */
.overview {
  display: grid;
  grid-template-rows: minmax(0, 900px) auto;
  align-content: center;
  gap: 24px;
  max-width: var(--page-width);
  height: max(calc(100dvh - var(--mast-height)), 800px);
  margin: 0 auto;
  padding: 24px var(--page-gutter);
  font-variant-numeric: tabular-nums;
}
button { padding: 0; border: 0; background: none; color: inherit; cursor: pointer; }
ul { margin: 0; padding: 0; list-style: none; }
h2 { font-size: 17px; font-weight: 700; line-height: 1.4; white-space: nowrap; }
.link { color: var(--ink-1); font-size: 13px; white-space: nowrap; text-decoration: underline; text-decoration-color: #b9b9b2; text-underline-offset: 5px; transition: text-decoration-color var(--dur-fast); }
.link:hover { text-decoration-color: var(--accent-vermilion); }
.red { color: var(--accent-vermilion); }
.empty { padding: 32px 0; color: var(--ink-3); }
.round { display: grid; place-items: center; flex: none; width: 32px; height: 32px; border-radius: 50%; transition: background var(--dur-fast); }
.round:hover:not(:disabled) { background: #efefeb; }

/* ---------- 数据模块：超级圆角 ---------- */
.hero {
  display: grid;
  grid-template: 'figure stage' auto 'spotlight stage' minmax(0, 1fr) / minmax(0, 5fr) minmax(0, 7fr);
  gap: 20px;
  min-height: 0;
}
.module {
  min-width: 0;
  padding: 28px 32px;
  border: 1px solid var(--border-hair);
  border-radius: var(--radius-bento);
  background: var(--bg-surface);
  box-shadow: var(--shadow-bento);
}
.giant { font-size: clamp(88px, 7.2vw, 124px); font-weight: 700; line-height: .84; letter-spacing: -.06em; font-variant-numeric: normal; }
.rise { animation: rise var(--dur-base) var(--ease-out) backwards; }
.spotlight.rise { animation-delay: 40ms; }
.stage.rise { animation-delay: 80ms; }
.index.rise { animation-delay: 120ms; }
@keyframes rise { from { opacity: 0; transform: translateY(10px); } }

.figure { grid-area: figure; }
.figure-top { display: flex; align-items: center; justify-content: space-between; gap: 12px; margin: -4px -8px 0; }
.pills { position: relative; display: grid; grid-template-columns: repeat(var(--n), 1fr); padding: 3px; border-radius: var(--radius-pill); background: #f1f1ed; }
.pills::before { content: ''; position: absolute; inset: 3px auto 3px 3px; width: calc((100% - 6px) / var(--n)); border-radius: var(--radius-pill); background: var(--bg-ink); transform: translateX(calc(var(--i) * 100%)); transition: transform var(--dur-base) var(--ease-out); }
.pills button { position: relative; min-width: 52px; height: 30px; border-radius: var(--radius-pill); color: var(--ink-2); font-size: 13px; font-weight: 600; transition: color var(--dur-fast); }
.pills button:hover { color: var(--ink-1); }
.pills [aria-pressed=true], .pills [aria-pressed=true]:hover { color: #fff; }
.figure h1 { display: flex; align-items: baseline; gap: 14px; margin-top: clamp(28px, 4.6dvh, 48px); font-size: 22px; font-weight: 700; white-space: nowrap; }
.figure .giant { margin-left: -.05em; }
.alert { display: inline-flex; align-items: center; gap: 10px; margin-top: clamp(20px, 3dvh, 32px); font-size: 18px; font-weight: 700; white-space: nowrap; }
.alert i { font-style: normal; color: var(--ink-3); }
.alert .el-icon { margin-left: 2px; font-size: 16px; transition: transform var(--dur-fast) var(--ease-out); }
.china { display: flex; align-items: center; gap: 8px; margin-top: 14px; color: var(--ink-2); font-size: 14px; }
.china b { color: var(--accent-vermilion); font-size: 16px; }
.china:hover span { text-decoration: underline; text-underline-offset: 5px; }
.alert:hover .el-icon { transform: translateX(3px); }
.alert:hover span { text-decoration: underline; text-decoration-thickness: 1px; text-underline-offset: 6px; }

/* 全页唯一的纯黑模块 */
.spotlight { grid-area: spotlight; display: flex; flex-direction: column; min-height: 0; border-color: var(--bg-ink); background: var(--bg-ink); color: #fff; }
.spotlight :focus-visible { outline-color: #fff; }
.spotlight .empty { color: rgba(255, 255, 255, .7); }
.rate { display: flex; align-items: flex-end; justify-content: space-between; gap: 24px; margin-top: clamp(18px, 2.8dvh, 28px); }
.rate .giant { margin-left: -.04em; }
.rate small { margin-left: .06em; font-size: .5em; font-weight: 700; letter-spacing: 0; }
.tally { display: grid; gap: 3px; min-width: 112px; color: rgba(255, 255, 255, .72); font-size: 13px; }
.tally li { display: flex; align-items: center; gap: 8px; }
.tally b { margin-left: auto; color: #fff; font-size: 15px; }
.tally li::before { content: ''; width: 4px; height: 12px; border-radius: 4px; background: var(--tone); }
.completed { --tone: #fff; }
.overdue { --tone: var(--accent-vermilion); }
.ongoing { --tone: rgba(255, 255, 255, .28); }
.bars { flex: 1; display: flex; min-height: 72px; margin: 24px -4px 0; }
.bar { flex: 1; display: flex; align-items: flex-end; justify-content: center; min-width: 0; height: 100%; border-radius: 6px; outline-offset: -1px; }
.bar i {
  width: min(58%, 9px);
  border-radius: var(--radius-pill);
  background: var(--tone);
  transition: height 520ms var(--ease-out) calc(var(--i) * 12ms), opacity var(--dur-fast);
}
.bar.out i { opacity: .2; }
.probing .bar:not(.on) i { opacity: .42; }
.probing .bar.out:not(.on) i { opacity: .16; }
.bar.ongoing.on i { background: rgba(255, 255, 255, .62); }
.readout { display: flex; align-items: center; justify-content: space-between; gap: 16px; height: 44px; margin-top: 18px; }
.readout p { min-width: 0; color: rgba(255, 255, 255, .72); font-size: 13px; line-height: 1.6; }
.readout strong { display: block; overflow: hidden; color: #fff; font-size: 14px; white-space: nowrap; text-overflow: ellipsis; }
.readout .late { color: #ff6a4d; }
.readout a { flex: none; padding: 7px 16px; border-radius: var(--radius-pill); background: rgba(255, 255, 255, .14); font-size: 13px; font-weight: 600; transition: background var(--dur-fast), color var(--dur-fast); }
.readout a:hover { background: #fff; color: var(--ink-1); }

/* ---------- 地球仪主舞台 ---------- */
.stage { grid-area: stage; position: relative; overflow: hidden; padding: 0; border-radius: var(--radius-stage); }
.sphere { position: absolute; inset: 0; border-radius: inherit; }
.stage-head { position: absolute; top: 24px; left: 28px; pointer-events: none; }
.stage-head p { margin-top: 2px; color: var(--ink-3); font-size: 12px; }
.stage-head button { margin-left: 8px; pointer-events: auto; }
.controls, .directory { display: flex; align-items: center; border: 1px solid var(--border-hair); border-radius: var(--radius-pill); background: #fff; font-size: 13px; }
.controls { position: absolute; top: 18px; right: 18px; padding: 3px; }
.controls span { padding: 0 8px 0 13px; font-weight: 600; white-space: nowrap; }
.stage-foot { position: absolute; inset: auto 24px 20px 20px; display: flex; align-items: center; justify-content: space-between; gap: 12px; pointer-events: none; }
.directory { flex: none; gap: 8px; height: 38px; padding: 0 16px; font-weight: 600; pointer-events: auto; transition: border-color var(--dur-fast); }
.directory:hover { border-color: var(--border-ink); }
.directory b { color: var(--ink-3); }
.legend { display: flex; align-items: center; gap: 7px; padding: 5px 12px; border-radius: var(--radius-pill); background: rgba(255, 255, 255, .9); color: var(--ink-2); font-size: 12px; white-space: nowrap; }
.legend i { width: 9px; height: 9px; border: 2px solid var(--ink-1); border-radius: 50%; background: #fff; }
.legend .many { margin-left: 12px; border: 0; background: var(--accent-vermilion); }
.legend .order { display: flex; align-items: center; gap: 7px; margin-left: 12px; }
.legend .order i { width: 18px; height: 0; border: 0; border-top: 1px dashed var(--ink-1); border-radius: 0; }
.dossier {
  position: absolute;
  left: 20px;
  bottom: 20px;
  width: min(326px, calc(100% - 40px));
  max-height: calc(100% - 100px);
  overflow-y: auto;
  padding: 18px 22px 10px;
  border: 1px solid var(--border-hair);
  border-radius: 20px;
  background: #fff;
  box-shadow: var(--shadow-popover);
}
.close { position: absolute; top: 12px; right: 12px; }
.back { display: flex; align-items: center; gap: 6px; height: 22px; color: var(--ink-3); font-size: 12px; }
.back:hover { color: var(--ink-1); }
.dossier h3 { display: flex; align-items: baseline; justify-content: space-between; margin-top: 8px; font-size: 26px; font-weight: 700; line-height: 1.3; }
.dossier h3 small { font-size: 14px; }
.dossier .back + h3 { margin-top: 10px; }
.dossier > h3:only-of-type:not(.back + h3) { margin: 0 0 10px; font-size: 18px; }
.summary { margin: 2px 0 14px; color: var(--ink-2); font-size: 13px; }
.event, .focus-action { position: relative; display: block; padding: 11px 26px 11px 0; border-top: 1px solid var(--border-hair); font-size: 12px; color: var(--ink-3); }
.event strong, .focus-action strong { display: block; color: var(--ink-1); font-size: 14px; line-height: 1.5; text-wrap: balance; }
.event .el-icon { position: absolute; right: 2px; bottom: 15px; color: var(--ink-1); transition: transform var(--dur-fast) var(--ease-out); }
.event:hover .el-icon { transform: translateX(3px); }
.event:hover strong, .focus-action:hover strong { text-decoration: underline; text-decoration-thickness: 1px; text-underline-offset: 4px; }
.focus-action span { color: var(--accent-amber); font-size: 13px; font-weight: 700; }
.focus-action .late { color: var(--accent-vermilion); }
.host-row { display: flex; align-items: center; gap: 12px; width: 100%; min-height: 40px; border-top: 1px solid var(--border-hair); font-size: 14px; }
.host-row span { margin-left: auto; color: var(--ink-3); font-size: 13px; }
.host-row:hover { font-weight: 700; }
.card-enter-active, .card-leave-active { transition: opacity var(--dur-base) var(--ease-out), transform var(--dur-base) var(--ease-out); }
.card-enter-from, .card-leave-to { opacity: 0; transform: translateX(-24px); }

/* ---------- 功能入口：瑞士锐角 ---------- */
.index { display: grid; grid-template-columns: repeat(8, 1fr); border-top: 1px solid var(--border-ink); border-bottom: 1px solid var(--border-hair); }
.index a { display: flex; align-items: baseline; gap: 8px; min-width: 0; padding: 18px 12px; white-space: nowrap; transition: background var(--dur-fast), color var(--dur-fast); }
.index a + a { border-left: 1px solid var(--border-hair); }
.index strong { font-size: 15px; }
.no { color: var(--ink-3); font-size: 12px; font-weight: 600; }
.count { margin-left: auto; color: var(--ink-2); font-size: 13px; }
.count.red { color: var(--accent-vermilion); font-weight: 600; }
.index .no, .count { transition: color var(--dur-fast); }
.index a:focus-visible { outline-offset: -4px; }
@media (hover: hover) {
  .index a:hover { background: var(--bg-ink); color: #fff; }
  .index a:hover span { color: rgba(255, 255, 255, .76); }
}

@media (max-width: 1640px) {
  .index a { flex-wrap: wrap; gap: 0 8px; padding: 12px; }
  .count { flex-basis: 100%; margin: 0; }
}
@media (max-width: 1280px) {
  .module { padding: 24px 26px; }
  .stage { padding: 0; }
}
@media (max-width: 1080px) {
  .overview { display: block; height: auto; }
  .hero { grid-template: 'figure spotlight' auto 'stage stage' min(78vw, 680px) / minmax(0, 1fr) minmax(0, 1fr); gap: 16px; }
  .figure { display: flex; flex-direction: column; }
  .alert { margin-top: auto; padding-top: 24px; font-size: 16px; }
  .rate { flex-direction: column; align-items: stretch; }
  .tally { grid-auto-flow: column; }
  .tally li { gap: 5px; font-size: 12px; }
  .tally b { margin-left: 0; }
  .bars { flex: none; height: 110px; }
  .pills button { min-width: 44px; }
  .index { margin-top: 20px; grid-template-columns: repeat(4, 1fr); }
  .index a { flex-wrap: wrap; padding: 14px 12px; }
  .count { flex-basis: 100%; margin: 0; }
}
@media (max-width: 850px) {
  .overview { padding-block: 14px 40px; }
  .hero { grid-template: 'figure' auto 'stage' auto 'spotlight' auto / minmax(0, 1fr); gap: 12px; }
  .module { padding: 20px; }
  .stage { padding: 0; }
  .sphere { position: relative; inset: auto; height: min(118vw, 620px); }
  .stage-head { top: 16px; left: 20px; }
  .controls { top: 12px; right: 12px; }
  .controls span, .legend .order { display: none; }
  .stage-foot { position: static; padding: 0 8px 18px 14px; margin-top: -8px; }
  .dossier { position: relative; inset: auto; width: auto; max-height: none; margin: 0 10px 10px; box-shadow: none; }
  .card-enter-from, .card-leave-to { transform: translateY(12px); }
  .bars { height: 148px; }
  .index { grid-template-columns: 1fr; }
  .index a { flex-wrap: nowrap; padding: 15px 4px; }
  .index a + a { border-left: 0; border-top: 1px solid var(--border-hair); }
  .count { flex-basis: auto; margin-left: auto; }
}
@media (max-width: 680px) {
  .giant { font-size: 88px; }
  .pills { flex: 1; }
  .pills button { min-width: 0; height: 36px; }
}
</style>
