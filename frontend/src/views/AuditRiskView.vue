<template>
  <section class="v5-page audit-page" aria-labelledby="audit-title">
    <header class="v5-head anim-rise">
      <div>
        <p class="v5-kicker">06 / 承诺履约风险与操作审计</p>
        <h1 id="audit-title">风险与审计</h1>
      </div>
      <div class="v5-head-actions">
        <el-button icon="Download" :disabled="!displayedRiskItems.length" @click="exportRiskCsv">导出风险 CSV</el-button>
        <el-button icon="Refresh" :loading="riskLoading || logLoading" @click="loadAll">刷新数据</el-button>
        <el-button v-if="auth.canWrite" type="primary" :loading="scanning" @click="triggerRiskScan">
          执行风险巡检
        </el-button>
      </div>
    </header>

    <!-- Super-rounded Bento Row: Animated Risk Counters + Deadline Timeline -->
    <section class="bento-risk-row">
      <div class="risk-cards" role="group" aria-label="按风险等级筛选落实行动">
        <button
          type="button"
          class="risk-bento is-red anim-rise"
          style="--delay: 40ms"
          :class="{ selected: activeRisk === 'red', pulsed: scanPulsed }"
          @click="filterRisk('red')"
        >
          <span class="rb-label"><i class="dot-red"></i>红灯高风险</span>
          <strong>{{ tweenRed }}</strong>
          <small>含已逾期与临期滞后项</small>
        </button>

        <button
          type="button"
          class="risk-bento is-amber anim-rise"
          style="--delay: 80ms"
          :class="{ selected: activeRisk === 'yellow', pulsed: scanPulsed }"
          @click="filterRisk('yellow')"
        >
          <span class="rb-label"><i class="dot-amber"></i>黄灯滞后预警</span>
          <strong>{{ tweenYellow }}</strong>
          <small>需重点跟踪进度</small>
        </button>

        <button
          type="button"
          class="risk-bento anim-rise"
          style="--delay: 120ms"
          :class="{ selected: activeRisk === 'green', pulsed: scanPulsed }"
          @click="filterRisk('green')"
        >
          <span class="rb-label"><i class="dot-ink"></i>绿灯正常推进</span>
          <strong>{{ tweenGreen }}</strong>
          <small>按计划推进或已办结</small>
        </button>

        <button
          type="button"
          class="risk-bento is-all anim-rise"
          style="--delay: 160ms"
          :class="{ selected: activeRisk === '', pulsed: scanPulsed }"
          @click="filterRisk('')"
        >
          <span class="rb-label">全部承诺</span>
          <strong>{{ tweenTotal }}</strong>
          <small>已完成 {{ summary.completed }} 项</small>
        </button>
      </div>

      <article class="timeline-bento anim-rise" style="--delay: 140ms" aria-labelledby="tl-title">
        <div class="tl-head">
          <div>
            <h2 id="tl-title">承诺到期时间轴</h2>
            <p>按多边机制排列未完成承诺，点击任意节点进入四级溯源</p>
          </div>
          <div class="tl-legend">
            <span><i class="dot-red"></i>已逾期</span>
            <span><i class="dot-amber"></i>14天内临期</span>
            <span><i class="dot-ink"></i>其余推进中</span>
          </div>
        </div>
        <div ref="timelineRef" class="timeline-canvas" role="img" aria-label="多边承诺到期时间轴"></div>
      </article>
    </section>

    <!-- Sharp Swiss Dual-Tab Console -->
    <section class="swiss-console anim-rise" style="--delay: 200ms" aria-label="风险队列与审计日志">
      <div class="console-bar">
        <div class="console-tabs" role="tablist">
          <button type="button" :class="{ active: activePanel === 'risks' }" @click="activePanel = 'risks'">
            落实行动风险 ({{ displayedRiskItems.length }})
          </button>
          <button type="button" :class="{ active: activePanel === 'alerts' }" @click="activePanel = 'alerts'">
            待处置预警 ({{ openAlerts.length }})
          </button>
          <button type="button" :class="{ active: activePanel === 'logs' }" @click="activePanel = 'logs'">
            操作审计日志 ({{ filteredLogs.length }})
          </button>
        </div>

        <div v-if="activePanel === 'risks'" class="bar-right">
          <el-select v-model="riskMechanism" clearable size="small" placeholder="全部机制" class="w-mech">
            <el-option v-for="m in riskMechOptions" :key="m" :label="m" :value="m" />
          </el-select>
          <el-input v-model="riskKeyword" clearable size="small" prefix-icon="Search" placeholder="搜索行动 / 会议 / 牵头机构" class="w-search" />
          <label class="overdue-toggle">
            <input type="checkbox" v-model="onlyOverdue" />
            <span>仅看已逾期</span>
          </label>
        </div>

        <div v-else-if="activePanel === 'alerts'" class="bar-right">
          <label class="overdue-toggle">
            <input type="checkbox" v-model="showHandled" />
            <span>同时显示已处置 ({{ alerts.length - openAlerts.length }})</span>
          </label>
        </div>

        <div v-else class="bar-right log-filters">
          <el-select v-model="logActionType" clearable size="small" placeholder="全部动作类型" class="w-type">
            <el-option v-for="t in actionTypeOptions" :key="t" :label="t" :value="t" />
          </el-select>
          <el-input v-model="logKeyword" clearable size="small" prefix-icon="Search" placeholder="搜索操作人 / 实体 / 变更值" class="w-search" />
          <span class="scope-note">仅检索最近 100 条</span>
        </div>
      </div>

      <!-- Risk Action Ledger -->
      <el-table
        v-if="activePanel === 'risks'"
        :data="displayedRiskItems"
        row-key="id"
        v-loading="riskLoading"
        class="swiss-table"
        empty-text="没有符合条件的落实行动"
      >
        <el-table-column label="状态" width="96">
          <template #default="{ row }">
            <span class="risk-tag" :class="row.risk_level">
              <i></i>{{ stateLabel(row) }}
            </span>
          </template>
        </el-table-column>
        <el-table-column label="所属会议" min-width="190" show-overflow-tooltip>
          <template #default="{ row }">
            <div class="cell-stack">
              <strong>{{ row.conference_title || '—' }}</strong>
              <span v-if="row.mechanism_code">{{ row.mechanism_code }}</span>
            </div>
          </template>
        </el-table-column>
        <el-table-column prop="title" label="落实行动" min-width="230" show-overflow-tooltip />
        <el-table-column prop="lead_agency" label="牵头机构" min-width="140" show-overflow-tooltip />
        <el-table-column label="截止日期" width="132">
          <template #default="{ row }">
            <div class="cell-stack">
              <time :datetime="row.due_date">{{ row.due_date }}</time>
              <span v-if="row.status === 'completed'">已办结</span>
              <span v-else :class="{ 'txt-red': row.days_remaining < 0, 'txt-amber': row.days_remaining >= 0 && row.days_remaining <= 14 }">
                {{ row.days_remaining < 0 ? `逾期 ${Math.abs(row.days_remaining)} 天` : `剩余 ${row.days_remaining} 天` }}
              </span>
            </div>
          </template>
        </el-table-column>
        <el-table-column label="当前进度" width="122">
          <template #default="{ row }">
            <div class="pct-inline">
              <div class="pct-track">
                <i :class="row.risk_level" :style="{ width: `${row.progress_pct}%` }"></i>
              </div>
              <span>{{ row.progress_pct }}%</span>
            </div>
          </template>
        </el-table-column>
        <el-table-column label="处置" width="84" align="right">
          <template #default="{ row }">
            <router-link class="dispose-link" :to="{ path: `/trace/${row.conference_id}`, query: { actionId: row.id } }">
              {{ row.status === 'completed' ? '查看' : '去处置' }} →
            </router-link>
          </template>
        </el-table-column>
      </el-table>

      <!-- 预警单：由巡检生成，人工处置后关闭 -->
      <el-table
        v-else-if="activePanel === 'alerts'"
        :data="displayedAlerts"
        row-key="id"
        v-loading="alertLoading"
        class="swiss-table"
        empty-text="没有待处置的预警，可执行一次风险巡检"
      >
        <el-table-column label="级别" width="96">
          <template #default="{ row }"><span class="risk-tag" :class="row.risk_level"><i></i>{{ riskLabel(row.risk_level) }}</span></template>
        </el-table-column>
        <el-table-column label="落实行动" min-width="250">
          <template #default="{ row }">
            <div class="cell-stack">
              <strong>{{ row.action_title }}</strong>
              <span>{{ row.mechanism_code }}，{{ row.lead_agency }}</span>
            </div>
          </template>
        </el-table-column>
        <el-table-column prop="reason" label="触发原因" min-width="180" />
        <el-table-column label="触发时间" width="168"><template #default="{ row }">{{ formatLocalTime(row.created_at) }}</template></el-table-column>
        <el-table-column label="处置情况" min-width="230">
          <template #default="{ row }">
            <div v-if="row.handled_at" class="cell-stack">
              <strong>{{ row.handle_note }}</strong>
              <span>{{ row.handled_by || '系统' }}，{{ formatLocalTime(row.handled_at) }}</span>
            </div>
            <span v-else class="txt-red">待处置</span>
          </template>
        </el-table-column>
        <el-table-column label="操作" width="140" align="right">
          <template #default="{ row }">
            <el-button v-if="auth.canWrite && !row.handled_at" size="small" link @click="handleAlert(row)">处置</el-button>
            <router-link class="dispose-link" :to="{ path: `/trace/${row.conference_id}`, query: { actionId: row.action_id } }">溯源</router-link>
          </template>
        </el-table-column>
      </el-table>

      <!-- Audit Log Stream (Explicit Old -> New Diff) -->
      <el-table
        v-else
        :data="filteredLogs"
        row-key="id"
        v-loading="logLoading"
        class="swiss-table"
        empty-text="没有符合条件的审计日志"
      >
        <el-table-column label="时间" width="168">
          <template #default="{ row }">
            <time :datetime="row.created_at">{{ formatLocalTime(row.created_at) }}</time>
          </template>
        </el-table-column>
        <el-table-column prop="actor_username" label="操作人" width="104" show-overflow-tooltip />
        <el-table-column label="动作类型" width="150" show-overflow-tooltip>
          <template #default="{ row }">
            <span class="type-box">{{ row.action_type }}</span>
          </template>
        </el-table-column>
        <el-table-column label="目标对象" width="128" show-overflow-tooltip>
          <template #default="{ row }">
            <span>{{ row.entity_type }}<template v-if="row.entity_id != null"> #{{ row.entity_id }}</template></span>
          </template>
        </el-table-column>
        <el-table-column label="变更前 → 变更后" min-width="210" show-overflow-tooltip>
          <template #default="{ row }">
            <span v-if="row.old_value && row.new_value" class="diff-cell">
              <del>{{ row.old_value }}</del> → <b>{{ row.new_value }}</b>
            </span>
            <span v-else>{{ row.new_value || row.old_value || '—' }}</span>
          </template>
        </el-table-column>
        <el-table-column prop="detail" label="审计说明" min-width="200" show-overflow-tooltip />
      </el-table>
    </section>
  </section>
</template>

<script setup>
import { computed, nextTick, onBeforeUnmount, onMounted, reactive, ref, shallowRef } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import http from '@/api/http'
import { useAuthStore } from '@/stores/auth'
import { createChart, disposeChart } from '@/utils/chartTheme'
import { useTweenNumber } from '@/utils/tween'

const router = useRouter()
const auth = useAuthStore()

const scanning = ref(false)
const scanPulsed = ref(false)
const activeRisk = ref('')
const activePanel = ref('risks')
const allRiskItems = shallowRef([])
const riskItems = ref([])
const auditLogs = ref([])
const riskLoading = ref(false)
const alerts = ref([])
const alertLoading = ref(false)
const showHandled = ref(false)
const logLoading = ref(false)
const riskKeyword = ref('')
const riskMechanism = ref('')
const onlyOverdue = ref(false)
const logKeyword = ref('')
const logActionType = ref('')
const summary = reactive({ total: 0, red: 0, yellow: 0, green: 0, completed: 0, delayed: 0 })

const tweenRed = useTweenNumber(() => summary.red)
const tweenYellow = useTweenNumber(() => summary.yellow)
const tweenGreen = useTweenNumber(() => summary.green)
const tweenTotal = useTweenNumber(() => summary.total)

const timelineRef = ref(null)
let timelineChart = null
let pulseTimer = 0

const riskLabel = (r) => ({ red: '红灯', yellow: '黄灯', green: '绿灯' }[r] || r)
const STATE_LABELS = { completed: '已完成', delayed: '已逾期' }
const stateLabel = (row) => STATE_LABELS[row.status] || riskLabel(row.risk_level)
// 列表先列待处理的行动，已完成的排在最后
const openFirst = (rows) => [...rows.filter((r) => r.status !== 'completed'), ...rows.filter((r) => r.status === 'completed')]

const formatLocalTime = (iso) => {
  if (!iso) return ''
  return iso.replace('T', ' ').slice(0, 19)
}

const riskMechOptions = computed(() => [...new Set(riskItems.value.map((r) => r.mechanism_code).filter(Boolean))].sort())
const displayedRiskItems = computed(() => {
  const kw = riskKeyword.value.trim().toLowerCase()
  return riskItems.value.filter((r) => {
    if (onlyOverdue.value && r.status !== 'delayed') return false
    if (riskMechanism.value && r.mechanism_code !== riskMechanism.value) return false
    if (!kw) return true
    return [r.title, r.conference_title, r.lead_agency, r.mechanism_code]
      .some((v) => v != null && String(v).toLowerCase().includes(kw))
  })
})

const actionTypeOptions = computed(() => [...new Set(auditLogs.value.map((l) => l.action_type))].sort())
const filteredLogs = computed(() => {
  const kw = logKeyword.value.trim().toLowerCase()
  return auditLogs.value.filter((l) => {
    if (logActionType.value && l.action_type !== logActionType.value) return false
    if (!kw) return true
    return [l.actor_username, l.new_value, l.old_value, l.detail, l.action_type, l.entity_type, l.entity_id]
      .some((v) => v != null && String(v).toLowerCase().includes(kw))
  })
})

const exportRiskCsv = () => {
  const headers = ['风险等级', '机制', '所属会议', '落实行动', '牵头机构', '截止日期', '剩余天数', '当前进度(%)']
  const esc = (v) => `"${String(v ?? '').replace(/"/g, '""')}"`
  const rows = displayedRiskItems.value.map((r) => [
    stateLabel(r),
    r.mechanism_code || '',
    r.conference_title || '',
    r.title || '',
    r.lead_agency || '',
    r.due_date || '',
    r.days_remaining,
    r.progress_pct
  ])
  const csv = '\uFEFF' + [headers, ...rows].map((row) => row.map(esc).join(',')).join('\r\n')
  const blob = new Blob([csv], { type: 'text/csv;charset=utf-8;' })
  const url = URL.createObjectURL(blob)
  const a = document.createElement('a')
  a.href = url
  a.download = `多边外交履约风险清单_${new Date().toISOString().slice(0, 10)}.csv`
  a.click()
  URL.revokeObjectURL(url)
  ElMessage.success(`已导出 ${rows.length} 条风险记录`)
}

const renderTimeline = async () => {
  await nextTick()
  const el = timelineRef.value
  if (!el) return
  if (!timelineChart) {
    timelineChart = createChart(el)
    timelineChart.on('click', (params) => {
      const act = params.data?.action
      if (act) router.push({ path: `/trace/${act.conference_id}`, query: { actionId: act.id } })
    })
  }

  const open = allRiskItems.value.filter((a) => a.status !== 'completed' && a.due_date)
  if (!open.length) {
    timelineChart.clear()
    return
  }

  const parseD = (s) => {
    const [y, m, d] = s.split('-').map(Number)
    return new Date(y, m - 1, d).getTime()
  }
  const refItem = open[0]
  const nowMs = parseD(refItem.due_date) - refItem.days_remaining * 86400000
  const mechs = [...new Set(open.map((a) => a.mechanism_code || '其他'))]

  const overduePts = []
  const soonPts = []
  const laterPts = []
  let minT = nowMs
  let maxT = nowMs

  for (const a of open) {
    const t = parseD(a.due_date)
    if (t < minT) minT = t
    if (t > maxT) maxT = t
    const pt = { value: [t, a.mechanism_code || '其他'], action: a }
    if (a.days_remaining < 0) overduePts.push(pt)
    else if (a.days_remaining <= 14 || a.risk_level === 'red') soonPts.push(pt)
    else laterPts.push(pt)
  }

  const padMs = 20 * 86400000
  timelineChart.setOption(
    {
      animationDuration: 420,
      animationEasing: 'cubicOut',
      grid: { left: 62, right: 18, top: 24, bottom: 26 },
      tooltip: {
        trigger: 'item',
        backgroundColor: '#ffffff',
        borderColor: '#0b0b0c',
        borderWidth: 1,
        textStyle: { color: '#0b0b0c', fontSize: 12 },
        formatter: ({ data }) => {
          const a = data?.action
          if (!a) return ''
          const dStr = a.days_remaining < 0 ? `逾期 ${-a.days_remaining} 天` : `剩余 ${a.days_remaining} 天`
          return `<b>${a.title}</b><br/>${a.mechanism_code || ''} · ${a.lead_agency}<br/>截止 ${a.due_date}（${dStr}）· 进度 ${a.progress_pct}%`
        }
      },
      xAxis: {
        type: 'time',
        min: minT - padMs,
        max: maxT + padMs,
        axisLine: { lineStyle: { color: '#e4e4df' } },
        axisTick: { show: false },
        axisLabel: { color: '#6b6b67', fontSize: 11 },
        splitLine: { show: false }
      },
      yAxis: {
        type: 'category',
        data: mechs,
        inverse: true,
        axisLine: { show: false },
        axisTick: { show: false },
        axisLabel: { color: '#0b0b0c', fontSize: 11, fontWeight: 600 },
        splitLine: { lineStyle: { color: '#f0f0ec' } }
      },
      series: [
        { name: '推进中', type: 'scatter', symbolSize: 8, itemStyle: { color: '#4a4a48' }, data: laterPts },
        { name: '临期', type: 'scatter', symbolSize: 10, itemStyle: { color: '#b86b08' }, data: soonPts },
        {
          name: '已逾期',
          type: 'scatter',
          symbolSize: 11,
          itemStyle: { color: '#e63312' },
          data: overduePts,
          markArea: {
            silent: true,
            itemStyle: { color: 'rgba(230, 51, 18, 0.055)' },
            data: overduePts.length ? [[{ xAxis: minT - padMs }, { xAxis: nowMs }]] : []
          },
          markLine: {
            silent: true,
            symbol: 'none',
            label: { show: false },
            data: [
              ...overduePts.map((p) => [
                { coord: p.value, lineStyle: { type: 'solid', color: '#e63312', width: 1.2 } },
                { coord: [nowMs, p.value[1]] }
              ]),
              {
                xAxis: nowMs,
                lineStyle: { type: [4, 3], color: '#0b0b0c', width: 1 },
                label: { show: true, position: 'start', formatter: '今天', color: '#0b0b0c', fontSize: 11 }
              }
            ]
          }
        }
      ]
    },
    true
  )
}

let riskRequest = 0
const loadRisks = async () => {
  const request = ++riskRequest
  riskLoading.value = true
  try {
    const res = await http.get('/audit/risks', { params: activeRisk.value ? { risk_level: activeRisk.value } : {} })
    if (request === riskRequest) {
      Object.assign(summary, res.summary)
      riskItems.value = openFirst(res.items)
      if (!activeRisk.value) {
        allRiskItems.value = res.items
        renderTimeline()
      }
    }
  } catch {
    // 错误提示由 http 拦截器统一处理
  } finally {
    if (request === riskRequest) riskLoading.value = false
  }
}

let logRequest = 0
const loadLogs = async () => {
  const request = ++logRequest
  logLoading.value = true
  try {
    const logs = await http.get('/audit/logs', { params: { limit: 100 } })
    if (request === logRequest) auditLogs.value = logs
  } catch {
    // 错误提示由 http 拦截器统一处理
  } finally {
    if (request === logRequest) logLoading.value = false
  }
}

const openAlerts = computed(() => alerts.value.filter((a) => !a.handled_at))
const displayedAlerts = computed(() => (showHandled.value ? alerts.value : openAlerts.value))
const loadAlerts = async () => {
  alertLoading.value = true
  try {
    alerts.value = await http.get('/audit/alerts')
  } catch {
    // 错误提示由 http 拦截器统一处理
  } finally {
    alertLoading.value = false
  }
}
const handleAlert = async (row) => {
  let note
  try {
    ({ value: note } = await ElMessageBox.prompt(`${row.action_title}（${row.reason}）`, '填写处置意见', {
      confirmButtonText: '确认处置',
      cancelButtonText: '取消',
      inputPlaceholder: '例如：已致函牵头机构，下月提交补充计划',
      inputValidator: (v) => (v || '').trim().length >= 2 || '请填写处置意见'
    }))
  } catch {
    return
  }
  try {
    await http.post(`/audit/alerts/${row.id}/handle`, { note: note.trim() })
    ElMessage.success('预警已处置并记入审计日志')
    await Promise.all([loadAlerts(), loadLogs()])
  } catch {
    // 错误提示由 http 拦截器统一处理
  }
}

const loadAll = async () => {
  await Promise.all([loadRisks(), loadLogs(), loadAlerts()])
}

const filterRisk = (lvl) => {
  activePanel.value = 'risks'
  if (activeRisk.value === lvl) return
  activeRisk.value = lvl
  riskItems.value = []
  loadRisks()
}

const triggerRiskScan = async () => {
  if (!auth.canWrite || scanning.value) return
  scanning.value = true
  try {
    const res = await http.post('/audit/risk-scan')
    ElMessage.success(
      `风险巡检完成：共扫描 ${res.total_scanned} 项，红灯 ${res.red_count}、黄灯 ${res.yellow_count}，新增预警 ${res.new_alerts} 条`
    )
    activeRisk.value = ''
    await loadAll()
    scanPulsed.value = true
    clearTimeout(pulseTimer)
    pulseTimer = setTimeout(() => { scanPulsed.value = false }, 700)
  } catch {
    // 错误提示由 http 拦截器统一处理
  } finally {
    scanning.value = false
  }
}

onMounted(loadAll)
onBeforeUnmount(() => {
  clearTimeout(pulseTimer)
  disposeChart(timelineChart)
  timelineChart = null
})
</script>

<style scoped>
@keyframes riseIn {
  from { opacity: 0; transform: translateY(10px); }
  to { opacity: 1; transform: translateY(0); }
}

@keyframes scanPulse {
  0% { box-shadow: 0 0 0 0 rgba(230, 51, 18, 0.25); }
  100% { box-shadow: 0 0 0 12px rgba(230, 51, 18, 0); }
}

.anim-rise {
  animation: riseIn 320ms var(--ease-out, cubic-bezier(0.16, 1, 0.3, 1)) var(--delay, 0ms) both;
}

.v5-page {
  display: flex;
  flex-direction: column;
  gap: 20px;
  padding: 28px 0 56px;
  color: var(--ink-1, #0b0b0c);
  font-variant-numeric: tabular-nums;
}

.v5-head { display: flex; align-items: flex-end; justify-content: space-between; flex-wrap: wrap; gap: 16px; }
.v5-kicker { margin: 0 0 6px; font-size: 12px; font-weight: 700; letter-spacing: 0.08em; color: var(--ink-3, #6b6b67); }
.v5-head h1 { margin: 0; font-size: 30px; font-weight: 700; letter-spacing: -0.03em; }
.v5-head-actions { display: flex; align-items: center; gap: 10px; }

/* Super-rounded Bento Row */
.bento-risk-row { display: grid; grid-template-columns: minmax(0, 5fr) minmax(0, 7fr); gap: 16px; }
.risk-cards { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 12px; }

.risk-bento {
  border: 1px solid var(--border-hair, #e4e4df);
  border-radius: var(--radius-bento, 26px);
  background: var(--bg-surface, #ffffff);
  box-shadow: var(--shadow-bento);
  padding: 18px 20px;
  text-align: left;
  cursor: pointer;
  display: flex;
  flex-direction: column;
  justify-content: space-between;
  gap: 10px;
  color: var(--ink-1, #0b0b0c);
  transition: transform 180ms var(--ease-out), border-color 180ms ease, background 180ms ease, box-shadow 180ms ease;
}

.risk-bento:hover { transform: translateY(-3px); border-color: var(--border-ink, #0b0b0c); box-shadow: var(--shadow-lift); }
.risk-bento.pulsed { animation: scanPulse 650ms ease-out; }
.risk-bento.selected { background: var(--bg-ink, #0b0b0c); color: #ffffff; border-color: var(--bg-ink, #0b0b0c); }
.risk-bento.is-red.selected { background: var(--accent-vermilion, #e63312); border-color: var(--accent-vermilion, #e63312); }

.rb-label { display: inline-flex; align-items: center; gap: 6px; font-size: 12px; font-weight: 600; }
.risk-bento strong { font-size: 38px; font-weight: 700; line-height: 1; letter-spacing: -0.04em; }
.risk-bento small { font-size: 11.5px; color: var(--ink-3, #6b6b67); }
.risk-bento.selected small { color: rgba(255, 255, 255, 0.78); }

.dot-red, .dot-amber, .dot-ink { width: 7px; height: 7px; border-radius: 50%; display: inline-block; }
.dot-red { background: var(--accent-vermilion, #e63312); }
.dot-amber { background: var(--accent-amber, #b86b08); }
.dot-ink { background: var(--ink-1, #0b0b0c); }
.risk-bento.selected .dot-red, .risk-bento.selected .dot-amber, .risk-bento.selected .dot-ink { background: #ffffff; }

.timeline-bento {
  background: var(--bg-surface, #ffffff);
  border: 1px solid var(--border-hair, #e4e4df);
  border-radius: var(--radius-bento, 26px);
  box-shadow: var(--shadow-bento);
  padding: 20px 24px;
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.tl-head { display: flex; align-items: flex-start; justify-content: space-between; gap: 12px; }
.tl-head h2 { margin: 0; font-size: 15px; font-weight: 700; }
.tl-head p { margin: 3px 0 0; font-size: 12px; color: var(--ink-3, #6b6b67); }
.tl-legend { display: inline-flex; gap: 12px; font-size: 11.5px; color: var(--ink-2, #4a4a48); }
.tl-legend span { display: inline-flex; align-items: center; gap: 5px; }
.timeline-canvas { width: 100%; height: 228px; }

/* Sharp Swiss Dual-Tab Ledger */
.swiss-console {
  background: var(--bg-surface, #ffffff);
  border: 1px solid var(--border-hair, #e4e4df);
  border-top: 1.5px solid var(--border-ink, #0b0b0c);
  border-radius: 0;
}

.console-bar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 12px;
  padding: 12px 18px;
  border-bottom: 1px solid var(--border-hair, #e4e4df);
}

.console-tabs { display: inline-flex; gap: 6px; }
.console-tabs button {
  border: 1px solid var(--border-hair, #e4e4df);
  background: transparent;
  padding: 6px 14px;
  font-size: 13px;
  font-weight: 600;
  color: var(--ink-2, #4a4a48);
  cursor: pointer;
  transition: background 150ms ease, color 150ms ease, border-color 150ms ease;
}
.console-tabs button.active { background: var(--bg-ink, #0b0b0c); border-color: var(--bg-ink, #0b0b0c); color: #ffffff; }

.bar-right { display: flex; align-items: center; flex-wrap: wrap; gap: 10px; font-size: 12.5px; color: var(--ink-3, #6b6b67); }
.w-mech { width: 118px; }
.w-type { width: 146px; }
.w-search { width: 204px; }
.scope-note { font-size: 12px; color: var(--ink-3, #6b6b67); }

.overdue-toggle {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  font-size: 12.5px;
  font-weight: 600;
  color: var(--ink-1);
  cursor: pointer;
  user-select: none;
}

.overdue-toggle input {
  accent-color: var(--accent-vermilion, #e63312);
}

.swiss-table :deep(.el-table__header th) { background: #fafaf8; color: var(--ink-3, #6b6b67); font-size: 12px; }
.swiss-table :deep(.el-table__cell) { padding: 11px 0; }

.risk-tag { display: inline-flex; align-items: center; gap: 6px; font-size: 12px; font-weight: 700; }
.risk-tag i { width: 6px; height: 6px; border-radius: 50%; background: currentColor; }
.risk-tag.red { color: var(--accent-vermilion, #e63312); }
.risk-tag.yellow { color: var(--accent-amber, #b86b08); }
.risk-tag.green { color: var(--ink-2, #4a4a48); }

.cell-stack { display: flex; flex-direction: column; gap: 2px; font-size: 13px; }
.cell-stack span { font-size: 11.5px; color: var(--ink-3, #6b6b67); }
.txt-red { color: var(--accent-vermilion, #e63312) !important; font-weight: 600; }
.txt-amber { color: var(--accent-amber, #b86b08) !important; font-weight: 600; }

.pct-inline { display: flex; align-items: center; gap: 8px; font-size: 12.5px; font-weight: 600; }
.pct-track { flex: 1; height: 3px; background: var(--border-hair, #e4e4df); }
.pct-track i { display: block; height: 100%; background: var(--ink-1, #0b0b0c); transition: width 420ms var(--ease-out); }
.pct-track i.red { background: var(--accent-vermilion, #e63312); }
.pct-track i.yellow { background: var(--accent-amber, #b86b08); }

.dispose-link { color: var(--ink-1, #0b0b0c); font-weight: 600; font-size: 12.5px; text-decoration: none; transition: color 140ms ease; }
.dispose-link:hover { color: var(--accent-vermilion, #e63312); }

.type-box { display: inline-block; padding: 2px 6px; border: 1px solid var(--border-hair, #e4e4df); background: #fafaf8; font-size: 11.5px; font-weight: 600; }
.diff-cell del { color: var(--ink-3, #6b6b67); margin-right: 4px; }
.diff-cell b { color: var(--ink-1, #0b0b0c); }

@media (prefers-reduced-motion: reduce) {
  .anim-rise, .risk-bento.pulsed { animation: none; }
}

@media (max-width: 1080px) {
  .bento-risk-row { grid-template-columns: 1fr; }
}
</style>
