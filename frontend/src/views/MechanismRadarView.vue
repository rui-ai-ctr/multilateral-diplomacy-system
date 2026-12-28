<template>
  <div class="mechanisms-page" :aria-busy="loading">
    <h1 class="sr-only">机制对比</h1>

    <!-- 概览：各机制办过几场会，议题落在哪些领域 -->
    <div class="overview">
      <section class="module v5-rise" aria-labelledby="coverage-title">
        <header>
          <h2 id="coverage-title">多边机制覆盖</h2>
          <p class="key"><span v-if="mechanisms.length">点击机制加入或移出对比，已选 {{ chosen.length }}/{{ MAX }}</span><i></i>一点一场<template v-if="lateSummits.size"><i class="late"></i>有逾期承诺</template></p>
        </header>
        <ul v-if="coverage.length" class="dots-grid">
          <li v-for="(m, i) in coverage" :key="m.code" :style="{ '--i': i }" :class="{ on: isSelected(m.code) }" @mouseenter="emphasize(m.code)" @mouseleave="emphasize('')">
            <button type="button" class="pick" :aria-pressed="isSelected(m.code)" :aria-disabled="!m.id || isLocked(m.code)" :aria-label="`${m.code} ${m.name}，加入对比`" @click="toggle(m.code)" @focus="emphasize(m.code)" @blur="emphasize('')">
              <span class="slot"><Transition name="mark"><SeriesMark v-if="isSelected(m.code)" :mark="markOf(m.code)" /><i v-else class="plus"></i></Transition></span>
              <b>{{ m.code }}</b>
              <span class="name">{{ m.name }}</span>
            </button>
            <span v-if="m.events.length" class="dots">
              <el-tooltip v-for="(c, n) in m.events" :key="c.id" :content="c.title" effect="light" placement="top" :hide-after="0" :enterable="false" :trigger="['hover', 'focus']">
                <router-link :to="`/trace/${c.id}`" :style="{ '--n': n }" :class="{ late: lateSummits.has(c.id) }" :aria-label="c.title + (lateSummits.has(c.id) ? '，有逾期承诺' : '')"></router-link>
              </el-tooltip>
            </span>
            <span v-else class="dots plain" aria-hidden="true"><i v-for="n in m.count" :key="n"></i></span>
            <router-link v-if="m.id" class="count" :to="ledgerOf(m.id)" :aria-label="`在会议台账查看 ${m.code} 的 ${m.count} 场会议`">{{ m.count }} 场</router-link>
            <span v-else class="count">{{ m.count }} 场</span>
          </li>
        </ul>
        <p v-else class="empty">{{ loading ? '正在读取机制…' : '机制概览暂时无法读取。' }}</p>
      </section>

      <section class="module v5-rise" :style="{ '--v5-i': 1 }" aria-labelledby="agenda-title">
        <header>
          <h2 id="agenda-title">核心议题分布</h2>
          <p v-if="stats">共 {{ stats.kpi.agenda_count }} 项</p>
        </header>
        <ul v-if="domains.length" class="domains">
          <li v-for="(d, i) in domains" :key="d.name" :style="{ '--i': i }">
            <span>{{ d.name }}</span>
            <i class="track"><i :style="{ width: d.width + '%' }"></i></i>
            <b>{{ d.value }}</b><small>{{ d.share }}%</small>
          </li>
        </ul>
        <p v-else class="empty">{{ loading ? '正在读取议题…' : '议题分布暂时无法读取。' }}</p>
      </section>
    </div>

    <!-- 对比：选择 2 至 4 个机制 -->
    <section class="compare v5-rise" :style="{ '--v5-i': 2 }" aria-labelledby="compare-title">
      <header class="compare-head">
        <h2 id="compare-title">五维治理效能对比</h2>
        <p role="status">已选 {{ chosen.length }} 个，{{ selectionHint }}</p>
        <button type="button" class="link" :disabled="!mechanisms.length" @click="selectDefault">恢复默认对比组</button>
      </header>
      <div v-if="mechanisms.length" class="presets" role="group" aria-label="预设对比组">
        <button v-for="p in presets" :key="p.name" type="button" :disabled="p.codes.length < MIN" :aria-pressed="isCurrent(p.codes)" @click="selectCodes(p.codes)"><b>{{ p.name }}</b>{{ p.codes.join('·') }}</button>
      </div>
      <div v-if="mechanisms.length" class="pills" role="group" aria-label="选择对比机制">
        <button v-for="m in mechanisms" :key="m.code" type="button" :class="{ on: isSelected(m.code) }" :aria-pressed="isSelected(m.code)" :aria-disabled="isLocked(m.code)"
          @click="toggle(m.code)" @mouseenter="emphasize(m.code)" @mouseleave="emphasize('')" @focus="emphasize(m.code)" @blur="emphasize('')">
          <SeriesMark v-if="isSelected(m.code)" :mark="markOf(m.code)" /><b>{{ m.code }}</b>{{ m.name }}
        </button>
      </div>

      <div class="stage">
        <div class="module radar-module">
          <div ref="radarRef" class="radar" role="img" :aria-label="`${chosen.map((m) => m.code).join('、')} 的五维得分雷达图，数值见对比矩阵`" :class="{ hidden: !mechanisms.length }"></div>
          <div v-if="!mechanisms.length" class="empty radar-empty">
            <p>{{ loading ? '正在读取评估数据…' : failed ? '评估数据读取失败。' : '暂无机制评估数据，录入会议后自动生成。' }}</p>
            <button v-if="failed && !loading" type="button" class="link" @click="load">重新加载</button>
          </div>
        </div>

        <div v-if="chosen.length" class="matrix-wrap">
          <table class="scores">
            <caption>量化对比矩阵<span>加粗为该维度领先，点击机制排序</span></caption>
            <thead>
              <tr>
                <th scope="col">维度</th>
                <th v-for="m in chosen" :key="m.code" scope="col" :aria-sort="sort.code === m.code ? (sort.desc ? 'descending' : 'ascending') : undefined" @mouseenter="emphasize(m.code)" @mouseleave="emphasize('')">
                  <button type="button" :title="`按 ${m.code} 得分排序`" @click="sortBy(m.code)"><SeriesMark :mark="markOf(m.code)" />{{ m.code }}<i class="caret" :class="{ on: sort.code === m.code, up: sort.code === m.code && !sort.desc }" aria-hidden="true"></i></button>
                </th>
              </tr>
            </thead>
            <TransitionGroup tag="tbody" name="row">
              <tr v-for="d in sortedDimensions" :key="d.key">
                <th scope="row">{{ d.name }}</th>
                <td v-for="m in chosen" :key="m.code" :class="{ lead: isLeader(m, d.key, chosen) }">
                  {{ score(m, d.key) }}<span v-if="isLeader(m, d.key, chosen)" class="sr-only">，领先</span>
                  <small>{{ sampleOf(m, d.key) }}</small>
                </td>
              </tr>
            </TransitionGroup>
            <tfoot>
              <tr>
                <th scope="row">五维均值</th>
                <td v-for="m in chosen" :key="m.code" :class="{ lead: average(m) === topAverage }">{{ average(m).toFixed(1) }}</td>
              </tr>
            </tfoot>
          </table>
          <dl v-if="takeaways.length" class="takeaways">
            <div v-for="t in takeaways" :key="t.label"><dt>{{ t.label }}</dt><dd>{{ t.text }}</dd></div>
          </dl>
        </div>
      </div>

      <div v-if="mechanisms.length" class="formula">
        <h3>计分口径</h3>
        <dl>
          <div v-for="f in FORMULAS" :key="f.name"><dt>{{ f.name }}</dt><dd>{{ f.rule }}</dd></div>
        </dl>
        <p>各项满分 100，超出按 100 计。<template v-if="thin.length">{{ thin.join('、') }} 仅有 1 场会议入库，样本较小，分数宜结合原始数量阅读。</template></p>
      </div>
    </section>

    <section class="all v5-rise" :style="{ '--v5-i': 3 }" aria-labelledby="all-title">
      <header class="compare-head"><h2 id="all-title">全部机制指标明细</h2><p>加粗为全体最高分，点击表头排序</p></header>
      <el-table :data="mechanisms" v-loading="loading" empty-text="暂无机制评估数据" :row-class-name="({ row }) => (isSelected(row.code) ? 'picked' : '')">
        <el-table-column label="机制" min-width="220">
          <template #default="{ row }"><b class="code">{{ row.code }}</b>{{ row.name }}</template>
        </el-table-column>
        <el-table-column prop="conference_count" label="会议" min-width="76" align="right" sortable>
          <template #default="{ row }"><router-link class="link" :to="ledgerOf(row.mechanism_id)" :aria-label="`在会议台账查看 ${row.code} 的 ${row.conference_count} 场会议`">{{ row.conference_count }} 场</router-link></template>
        </el-table-column>
        <el-table-column prop="action_count" label="行动" min-width="76" align="right" sortable />
        <el-table-column v-for="d in dimensions" :key="d.key" :label="d.name" min-width="122" align="right" sortable :sort-by="(row) => row.scores[d.key]">
          <template #default="{ row }"><span :class="{ lead: isLeader(row, d.key, mechanisms) }">{{ score(row, d.key) }}</span></template>
        </el-table-column>
      </el-table>
    </section>
  </div>
</template>

<script setup>
import { computed, h, nextTick, onBeforeUnmount, onMounted, reactive, ref, shallowRef } from 'vue'
import { ElMessage } from 'element-plus'
import http from '@/api/http'
import { INK, SERIES_MARKS, createChart, disposeChart, tooltipHtml, tooltipStyle } from '@/utils/chartTheme'

const MIN = 2
const MAX = 4
const DEFAULT_CODES = ['G20', 'BRICS', 'COP', 'FOCAC']

// 与数据库视图 v_mechanism_radar_metrics 的计算一致
const FORMULAS = [
  { name: '议题覆盖度', rule: '治理领域数 × 12 + 议题数 × 2.5' },
  { name: '成果产出率', rule: '场均成果文件数 × 40' },
  { name: '行动履约率', rule: '全部行动的平均进度' },
  { name: '参与广度', rule: '参会国家数 × 4' },
  { name: '风险可控度', rule: '非红灯行动占全部行动的百分比' }
]

// 图例标记：线型与节点形状和雷达图一致，不只靠颜色区分
const SHAPES = {
  circle: { tag: 'circle', attrs: { cx: 13, cy: 6, r: 3.2 } },
  rect: { tag: 'rect', attrs: { x: 10, y: 3, width: 6, height: 6 } },
  triangle: { tag: 'path', attrs: { d: 'M13 2.2L16.8 9H9.2Z' } }
}
const SeriesMark = ({ mark }) => {
  const { tag, attrs } = SHAPES[mark.symbol]
  return h('svg', { class: 'series-mark', width: 26, height: 12, viewBox: '0 0 26 12', 'aria-hidden': 'true' }, [
    h('path', { d: 'M0 6H26', stroke: mark.color, 'stroke-width': 2, 'stroke-dasharray': Array.isArray(mark.line) ? mark.line.join(' ') : undefined }),
    h(tag, { ...attrs, fill: mark.hollow ? '#fff' : mark.color, stroke: mark.hollow ? mark.color : '#fff', 'stroke-width': mark.hollow ? 1.6 : 1 })
  ])
}
SeriesMark.props = ['mark']

const loading = ref(false)
const failed = ref(false)

// ---------- 概览 ----------
const stats = shallowRef(null)
const conferences = shallowRef([])
const risks = shallowRef([])
const lateSummits = computed(() => new Set(risks.value.filter((a) => a.status !== 'completed' && a.days_remaining < 0).map((a) => a.conference_id)))
const coverage = computed(() => (stats.value?.by_mechanism || []).slice().sort((a, b) => b.count - a.count).map((m) => ({
  ...m,
  // 编号取自评估接口；未取到时该行只作展示
  id: mechanisms.value.find((x) => x.code === m.code)?.mechanism_id,
  events: conferences.value.filter((c) => c.mechanism_code === m.code).sort((a, b) => a.start_date.localeCompare(b.start_date))
})))
const domains = computed(() => {
  const rows = (stats.value?.by_domain || []).slice().sort((a, b) => b.value - a.value)
  const total = rows.reduce((n, d) => n + d.value, 0)
  return rows.map((d) => ({ ...d, share: Math.round(d.value / total * 100), width: d.value / rows[0].value * 100 }))
})

const ledgerOf = (id) => ({ path: '/conferences', query: { mechanism_id: id } })

// ---------- 选择 ----------
const dimensions = ref([])
const mechanisms = ref([])
// 按席位记录：选中期间机制的线型不变，取消后席位留给下一个
const seats = ref([])
const chosen = computed(() => mechanisms.value.filter((m) => seats.value.includes(m.code)))
const isSelected = (code) => seats.value.includes(code)
const markOf = (code) => SERIES_MARKS[seats.value.indexOf(code)]

// 到达上限时锁住未选项，到达下限时锁住已选项
const isLocked = (code) => (isSelected(code) ? chosen.value.length <= MIN : chosen.value.length >= MAX)
const selectionHint = computed(() => {
  if (chosen.value.length >= MAX) return '取消一个后可更换'
  if (chosen.value.length <= MIN) return '至少保留 2 个，可再添加'
  return '可再添加 1 个'
})
const toggle = (code) => {
  if (!mechanisms.value.some((m) => m.code === code)) return
  if (isLocked(code)) {
    ElMessage.info({ message: isSelected(code) ? `对比至少保留 ${MIN} 个机制` : `最多对比 ${MAX} 个机制，请先移出一个`, grouping: true })
    return
  }
  const next = [...seats.value]
  if (isSelected(code)) next[next.indexOf(code)] = null
  else {
    const free = next.indexOf(null)
    next[free < 0 ? next.length : free] = code
  }
  seats.value = next
  renderRadar()
}
const presetCodes = () => {
  const codes = mechanisms.value.map((m) => m.code)
  const preset = DEFAULT_CODES.filter((c) => codes.includes(c))
  return preset.length >= MIN ? preset : codes.slice(0, 3)
}
const selectCodes = (codes) => {
  // 已在席的机制沿用原线型，其余依次补入空位
  const next = seats.value.map((c) => (codes.includes(c) ? c : null))
  for (const code of codes) {
    if (next.includes(code)) continue
    const free = next.indexOf(null)
    next[free < 0 ? next.length : free] = code
  }
  seats.value = next
  renderRadar()
}
const selectDefault = () => selectCodes(presetCodes())

const presets = computed(() => {
  const known = (codes) => codes.filter((c) => mechanisms.value.some((m) => m.code === c))
  const top = mechanisms.value.filter((m) => m.action_count).sort((a, b) => b.scores.action_fulfillment - a.scores.action_fulfillment).slice(0, 3)
  return [
    { name: '经济治理', codes: known(['G20', 'BRICS', 'APEC']) },
    { name: '全球南方', codes: known(['BRICS', 'SCO', 'FOCAC', 'C+C5']) },
    { name: '履约前三', codes: top.map((m) => m.code) }
  ]
})
const isCurrent = (codes) => codes.length === chosen.value.length && codes.every(isSelected)

// ---------- 分数 ----------
const valueOf = (m, key) => Number(m.scores[key]) || 0
const score = (m, key) => valueOf(m, key).toFixed(1)
const isLeader = (m, key, pool) => pool.length > 1 && valueOf(m, key) === Math.max(...pool.map((x) => valueOf(x, key)))
const average = (m) => {
  const keys = dimensions.value.map((d) => d.key)
  return keys.length ? Math.round((keys.reduce((sum, k) => sum + valueOf(m, k), 0) / keys.length) * 10) / 10 : 0
}
// 矩阵排序：同一机制依次为降序、升序、原始顺序。机制移出对比后恢复原始顺序
const sort = reactive({ code: '', desc: true })
const sortBy = (code) => {
  if (sort.code !== code) Object.assign(sort, { code, desc: true })
  else if (sort.desc) sort.desc = false
  else sort.code = ''
}
const sortedDimensions = computed(() => {
  const m = chosen.value.find((x) => x.code === sort.code)
  if (!m) return dimensions.value
  return [...dimensions.value].sort((a, b) => (valueOf(m, b.key) - valueOf(m, a.key)) * (sort.desc ? 1 : -1))
})
const topAverage = computed(() => Math.max(0, ...chosen.value.map(average)))
const sampleOf = (m, key) => ({
  agenda_coverage: `${m.agenda_count} 项议题`,
  outcome_output: `${m.conference_count} 场 ${m.doc_count} 份`,
  action_fulfillment: `${m.action_count} 项行动`,
  participation_breadth: `${m.participant_country_count} 国参会`,
  risk_control: `${Math.round(m.action_count * (100 - valueOf(m, key)) / 100)} 项红灯`
}[key] || '')
const thin = computed(() => chosen.value.filter((m) => m.conference_count === 1).map((m) => m.code))

// 研判要点全部由当前所选机制的分数推出
const takeaways = computed(() => {
  if (chosen.value.length < MIN || !dimensions.value.length) return []
  const spread = dimensions.value
    .map((d) => {
      const ranked = [...chosen.value].sort((a, b) => valueOf(b, d.key) - valueOf(a, d.key))
      const [top, low] = [ranked[0], ranked[ranked.length - 1]]
      return { name: d.name, top, low, gap: valueOf(top, d.key) - valueOf(low, d.key) }
    })
    .sort((a, b) => b.gap - a.gap)[0]
  const weakest = dimensions.value
    .map((d) => ({ name: d.name, avg: chosen.value.reduce((s, m) => s + valueOf(m, d.key), 0) / chosen.value.length }))
    .sort((a, b) => a.avg - b.avg)[0]
  const best = chosen.value.filter((m) => average(m) === topAverage.value).map((m) => m.code)
  return [
    { label: '综合领先', text: `${best.join('、')}，五维均值 ${topAverage.value.toFixed(1)}` },
    { label: '差距最大', text: spread.gap ? `${spread.name}，${spread.top.code} 比 ${spread.low.code} 高 ${spread.gap.toFixed(1)} 分` : '各维度得分一致' },
    { label: '共同短板', text: `${weakest.name}，所选机制平均 ${weakest.avg.toFixed(1)} 分` }
  ]
})

// ---------- 雷达图 ----------
const radarRef = ref(null)
let chart = null
let resizer = null
const emphasize = (code) => {
  if (!chart) return
  chart.dispatchAction({ type: 'downplay', seriesIndex: 0 })
  const dataIndex = chosen.value.findIndex((m) => m.code === code)
  if (dataIndex >= 0) chart.dispatchAction({ type: 'highlight', seriesIndex: 0, dataIndex })
}
const reduced = window.matchMedia('(prefers-reduced-motion: reduce)')
const renderRadar = (duration = 420) => {
  if (!radarRef.value || !mechanisms.value.length) return
  chart ??= createChart(radarRef.value)
  // 左右两个维度名各占约五个字宽，先扣除再定半径，窄屏也不会被裁掉
  const { clientWidth: w, clientHeight: hgt } = radarRef.value
  const size = w < 420 ? 12 : 14
  const radius = Math.max(60, Math.min((w / 2 - size * 5 - 26) / 0.951, Math.min(w, hgt) * 0.39))
  chart.setOption(
    {
      animation: !reduced.matches,
      animationDuration: duration,
      animationDurationUpdate: duration,
      animationEasing: 'cubicOut',
      animationEasingUpdate: 'cubicOut',
      tooltip: tooltipStyle({
        trigger: 'item',
        formatter: (p) => tooltipHtml(p.name, dimensions.value.map((d, i) => ({ label: d.name, value: Number(p.value[i]).toFixed(1) })))
      }),
      radar: {
        indicator: dimensions.value.map((d) => ({ name: d.name, max: d.max })),
        radius,
        center: ['50%', '54%'],
        splitNumber: 5,
        shape: 'polygon',
        axisName: { color: INK.primary, fontSize: size, fontWeight: 600, padding: [4, 6] },
        axisLine: { lineStyle: { color: INK.hair } },
        splitLine: { lineStyle: { color: INK.hair } },
        splitArea: { show: false }
      },
      series: [
        {
          type: 'radar',
          emphasis: { focus: 'self', lineStyle: { width: 3 } },
          data: chosen.value.map((m) => {
            const { color, line, symbol, hollow } = markOf(m.code)
            return {
              // 以席位为标识：换入新机制时，同一线型从旧轮廓平滑变形
              id: `seat-${seats.value.indexOf(m.code)}`,
              name: `${m.code} ${m.name}`,
              value: m.radar_vector,
              symbol,
              symbolSize: 9,
              itemStyle: hollow ? { color: '#fff', borderColor: color, borderWidth: 2 } : { color, borderColor: '#fff', borderWidth: 1.5 },
              lineStyle: { width: 2, color, type: line },
              areaStyle: { color, opacity: 0 },
              emphasis: { areaStyle: { opacity: 0.14 } }
            }
          })
        }
      ]
    },
    true
  )
}

let alive = true
const load = async () => {
  loading.value = true
  const [radar, dash, confs, risk] = await Promise.allSettled([
    http.get('/analytics/mechanism-radar'),
    http.get('/analytics/dashboard'),
    // 仅用于圆点的会议名称、链接与逾期标记，失败时退回纯计数圆点
    http.get('/conferences', { silent: true }),
    http.get('/audit/risks', { silent: true })
  ])
  if (!alive) return
  failed.value = radar.status === 'rejected'
  if (dash.status === 'fulfilled') stats.value = dash.value
  if (confs.status === 'fulfilled') conferences.value = confs.value
  if (risk.status === 'fulfilled') risks.value = risk.value.items
  if (radar.status === 'fulfilled') {
    dimensions.value = radar.value.dimensions
    mechanisms.value = radar.value.mechanisms
    // 过滤掉数据中不存在的默认机制
    seats.value = presetCodes()
  }
  loading.value = false
  await nextTick()
  if (alive) renderRadar()
}

onMounted(() => {
  load()
  resizer = new ResizeObserver(() => chart && renderRadar(0))
  resizer.observe(radarRef.value)
})
onBeforeUnmount(() => {
  alive = false
  resizer?.disconnect()
  // 等换页淡出后再释放，免得雷达图先于页面消失
  const leaving = chart
  chart = null
  setTimeout(() => disposeChart(leaving), 300)
})
</script>

<style scoped>
.mechanisms-page { min-width: 0; font-variant-numeric: tabular-nums; }
ul, dl, dd { margin: 0; padding: 0; list-style: none; }
button { padding: 0; border: 0; background: none; color: inherit; cursor: pointer; }
.link { color: var(--ink-1); font-size: 13px; white-space: nowrap; text-decoration: underline; text-decoration-color: var(--border-strong); text-underline-offset: 5px; transition: text-decoration-color var(--dur-fast); }
.link:hover { text-decoration-color: var(--accent-land); }
.empty { padding: 28px 0; color: var(--ink-3); }
.lead { font-weight: 700; color: var(--ink-1); }

/* ---------- 数据模块：超级圆角 ---------- */
.module { transition: transform var(--dur-base) var(--ease-out), box-shadow var(--dur-base) var(--ease-out); }
@media (hover: hover) {
  .module:hover { box-shadow: var(--shadow-lift); transform: translateY(-2px); }
}
.module { min-width: 0; padding: 28px 32px; border: 1px solid var(--border-hair); border-radius: var(--radius-bento); background: var(--bg-surface); box-shadow: var(--shadow-bento); }
.overview { display: grid; grid-template-columns: minmax(0, 7fr) minmax(0, 5fr); gap: 20px; }
.overview header { display: flex; align-items: baseline; justify-content: space-between; gap: 16px; }
.overview h2 { font-size: 17px; font-weight: 700; }
.overview header p { color: var(--ink-3); font-size: 12px; }
.key { display: flex; align-items: center; gap: 7px; }
.key i { width: 8px; height: 8px; border-radius: 50%; background: var(--accent-done); }
.key span { margin-right: 12px; }
.key .late { margin-left: 10px; background: var(--accent-overdue); }

.dots-grid { display: grid; grid-auto-flow: column; grid-template: repeat(5, 40px) / minmax(0, 1fr) minmax(0, 1fr); column-gap: 36px; margin-top: 18px; }
.dots-grid li { position: relative; display: flex; align-items: center; min-width: 0; border-top: 1px solid var(--border-hair); font-size: 13px; animation: v5-rise 360ms var(--ease-out) calc(var(--i) * 30ms + 80ms) backwards; }
/* 整行可点；圆点与场数链接浮在其上 */
.pick { display: flex; flex: 1; align-items: center; min-width: 0; height: 100%; text-align: left; }
.pick::after { content: ''; position: absolute; inset: 0 -8px; transition: background-color var(--dur-fast); }
.pick:focus-visible { outline: none; }
.pick:focus-visible::after { outline: 2px solid var(--ink-1); outline-offset: -2px; }
.pick[aria-disabled=true] { cursor: default; }
.dots-grid b { position: relative; z-index: 1; flex: none; width: 62px; font-size: 14px; pointer-events: none; }
.slot { position: relative; z-index: 1; display: grid; flex: none; align-items: center; width: 36px; height: 12px; pointer-events: none; }
.slot > * { grid-area: 1 / 1; }
.plus { width: 9px; height: 9px; margin-left: 8px; background: linear-gradient(var(--ink-3) 0 0) center / 9px 1px no-repeat, linear-gradient(var(--ink-3) 0 0) center / 1px 9px no-repeat; }
.mark-enter-active, .mark-leave-active { transition: opacity var(--dur-base) var(--ease-out), transform var(--dur-base) var(--ease-out); transform-origin: left; }
.mark-enter-from, .mark-leave-to { opacity: 0; transform: scaleX(.3); }
@media (hover: hover) {
  .dots-grid li:hover .pick::after { background-color: var(--bg-hover); }
}
.name { position: relative; z-index: 1; overflow: hidden; pointer-events: none; color: var(--ink-2); white-space: nowrap; text-overflow: ellipsis; }
.dots { position: relative; z-index: 1; display: flex; flex: none; margin-left: auto; padding-left: 10px; }
.dots a { display: grid; place-items: center; width: 24px; height: 30px; border-radius: 50%; }
.dots a::before, .plain i { content: ''; width: 13px; height: 13px; border-radius: 50%; background: var(--accent-done); transition: transform var(--dur-fast) var(--ease-out); }
.dots a { animation: dot-in 280ms var(--ease-out) calc((var(--i) + var(--n)) * 30ms + 160ms) backwards; }
@keyframes dot-in { from { opacity: 0; transform: scale(.2); } }
.plain i { margin: 0 5.5px; }
.dots a:hover::before { transform: scale(1.35); }
.dots .late::before { background: var(--accent-overdue); }
.count { position: relative; z-index: 1; flex: none; width: 44px; color: var(--ink-2); line-height: 30px; text-align: right; }
a.count { text-decoration: underline; text-decoration-color: var(--border-strong); text-underline-offset: 5px; transition: text-decoration-color var(--dur-fast), color var(--dur-fast); }
a.count:hover { color: var(--ink-1); text-decoration-color: var(--accent-land); }

.domains { display: grid; gap: 4px; margin-top: 16px; }
.domains li { display: grid; grid-template-columns: 68px minmax(0, 1fr) 28px 40px; align-items: center; height: 28px; font-size: 13px; }
.track { display: block; height: 8px; border-radius: 8px; background: var(--track); }
.track i { display: block; height: 100%; border-radius: 8px; background: var(--accent-done); animation: v5-bar-grow 380ms var(--ease-out) calc(var(--i) * 30ms + 120ms) backwards; }
.domains b { font-size: 15px; text-align: right; }
.domains small { color: var(--ink-3); font-size: 12px; text-align: right; }

/* ---------- 对比 ---------- */
.compare, .all { margin-top: 56px; }
.compare-head { display: flex; align-items: baseline; gap: 20px; padding-top: 18px; border-top: 1px solid var(--border-strong); }
.compare-head h2 { font-size: 22px; font-weight: 700; letter-spacing: -.01em; }
.compare-head p { color: var(--ink-3); font-size: 13px; }
.compare-head .link { margin-left: auto; }
/* 预设组：锐角文字按钮，选中时左侧朱红线撑开 */
.presets { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); margin-top: 18px; border-block: 1px solid var(--border-hair); }
.presets button { position: relative; display: flex; align-items: baseline; gap: 12px; min-height: 44px; padding: 11px 16px; color: var(--ink-2); font-size: 13px; text-align: left; transition: background-color var(--dur-fast), color var(--dur-fast); }
.presets button + button { border-left: 1px solid var(--border-hair); }
.presets b { color: var(--ink-1); font-size: 14px; white-space: nowrap; }
.presets button::before { content: ''; position: absolute; inset: 0 auto 0 -1px; width: 3px; background: var(--accent-land); transform: scaleY(0); transition: transform var(--dur-base) var(--ease-out); }
.presets [aria-pressed=true] { background: var(--bg-surface); color: var(--ink-1); }
.presets [aria-pressed=true]::before { transform: none; }
.presets button:hover:not(:disabled) { background: var(--bg-surface); color: var(--ink-1); }
.pills { display: flex; flex-wrap: wrap; gap: 8px 6px; margin-top: 14px; }
.pills button { display: flex; align-items: center; gap: 6px; height: 38px; padding: 0 9px; border: 1px solid var(--border-hair); border-radius: var(--radius-pill); background: var(--bg-surface); color: var(--ink-2); font-size: 13px; white-space: nowrap; transition: border-color var(--dur-fast), color var(--dur-fast); }
.pills b { color: var(--ink-1); }
.pills button:hover:not([aria-disabled=true]), .pills .on { border-color: var(--border-ink); }
.pills .on { color: var(--ink-1); box-shadow: inset 0 0 0 1px var(--border-ink); }
.pills button[aria-disabled=true]:not(.on), .pills button[aria-disabled=true]:not(.on) b { background: none; color: var(--ink-3); }
.series-mark { flex: none; }

.stage { display: grid; grid-template-columns: minmax(0, 1fr) minmax(0, 1fr); gap: clamp(28px, 3.2vw, 56px); margin-top: 24px; }
.radar-module { position: relative; min-height: 540px; padding: 0; }
.radar { position: absolute; inset: 8px; }
.hidden { visibility: hidden; }
.radar-empty { position: absolute; inset: 0; display: grid; place-content: center; justify-items: center; gap: 10px; }

/* 矩阵与口径：瑞士锐角，只用横线 */
.matrix-wrap { position: relative; min-width: 0; overflow-x: auto; display: flex; flex-direction: column; }
.scores { width: 100%; border-collapse: collapse; }
caption { padding-bottom: 12px; font-size: 17px; font-weight: 700; text-align: left; }
caption span { float: right; color: var(--ink-3); font-size: 12px; font-weight: 400; line-height: 27px; }
.scores th, .scores td { padding: 10px 0 10px 12px; border-bottom: 1px solid var(--border-hair); font-weight: 400; text-align: right; }
.scores th:first-child { padding-left: 0; text-align: left; font-size: 14px; white-space: nowrap; }
.scores thead th { border-block: 1px solid var(--border-strong); font-size: 13px; font-weight: 700; }
.scores thead th:first-child { font-size: 13px; font-weight: 400; color: var(--ink-3); }
.scores thead button { display: inline-flex; align-items: center; gap: 7px; min-height: 24px; font-weight: 700; }
.scores thead button:hover { text-decoration: underline; text-underline-offset: 5px; }
.caret { width: 7px; height: 5px; background: var(--border-strong); clip-path: polygon(0 0, 100% 0, 50% 100%); transition: background-color var(--dur-fast), transform var(--dur-base) var(--ease-out); }
.caret.on { background: var(--accent-land); }
.caret.up { transform: rotate(180deg); }
.row-move { transition: transform 360ms var(--ease-out); }
.scores td { color: var(--ink-2); font-size: 20px; line-height: 1.25; letter-spacing: -.01em; }
.scores small { display: block; color: var(--ink-3); font-size: 12px; font-weight: 400; letter-spacing: 0; line-height: 1.5; white-space: nowrap; }
.scores .lead { color: var(--ink-1); font-weight: 700; }
.scores tfoot :is(th, td) { border-bottom: 1px solid var(--border-strong); }
.scores tfoot th { font-weight: 700; }
.takeaways { margin-top: auto; padding-top: 16px; font-size: 13px; }
.takeaways div { display: flex; gap: 16px; padding-block: 2px; }
.takeaways dt { flex: none; font-weight: 700; }
.takeaways dd { color: var(--ink-2); }

.formula { display: grid; grid-template-columns: 96px minmax(0, 1fr); gap: 8px 24px; margin-top: 28px; padding-top: 14px; border-top: 1px solid var(--border-hair); color: var(--ink-3); font-size: 13px; }
.formula h3 { color: var(--ink-1); font-size: 13px; font-weight: 700; }
.formula dl { display: flex; flex-wrap: wrap; gap: 2px 32px; }
.formula dl div { display: flex; gap: 8px; }
.formula dt { color: var(--ink-1); }
.formula > p { grid-column: 2; }

/* ---------- 明细 ---------- */
.all .el-table { margin-top: 16px; --el-table-bg-color: transparent; --el-table-tr-bg-color: transparent; --el-table-header-bg-color: transparent; --el-table-row-hover-bg-color: var(--bg-hover); background: none; border-top: 1px solid var(--border-hair); }
.all .code { display: inline-block; width: 68px; }
.all :deep(.el-table__cell:first-child .cell) { padding-left: 14px; }
.all :deep(.picked td:first-child) { box-shadow: inset 3px 0 0 var(--ink-1); }

@media (max-width: 1280px) {
  .dots-grid { column-gap: 28px; }
  .name { display: none; }
}
@media (max-width: 1080px) {
  .overview, .stage { grid-template-columns: minmax(0, 1fr); }
  .name { display: block; }
  .radar-module { min-height: 500px; }
  .takeaways { margin-top: 0; }
}
@media (max-width: 680px) {
  .module { padding: 20px; }
  .dots-grid { grid-auto-flow: row; grid-template: none / 1fr; grid-auto-rows: 44px; }
  .radar-module { padding: 0; }
  .compare-head { flex-wrap: wrap; gap: 4px 16px; }
  .compare-head .link { margin-left: 0; }
  .pills button { padding: 0 12px; }
  .presets { grid-template-columns: minmax(0, 1fr); }
  .presets button + button { border-left: 0; border-top: 1px solid var(--border-hair); }
  .presets button::before { left: 0; }
  .key span { display: none; }
  .scores { min-width: 420px; }
  caption span { float: none; margin-left: 12px; }
  .radar-module { min-height: 340px; }
  .formula { grid-template-columns: minmax(0, 1fr); }
  .formula > p { grid-column: 1; }
}
</style>
