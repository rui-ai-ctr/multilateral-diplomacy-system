<template>
  <div class="dossier-page">
    <!-- 概要条：选会议、看履约率、导出简报 -->
    <header class="strip v5-rise">
      <div class="pick">
        <label for="trace-conference">当前会议</label>
        <el-select id="trace-conference" v-model="selectedConfId" filterable placeholder="选择国际会议" @change="onSelectConference">
          <el-option v-for="c in confOptions" :key="c.id" :label="`[${c.mechanism_code}] ${c.title}`" :value="c.id" />
        </el-select>
        <p v-if="conf">{{ conf.host_country_name }}，{{ conf.host_city }}<span>{{ conf.start_date }} 至 {{ conf.end_date }}</span></p>
      </div>
      <template v-if="conf">
        <dl class="sums">
          <div v-for="s in sums" :key="s.label"><dt>{{ s.label }}</dt><dd>{{ s.value }}</dd></div>
        </dl>
        <div class="rate">
          <p><b :aria-label="conf.avg_progress_pct">{{ rateText }}</b>%<span>综合履约率</span></p>
          <i class="meter"><i :style="{ width: shownRate + '%' }"></i></i>
        </div>
      </template>
      <div class="acts">
        <el-button class="cta" type="primary" round :disabled="!traceData" :loading="exporting" @click="exportWord">导出外交简报 (.docx)</el-button>
        <el-button v-if="auth.canWrite" round icon="Plus" :disabled="!traceData" @click="openCreate('agenda')">新增议题</el-button>
      </div>
    </header>

    <div class="desk" :aria-busy="loading">
      <section class="sheet" :class="{ busy: loading }" aria-label="四级溯源">
        <template v-if="traceData">
          <!-- 第一级：峰会 -->
          <article :key="conf.id" class="level summit v5-rise" :style="{ '--v5-i': 1 }">
            <span class="no">峰会</span>
            <div>
              <h1>{{ conf.title }}</h1>
              <p v-if="conf.theme" class="theme">{{ conf.theme }}</p>
              <p class="meta"><b>{{ conf.mechanism_code }}</b><span>{{ conf.code }}</span></p>
              <p v-if="traceData.participants.length" class="members">
                <span class="cap">参会国 {{ traceData.participants.length }} 个</span>
                <span v-for="p in traceData.participants" :key="p.country_id" :class="{ host: p.role_type === 'host' }">{{ p.name_zh }}<template v-if="p.role_type === 'host'">（东道国）</template><template v-else-if="p.role_type !== 'member'">（{{ PARTICIPANT_ROLE[p.role_type] }}）</template></span>
                <button v-if="auth.canWrite" type="button" class="add" @click="membersVisible = true">管理参会国</button>
              </p>
            </div>
          </article>

          <div v-if="!traceData.agendas.length" class="blank">
            <p>该会议暂无核心议题，可手动新增，或在公报解析中导入。</p>
            <el-button v-if="auth.canWrite" type="primary" @click="openCreate('agenda')">新增第一个议题</el-button>
          </div>

          <div v-else class="tools v5-rise" :style="{ '--v5-i': 2 }">
            <div class="pills" role="group" aria-label="按履约状态筛选行动" :style="{ '--n': FILTERS.length, '--i': FILTERS.findIndex((f) => f.key === filter) }">
              <button v-for="f in FILTERS" :key="f.key" type="button" :aria-pressed="filter === f.key" @click="setFilter(f.key)">{{ f.label }}<span>{{ counts[f.key] }}</span></button>
            </div>
            <button type="button" class="add" :disabled="!tree.length" @click="toggleAll">{{ allOpen ? '全部收起' : '全部展开' }}</button>
          </div>

          <!-- 第二级：议题。筛选时只留含有匹配行动的分支，编号仍按完整目录 -->
          <div :key="`${conf.id}-${filter}`">
            <p v-if="traceData.agendas.length && !tree.length" class="blank v5-rise">该会议没有{{ FILTERS.find((f) => f.key === filter).label }}的行动。</p>
            <section v-for="({ ag, no: i, papers, hits }, row) in tree" :key="ag.id" class="agenda v5-rise" :style="{ '--v5-i': Math.min(row, 6) + (filter === 'all' ? 3 : 0) }" :aria-labelledby="`agenda-${ag.id}`">
              <header class="level agenda-head">
                <span class="no">{{ i }}</span>
                <div class="split">
                  <h2 :id="`agenda-${ag.id}`">
                    <button type="button" :aria-expanded="isOpen(ag)" :aria-controls="`agenda-body-${ag.id}`" @click="toggleAgenda(ag)">
                      {{ ag.title }}<el-icon><ArrowDown /></el-icon>
                    </button>
                  </h2>
                  <span v-if="auth.canWrite" class="ops">
                    <button type="button" class="add" @click="openCreate('doc', { agenda: ag })">+ 新增成果</button>
                    <button type="button" class="add" @click="openEdit('agenda', ag)">编辑</button>
                    <button type="button" class="add" @click="removeNode('agenda', ag)">删除</button>
                  </span>
                  <p class="meta"><b>核心议题</b><span>{{ ag.domain }}</span><span>{{ ag.code }}</span><span>{{ ag.outcome_docs.length }} 份成果，{{ actionCount(ag) }} 项行动</span><span v-if="filter !== 'all'" class="hits">筛出 {{ hits }} 项</span></p>
                </div>
              </header>

              <div :id="`agenda-body-${ag.id}`" class="fold" :class="{ open: isOpen(ag) }">
                <div class="fold-in">
                  <p v-if="ag.description" class="level"><span></span><span class="prose">{{ ag.description }}</span></p>

                  <!-- 第三级：成果文件 -->
                  <article v-for="{ paper, no: j, actions } in papers" :key="paper.id" class="paper">
                    <header class="level">
                      <span class="no">{{ i }}.{{ j }}</span>
                      <div class="split">
                        <h3>{{ paper.title }}</h3>
                        <span v-if="auth.canWrite" class="ops">
                          <button type="button" class="add" @click="openCreate('action', { doc: paper })">+ 新增行动</button>
                          <button type="button" class="add" @click="openEdit('doc', paper, { agenda: ag })">编辑</button>
                          <button type="button" class="add" @click="removeNode('doc', paper)">删除</button>
                        </span>
                        <p class="meta">
                          <b>成果文件</b><span>{{ DOC_TYPES[paper.doc_type] || paper.doc_type }}</span>
                          <span>{{ BINDING_LEVELS[paper.binding_level] || paper.binding_level }}</span>
                          <span><time :datetime="paper.adopted_date">{{ paper.adopted_date }}</time> 通过</span>
                          <span>{{ paper.doc_no }}</span>
                        </p>
                        <p v-if="paper.initiatives.length" class="concepts">
                          <router-link v-for="n in paper.initiatives" :key="n.id" to="/china" :class="n.relation_type" :title="n.relation_type === 'explicit' ? '文件写入或由中方发起' : '理念契合（课程标注）'">{{ n.name }}</router-link>
                        </p>
                        <p v-if="paper.summary" class="prose">{{ paper.summary }}</p>
                      </div>
                    </header>

                    <!-- 第四级：落实行动 -->
                    <div v-for="{ act, no: k } in actions" :id="`action-${act.id}`" :key="act.id" class="level action"
                      :class="[`risk-${act.risk_level}`, { located: highlightId === act.id }]">
                      <span class="no">{{ i }}.{{ j }}.{{ k }}</span>
                      <div class="action-text">
                        <h4>{{ act.title }}</h4>
                        <p class="meta">
                          <span>{{ act.lead_agency }}</span>
                          <span :class="{ late: act.status === 'delayed' }"><time :datetime="act.due_date">{{ act.due_date }}</time> {{ act.status === 'delayed' ? '已逾期' : '截止' }}</span>
                          <span>{{ act.code }}</span>
                          <template v-if="auth.canWrite">
                            <button type="button" class="add mini" @click="openEdit('action', act, { doc: paper })">编辑</button>
                            <button type="button" class="add mini" @click="removeNode('action', act)">删除</button>
                          </template>
                        </p>
                      </div>
                      <div class="progress">
                        <div class="state">
                          <p class="risk"><i aria-hidden="true"></i>{{ act.status === 'completed' ? '已完成' : riskText(act.risk_level) }}</p>
                          <template v-if="auth.canWrite && act.status !== 'completed'">
                            <button type="button" class="step" :aria-disabled="savingIds.has(act.id)" :aria-label="`${act.title}，进度加 10%`" @click="stepTo(act, act.progress_pct + 10)">+10%</button>
                            <button type="button" class="step" :aria-disabled="savingIds.has(act.id)" :aria-label="`${act.title}，标记办结 100%`" @click="stepTo(act, 100)">标记办结 100%</button>
                          </template>
                        </div>
                        <div class="dial">
                          <el-slider v-model="act.progress_pct" :aria-label="`${act.title}，履约进度`" :disabled="!auth.canWrite || savingIds.has(act.id)"
                            :format-tooltip="(v) => `${v}%`" show-input :show-input-controls="false" size="small" @change="(val) => onProgressChange(act, val)" />
                          <span aria-hidden="true">%</span>
                        </div>
                      </div>
                    </div>
                    <p v-if="!paper.actions.length" class="level none"><span></span><span>该成果暂无落实行动</span></p>
                  </article>
                  <p v-if="!ag.outcome_docs.length" class="level none"><span></span><span>该议题暂无关联成果文件</span></p>
                </div>
              </div>
            </section>
          </div>
        </template>
        <div v-else class="blank">
          <p>{{ loading ? '正在读取会议…' : failed ? '会议数据读取失败。' : '请选择一场国际会议，查看从议题到行动的完整链路。' }}</p>
          <el-button v-if="failed && !loading" @click="start">重新加载</el-button>
        </div>
      </section>

      <!-- 审计时间轴 -->
      <aside class="audit v5-rise" :style="{ '--v5-i': 2 }" aria-labelledby="audit-title">
        <header>
          <h2 id="audit-title">审计时间轴</h2>
          <span v-if="traceData?.audit_timeline.length">最近 {{ traceData.audit_timeline.length }} 条</span>
        </header>
        <TransitionGroup v-if="logs.length" :key="conf.id" ref="auditRef" tag="ol" name="audit-item" aria-live="polite" aria-relevant="additions">
          <li v-for="log in logs" :key="log.id" :class="{ fresh: freshLogIds.has(log.id) }">
            <p class="stamp"><time :datetime="log.created_at">{{ formatTime(log.created_at) }}</time><span>{{ log.actor_username }}</span></p>
            <template v-if="log.change">
              <p class="delta">{{ log.change.from }}<i aria-label="变为">→</i><b>{{ log.change.to }}</b><span v-if="log.change.risk">{{ log.change.risk }}</span></p>
              <p class="what">{{ log.change.title }}</p>
            </template>
            <template v-else>
              <p class="what">{{ log.detail }}</p>
              <p v-if="log.old_value || log.new_value" class="raw"><template v-if="log.old_value">{{ log.old_value }} → </template>{{ log.new_value }}</p>
            </template>
          </li>
        </TransitionGroup>
        <p v-else class="none">{{ auth.canWrite ? '拖动左侧行动的进度滑块，变更记录会立即出现在这里。' : '该会议暂无审计记录。' }}</p>
      </aside>
    </div>

    <!-- 手动维护五要素链条：新增议题 / 成果文件 / 落实行动 -->
    <el-dialog
      v-model="createVisible"
      :title="createTitle"
      width="560px"
      :close-on-click-modal="false"
      @closed="createFormRef?.clearValidate()"
    >
      <el-form ref="createFormRef" :model="createForm" :rules="createRules" label-width="96px">
        <template v-if="createType === 'agenda'">
          <el-form-item label="议题编号" prop="code"><el-input v-model="createForm.code" placeholder="如 AG-01" /></el-form-item>
          <el-form-item label="议题名称" prop="title"><el-input v-model="createForm.title" /></el-form-item>
          <el-form-item label="治理领域" prop="domain">
            <el-select v-model="createForm.domain" placeholder="选择治理领域" style="width: 100%">
              <el-option v-for="d in DOMAINS" :key="d" :label="d" :value="d" />
            </el-select>
          </el-form-item>
          <el-form-item label="优先级">
            <el-radio-group v-model="createForm.priority">
              <el-radio-button value="high">高</el-radio-button>
              <el-radio-button value="medium">中</el-radio-button>
              <el-radio-button value="low">低</el-radio-button>
            </el-radio-group>
          </el-form-item>
          <el-form-item label="议题描述"><el-input v-model="createForm.description" type="textarea" :rows="3" /></el-form-item>
        </template>

        <template v-else-if="createType === 'doc'">
          <el-form-item label="所属议题">
            <el-input :model-value="createContext.agenda ? `${createContext.agenda.code} · ${createContext.agenda.title}` : ''" disabled />
          </el-form-item>
          <el-form-item label="文件编号" prop="doc_no"><el-input v-model="createForm.doc_no" placeholder="如 G20-2026-DECL-01" /></el-form-item>
          <el-form-item label="文件标题" prop="title"><el-input v-model="createForm.title" /></el-form-item>
          <el-form-item label="文件类型">
            <el-select v-model="createForm.doc_type" style="width: 100%">
              <el-option v-for="(label, val) in DOC_TYPES" :key="val" :label="label" :value="val" />
            </el-select>
          </el-form-item>
          <el-form-item label="通过日期" prop="adopted_date">
            <el-date-picker v-model="createForm.adopted_date" type="date" value-format="YYYY-MM-DD" style="width: 100%" />
          </el-form-item>
          <el-form-item label="约束力">
            <el-select v-model="createForm.binding_level" style="width: 100%">
              <el-option v-for="(label, val) in BINDING_LEVELS" :key="val" :label="label" :value="val" />
            </el-select>
          </el-form-item>
          <el-form-item label="中国方案">
            <el-select v-model="createForm.initiative_ids" multiple clearable placeholder="选填：该成果体现的中国理念或倡议" style="width: 100%">
              <el-option v-for="n in initiatives" :key="n.id" :label="n.name" :value="n.id" />
            </el-select>
          </el-form-item>
          <el-form-item label="内容摘要"><el-input v-model="createForm.summary" type="textarea" :rows="3" /></el-form-item>
        </template>

        <template v-else-if="createType === 'action'">
          <el-form-item label="所属成果">
            <el-input :model-value="createContext.doc ? `${createContext.doc.doc_no} · ${createContext.doc.title}` : ''" disabled />
          </el-form-item>
          <el-form-item label="行动编号" prop="code"><el-input v-model="createForm.code" placeholder="如 ACT-01" /></el-form-item>
          <el-form-item label="行动内容" prop="title"><el-input v-model="createForm.title" type="textarea" :rows="2" /></el-form-item>
          <el-form-item label="牵头机构" prop="lead_agency"><el-input v-model="createForm.lead_agency" placeholder="如 外交部国际经济司" /></el-form-item>
          <el-form-item label="截止日期" prop="due_date">
            <el-date-picker v-model="createForm.due_date" type="date" value-format="YYYY-MM-DD" style="width: 100%" />
          </el-form-item>
          <el-form-item :label="editingId ? '当前进度' : '初始进度'">
            <el-slider v-model="createForm.progress_pct" show-input size="small" style="width: 100%" />
          </el-form-item>
        </template>
      </el-form>
      <template #footer>
        <el-button @click="createVisible = false">取消</el-button>
        <el-button type="primary" :loading="creating" @click="submitCreate">保存</el-button>
      </template>
    </el-dialog>

    <!-- 参会国管理 -->
    <el-dialog v-model="membersVisible" title="管理参会国" width="min(640px, calc(100% - 32px))">
      <el-form v-if="traceData" class="member-form" @submit.prevent="addMember">
        <el-select v-model="memberForm.country_id" filterable placeholder="选择国家" aria-label="国家">
          <el-option v-for="c in candidates" :key="c.id" :label="c.name_zh" :value="c.id" />
        </el-select>
        <el-select v-model="memberForm.role_type" aria-label="参会身份">
          <el-option v-for="r in ['member', 'guest', 'observer']" :key="r" :label="PARTICIPANT_ROLE[r]" :value="r" />
        </el-select>
        <el-input v-model="memberForm.delegation_level" placeholder="代表团级别" aria-label="代表团级别" />
        <el-button type="primary" native-type="submit" :disabled="!memberForm.country_id" :loading="memberBusy">加入</el-button>
      </el-form>
      <el-table v-if="traceData" :data="traceData.participants" row-key="country_id" max-height="380" size="small">
        <el-table-column prop="name_zh" label="国家" min-width="120" />
        <el-table-column label="身份" width="100"><template #default="{ row }">{{ PARTICIPANT_ROLE[row.role_type] }}</template></el-table-column>
        <el-table-column prop="delegation_level" label="代表团级别" min-width="150" />
        <el-table-column width="80" align="right">
          <template #default="{ row }"><el-button v-if="row.role_type !== 'host'" link size="small" :disabled="memberBusy" @click="removeMember(row)">移出</el-button></template>
        </el-table-column>
      </el-table>
    </el-dialog>
  </div>
</template>

<script setup>
import { computed, nextTick, onBeforeUnmount, onMounted, reactive, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import http from '@/api/http'
import { useAuthStore } from '@/stores/auth'
import { downloadFile } from '@/utils/download'
import { BINDING_LEVELS, DOC_TYPES, DOMAINS, PARTICIPANT_ROLE } from '@/utils/labels'

const route = useRoute()
const router = useRouter()
const auth = useAuthStore()

const loading = ref(false)
const failed = ref(false)
const exporting = ref(false)
const confOptions = ref([])
const selectedConfId = ref(null)
const traceData = ref(null)
const activeAgendas = ref([])
// 可同时保存多项，各行独立锁定
const savingIds = reactive(new Set())
const highlightId = ref(null)
// 记录每个行动项最近一次成功保存的进度，用于更新失败时回滚
const savedProgress = new Map()
// 最近一次更新后新出现的审计记录，用于时间轴高亮
const freshLogIds = ref(new Set())

// 统一登记定时器，离开页面时清理
const timers = new Set()
const later = (fn, ms) => {
  const id = setTimeout(() => {
    timers.delete(id)
    fn()
  }, ms)
  timers.add(id)
}
onBeforeUnmount(() => {
  timers.forEach(clearTimeout)
  cancelAnimationFrame(tween)
})

const riskText = (lvl) => ({ red: '红灯预警', yellow: '黄灯关注', green: '绿灯正常' }[lvl] || lvl)
const formatTime = (iso) => (iso ? iso.replace('T', ' ').slice(0, 19) : '')

const conf = computed(() => traceData.value?.conference)
const sums = computed(() => [
  { label: '核心议题', value: conf.value.agenda_count },
  { label: '成果文件', value: conf.value.doc_count },
  { label: '落实行动', value: conf.value.action_count }
])

// 综合履约率：保存进度或切换会议后，从当前读数平滑过渡到服务端的新值
const reduced = window.matchMedia('(prefers-reduced-motion: reduce)')
const shownRate = ref(0)
const rateText = computed(() => shownRate.value.toFixed(Number.isInteger(conf.value.avg_progress_pct) ? 0 : 1))
let tween = 0
watch(() => conf.value?.avg_progress_pct, (to) => {
  cancelAnimationFrame(tween)
  if (to === undefined) return
  if (reduced.matches) {
    shownRate.value = to
    return
  }
  const from = shownRate.value
  const begin = performance.now()
  const step = (now) => {
    const t = Math.min(1, Math.max(0, (now - begin) / 380))
    shownRate.value = t === 1 ? to : from + (to - from) * (1 - (1 - t) ** 3)
    if (t < 1) tween = requestAnimationFrame(step)
  }
  tween = requestAnimationFrame(step)
})

// ---------- 筛选与折叠 ----------
const FILTERS = [
  { key: 'all', label: '全部', match: () => true },
  { key: 'open', label: '未完成', match: (a) => a.status !== 'completed' },
  { key: 'late', label: '已逾期', match: (a) => a.status === 'delayed' },
  { key: 'done', label: '已办结', match: (a) => a.status === 'completed' }
]
const filter = ref('all')
// 筛选期间刚更新过的行动先留在原位，免得该行在指针下消失；重新筛选后归位
const kept = reactive(new Set())
const allActions = computed(() => (traceData.value?.agendas || []).flatMap((ag) => ag.outcome_docs.flatMap((d) => d.actions)))
const counts = computed(() => Object.fromEntries(FILTERS.map((f) => [f.key, allActions.value.filter(f.match).length])))
const tree = computed(() => {
  const all = filter.value === 'all'
  const { match } = FILTERS.find((f) => f.key === filter.value)
  return (traceData.value?.agendas || []).map((ag, i) => {
    const papers = ag.outcome_docs.map((paper, j) => ({
      paper,
      no: j + 1,
      actions: paper.actions.map((act, k) => ({ act, no: k + 1 })).filter(({ act }) => match(act) || kept.has(act.id))
    })).filter((p) => all || p.actions.length)
    return { ag, no: i + 1, papers, hits: papers.reduce((n, p) => n + p.actions.length, 0) }
  }).filter((row) => all || row.hits)
})
const setFilter = (key) => {
  kept.clear()
  filter.value = key
  // 筛选结果直接可见，不必再逐个展开
  if (key !== 'all') activeAgendas.value = [...new Set([...activeAgendas.value, ...tree.value.map((row) => row.ag.id)])]
}
const allOpen = computed(() => tree.value.length > 0 && tree.value.every((row) => isOpen(row.ag)))
const toggleAll = () => {
  const ids = tree.value.map((row) => row.ag.id)
  const rest = activeAgendas.value.filter((id) => !ids.includes(id))
  activeAgendas.value = allOpen.value ? rest : [...rest, ...ids]
}

const isOpen = (ag) => activeAgendas.value.includes(ag.id)
const toggleAgenda = (ag) => {
  activeAgendas.value = isOpen(ag) ? activeAgendas.value.filter((id) => id !== ag.id) : [...activeAgendas.value, ag.id]
}

// 进度变更的审计值形如 "progress=68%, status=delayed, risk=red"，拆成可读的前后对比；拆不出时显示原文
const RISK_NAMES = { red: '红灯', yellow: '黄灯', green: '绿灯' }
const parseState = (text) => {
  const [, progress, risk] = /progress=(\d+%).*risk=(\w+)/.exec(text || '') || []
  return progress && { progress, risk: RISK_NAMES[risk] || risk }
}
const logs = computed(() => {
  if (!traceData.value) return []
  const titles = new Map(traceData.value.agendas.flatMap((ag) => ag.outcome_docs.flatMap((d) => d.actions.map((a) => [a.id, a.title]))))
  return traceData.value.audit_timeline.map((log) => {
    const from = parseState(log.old_value)
    const to = parseState(log.new_value)
    const title = log.entity_type === 'action_item' && titles.get(log.entity_id)
    const change = log.action_type === 'UPDATE_PROGRESS' && from && to && title
      ? { title, from: from.progress, to: to.progress, risk: from.risk === to.risk ? '' : `${from.risk}转${to.risk}` }
      : null
    return { ...log, change }
  })
})

const actionCount = (ag) => ag.outcome_docs.reduce((n, d) => n + d.actions.length, 0)

const auditRef = ref(null)
const markFreshLogs = (before) => {
  const fresh = traceData.value.audit_timeline.map((l) => l.id).filter((id) => !before.has(id))
  if (!fresh.length) return
  freshLogIds.value = new Set(fresh)
  auditRef.value?.$el.scrollTo({ top: 0, behavior: 'smooth' })
  later(() => {
    if (freshLogIds.value.has(fresh[0])) freshLogIds.value = new Set()
  }, 5000)
}

let traceRequest = 0
const loadTrace = async ({ silent = false } = {}) => {
  if (!selectedConfId.value) return
  // 快速切换会议时只采用最后一次请求的结果
  const request = ++traceRequest
  // 保存进度期间若已切到别的会议，按首次加载处理
  const before = silent && traceData.value?.conference?.id === selectedConfId.value ? new Set(traceData.value.audit_timeline.map((l) => l.id)) : null
  if (!silent) loading.value = true
  try {
    const res = await http.get(`/conferences/${selectedConfId.value}/trace`)
    if (request !== traceRequest) return
    traceData.value = res
    failed.value = false
    if (before) markFreshLogs(before)
    if (!before) activeAgendas.value = res.agendas.map((a) => a.id)
    savedProgress.clear()
    res.agendas.forEach((ag) =>
      ag.outcome_docs.forEach((d) => d.actions.forEach((a) => savedProgress.set(a.id, a.progress_pct)))
    )
  } catch {
    if (request === traceRequest && !silent) {
      traceData.value = null
      failed.value = true
    }
  } finally {
    if (request === traceRequest) loading.value = false
  }
}

// 下拉切换会议时同步 URL，由 route watcher 负责加载数据
const onSelectConference = (id) => {
  router.push(`/trace/${id}`)
}

const syncFromRoute = async () => {
  const routeId = Number(route.params.id)
  if (routeId && confOptions.value.some((c) => c.id === routeId)) {
    const loadedId = traceData.value?.conference?.id
    if (routeId !== loadedId) {
      selectedConfId.value = routeId
      await loadTrace()
    } else if (selectedConfId.value !== routeId) {
      selectedConfId.value = routeId
    }
    focusAction()
  } else {
    const fallback = selectedConfId.value || confOptions.value[0]?.id
    if (route.params.id) ElMessage.warning('未找到该会议，已切换到默认会议')
    if (fallback) router.replace(`/trace/${fallback}`)
  }
}

// 从风险中心「去处置」跳转时，定位并高亮指定行动项
const focusAction = async () => {
  const actionId = Number(route.query.actionId)
  if (!actionId || !traceData.value) return
  const ag = traceData.value.agendas.find((a) => a.outcome_docs.some((d) => d.actions.some((x) => x.id === actionId)))
  if (!ag) {
    ElMessage.info('该行动项不在当前会议中')
    return
  }
  // 目标被当前筛选隐藏时，先回到全部
  if (!tree.value.some((row) => row.papers.some((p) => p.actions.some(({ act }) => act.id === actionId)))) setFilter('all')
  if (!activeAgendas.value.includes(ag.id)) activeAgendas.value.push(ag.id)
  await nextTick()
  // 等待折叠面板展开动画完成后再滚动
  later(() => {
    const el = document.getElementById(`action-${actionId}`)
    if (!el) return
    el.scrollIntoView({ behavior: 'smooth', block: 'center' })
    highlightId.value = actionId
    later(() => {
      if (highlightId.value === actionId) highlightId.value = null
    }, 4000)
  }, 350)
}

watch(
  () => [route.params.id, route.query.actionId],
  () => {
    if (route.name === 'Trace' && confOptions.value.length) syncFromRoute()
  }
)

const onProgressChange = async (act, newVal) => {
  const prev = savedProgress.has(act.id) ? savedProgress.get(act.id) : act.progress_pct
  if (newVal === prev) return
  savingIds.add(act.id)
  try {
    const updated = await http.patch(`/actions/${act.id}/progress`, {
      progress_pct: newVal,
      note: '全链路溯源页滑块实时更新'
    })
    savedProgress.set(act.id, updated.progress_pct)
    kept.add(act.id)
    act.status = updated.status
    act.risk_level = updated.risk_level
    ElMessage.success(`已更新 [${act.code}] 进度至 ${updated.progress_pct}%，风险灯：${riskText(updated.risk_level)}`)
    await loadTrace({ silent: true })
  } catch {
    act.progress_pct = prev
    ElMessage.warning(`进度更新失败，已回滚至 ${prev}%`)
  } finally {
    savingIds.delete(act.id)
  }
}

// 快捷步进与滑块走同一条保存路径，失败时同样回滚
const stepTo = (act, target) => {
  if (savingIds.has(act.id)) return
  act.progress_pct = Math.min(100, target)
  onProgressChange(act, act.progress_pct)
}

const exportWord = async () => {
  exporting.value = true
  try {
    const ok = await downloadFile(
      `/api/export/briefing/${selectedConfId.value}`,
      `外交简报_${traceData.value.conference.code}.docx`
    )
    if (ok) ElMessage.success('外交简报已生成并开始下载')
  } finally {
    exporting.value = false
  }
}

// ---------- 新增与编辑议题 / 成果文件 / 行动项 ----------
const PATHS = { agenda: 'agendas', doc: 'docs', action: 'actions' }
const NAMES = { agenda: '议题', doc: '成果文件', action: '落实行动' }
const editingId = ref(null)
const initiatives = ref([])
const createVisible = ref(false)
const createType = ref('agenda')
const createContext = reactive({ agenda: null, doc: null })
const createForm = reactive({})
const createFormRef = ref(null)
const creating = ref(false)

const createTitle = computed(() => `${editingId.value ? '编辑' : '新增'}${NAMES[createType.value]}`)

const required = (message, trigger = 'blur') => [{ required: true, message, trigger }]
const createRules = {
  code: required('请输入编号'),
  title: required('请输入名称/内容'),
  domain: required('请选择治理领域', 'change'),
  doc_no: required('请输入文件编号'),
  adopted_date: required('请选择通过日期', 'change'),
  lead_agency: required('请输入牵头机构'),
  due_date: required('请选择截止日期', 'change')
}

const pad = (n) => String(n).padStart(2, '0')

const openCreate = (type, ctx = {}) => {
  const conf = traceData.value.conference
  editingId.value = null
  createType.value = type
  createContext.agenda = ctx.agenda || null
  createContext.doc = ctx.doc || null
  Object.keys(createForm).forEach((k) => delete createForm[k])
  if (type === 'agenda') {
    Object.assign(createForm, {
      code: `AG-${pad(traceData.value.agendas.length + 1)}`,
      title: '',
      domain: '',
      priority: 'high',
      description: ''
    })
  } else if (type === 'doc') {
    Object.assign(createForm, {
      doc_no: `${conf.code}-DOC-${pad(traceData.value.conference.doc_count + 1)}`,
      title: '',
      doc_type: 'declaration',
      adopted_date: String(conf.end_date || conf.start_date),
      binding_level: 'politically_binding',
      initiative_ids: [],
      summary: ''
    })
  } else {
    const year = Number(String(conf.end_date).slice(0, 4)) || new Date().getFullYear()
    Object.assign(createForm, {
      code: `ACT-${pad(traceData.value.conference.action_count + 1)}`,
      title: '',
      lead_agency: '',
      due_date: `${year + 1}-12-31`,
      progress_pct: 0
    })
  }
  createVisible.value = true
}

// 编辑沿用新增的表单，字段取自当前节点
const FIELDS = {
  agenda: ['code', 'title', 'domain', 'priority', 'description'],
  doc: ['doc_no', 'title', 'doc_type', 'adopted_date', 'binding_level', 'summary'],
  action: ['code', 'title', 'lead_agency', 'target_country_id', 'due_date', 'progress_pct']
}
const openEdit = (type, node, ctx = {}) => {
  editingId.value = node.id
  createType.value = type
  createContext.agenda = ctx.agenda || null
  createContext.doc = ctx.doc || null
  Object.keys(createForm).forEach((k) => delete createForm[k])
  FIELDS[type].forEach((k) => (createForm[k] = node[k]))
  if (type === 'doc') createForm.initiative_ids = node.initiatives.map((n) => n.id)
  createVisible.value = true
}

const CHILDREN = {
  agenda: (n) => (n.outcome_docs.length ? `其下 ${n.outcome_docs.length} 份成果文件及相关行动将一并删除。` : ''),
  doc: (n) => (n.actions.length ? `其下 ${n.actions.length} 项落实行动将一并删除。` : ''),
  action: () => ''
}
const removeNode = async (type, node) => {
  try {
    await ElMessageBox.confirm(`确定删除${NAMES[type]}「${node.title}」吗？${CHILDREN[type](node)}此操作不可恢复。`, '删除确认', {
      type: 'warning', confirmButtonText: '确认删除', cancelButtonText: '取消', confirmButtonClass: 'el-button--danger'
    })
  } catch {
    return
  }
  try {
    await http.delete(`/${PATHS[type]}/${node.id}`)
    ElMessage.success(`${NAMES[type]}已删除`)
    await loadTrace({ silent: true })
  } catch {
    // 错误提示由 http 拦截器统一处理
  }
}

// ---------- 参会国 ----------
const membersVisible = ref(false)
const memberBusy = ref(false)
const countries = ref([])
const memberForm = reactive({ country_id: null, role_type: 'member', delegation_level: '代表团' })
const candidates = computed(() => {
  const joined = new Set((traceData.value?.participants || []).map((p) => p.country_id))
  return countries.value.filter((c) => !joined.has(c.id))
})
const changeMembers = async (request, message) => {
  memberBusy.value = true
  try {
    await request()
    ElMessage.success(message)
    await loadTrace({ silent: true })
  } catch {
    // 错误提示由 http 拦截器统一处理
  } finally {
    memberBusy.value = false
  }
}
const addMember = () => changeMembers(async () => {
  await http.post(`/conferences/${selectedConfId.value}/participants`, { ...memberForm, delegation_level: memberForm.delegation_level.trim() || '代表团' })
  memberForm.country_id = null
}, '已加入参会名单')
const removeMember = (row) => changeMembers(
  () => http.delete(`/conferences/${selectedConfId.value}/participants/${row.country_id}`), `${row.name_zh}已移出参会名单`
)

const submitCreate = async () => {
  const valid = await createFormRef.value?.validate().catch(() => false)
  if (!valid) return
  const conference_id = selectedConfId.value
  creating.value = true
  try {
    if (editingId.value) {
      await http.put(`/${PATHS[createType.value]}/${editingId.value}`, { ...createForm })
      ElMessage.success(`${NAMES[createType.value]}已更新`)
    } else if (createType.value === 'agenda') {
      await http.post('/agendas', { conference_id, ...createForm })
      ElMessage.success(`议题 ${createForm.code} 已新增`)
    } else if (createType.value === 'doc') {
      await http.post('/docs', { agenda_id: createContext.agenda.id, ...createForm })
      ElMessage.success(`成果文件 ${createForm.doc_no} 已新增`)
    } else {
      await http.post('/actions', { outcome_doc_id: createContext.doc.id, ...createForm })
      ElMessage.success(`落实行动 ${createForm.code} 已新增，风险灯已自动评估`)
    }
    createVisible.value = false
    const prevIds = new Set(traceData.value.agendas.map((a) => a.id))
    await loadTrace({ silent: true })
    // 保持已展开状态，并自动展开新建议题
    const newIds = traceData.value.agendas.map((a) => a.id).filter((id) => !prevIds.has(id))
    activeAgendas.value = [...activeAgendas.value, ...newIds]
    setFilter('all')
  } catch {
    // 错误提示由 http 拦截器统一处理
  } finally {
    creating.value = false
  }
}

const start = async () => {
  if (confOptions.value.length) return loadTrace()
  loading.value = true
  try {
    confOptions.value = await http.get('/conferences')
    if (auth.canWrite) {
      Promise.all([http.get('/countries'), http.get('/china/initiatives')])
        .then(([c, n]) => { countries.value = c; initiatives.value = n })
        .catch(() => {})
    }
  } catch {
    // 错误提示由 http 拦截器统一处理
    failed.value = true
    return
  } finally {
    loading.value = false
  }
  await syncFromRoute()
}
onMounted(start)
</script>

<style scoped>
.dossier-page { min-width: 0; font-variant-numeric: tabular-nums; }
h1, h2, h3, h4, p, dl, dd, ol { margin: 0; padding: 0; }
ol { list-style: none; }
button { font: inherit; }

/* ---------- 概要条：超级圆角 ---------- */
.strip {
  display: grid;
  grid-template-columns: minmax(0, 1fr) auto 176px auto;
  align-items: center;
  gap: 24px clamp(28px, 3vw, 52px);
  padding: 26px 32px;
  border: 1px solid var(--border-hair);
  border-radius: 24px;
  background: var(--bg-surface);
  box-shadow: var(--shadow-bento);
}
.pick { min-width: 0; }
.pick label { display: block; color: var(--ink-3); font-size: 12px; }
.pick :deep(.el-select__wrapper) { min-height: 36px; padding: 0; box-shadow: none; font-size: 18px; font-weight: 700; line-height: 1.4; }
.pick :deep(.el-select__wrapper.is-focused) { box-shadow: 0 2px 0 var(--ink-1); }
.pick :deep(.el-select__placeholder) { color: var(--ink-1); }
.pick :deep(.el-select__caret) { color: var(--ink-1); }
.pick p { margin-top: 2px; color: var(--ink-2); font-size: 13px; }
.pick p span { margin-left: 16px; white-space: nowrap; }
.sums { display: flex; gap: 28px; }
.sums dt, .rate span { color: var(--ink-3); font-size: 12px; white-space: nowrap; }
.sums dd { font-size: 26px; font-weight: 700; line-height: 1.3; letter-spacing: -.02em; }
.rate p { display: flex; align-items: baseline; font-size: 20px; font-weight: 700; }
.rate b { font-size: 44px; line-height: 1; letter-spacing: -.05em; }
.rate span { margin-left: auto; font-weight: 400; }
.meter { display: block; height: 6px; margin-top: 10px; border-radius: 6px; background: #ecece7; overflow: hidden; }
.meter i { display: block; height: 100%; border-radius: 6px; background: var(--ink-1); }
.acts { display: grid; gap: 8px; }
.acts .el-button { height: 38px; margin: 0; padding-inline: 20px; font-weight: 600; }

/* ---------- 正文与审计：瑞士锐角 ---------- */
.desk { display: grid; grid-template-columns: minmax(0, 66fr) minmax(0, 34fr); align-items: start; gap: clamp(32px, 3.4vw, 60px); margin-top: 48px; }
.sheet { min-width: 0; border-top: 2px solid var(--border-ink); transition: opacity var(--dur-fast); }
.sheet.busy { opacity: .45; }
/* 四级共用一条编号栏，层级由编号与字号表达，不再逐层缩进套框 */
.level { display: grid; grid-template-columns: 64px minmax(0, 1fr); }
.no { color: var(--ink-3); font-size: 13px; font-weight: 600; }
.meta { display: flex; flex-wrap: wrap; gap: 0 16px; color: var(--ink-3); font-size: 13px; }
.meta b { color: var(--ink-1); font-weight: 600; }
.prose { max-width: 46em; color: var(--ink-2); font-size: 14px; line-height: 1.75; }
.split { display: grid; grid-template-columns: minmax(0, 1fr) auto; gap: 2px 20px; }
.split .meta, .split .prose { grid-column: 1 / -1; }
.add { align-self: start; padding: 4px 0; border: 0; background: none; color: var(--ink-1); font-size: 13px; font-weight: 600; white-space: nowrap; cursor: pointer; text-decoration: underline; text-decoration-color: #b9b9b2; text-underline-offset: 5px; transition: text-decoration-color var(--dur-fast); }
.add:hover { text-decoration-color: var(--accent-vermilion); }
.ops { display: flex; gap: 14px; }
.add.mini { padding: 0; font-size: 12px; font-weight: 400; }
.concepts { grid-column: 1 / -1; display: flex; flex-wrap: wrap; gap: 6px; margin-top: 6px; }
.concepts a { padding: 1px 8px; border: 1px solid var(--border-strong); color: var(--ink-2); font-size: 12px; }
.concepts a.explicit { border-color: var(--accent-vermilion); color: color-mix(in srgb, var(--accent-vermilion) 86%, #000); }
.concepts a:hover { border-color: var(--ink-1); color: var(--ink-1); }
.member-form { display: grid; grid-template-columns: 1.3fr .8fr 1.2fr auto; gap: 8px; margin-bottom: 14px; }

.summit { padding: 20px 0 32px; }
.summit .no { padding-top: 9px; }
.summit h1 { font-size: clamp(24px, 2.3vw, 34px); font-weight: 700; line-height: 1.3; letter-spacing: -.01em; text-wrap: balance; }
.theme { margin-top: 6px; font-size: 16px; color: var(--ink-2); }
.summit .meta { margin-top: 14px; }
.members { display: flex; flex-wrap: wrap; gap: 2px 14px; margin-top: 6px; font-size: 13px; }
.members .cap { color: var(--ink-3); }
.members .add { padding: 0; }
.members .host { font-weight: 700; }

/* 筛选：黑色胶囊滑到选中项 */
.tools { display: flex; align-items: center; justify-content: space-between; gap: 12px 20px; padding-bottom: 20px; }
.tools .add { align-self: center; }
.tools .add:disabled { color: var(--ink-3); text-decoration: none; }
.pills { position: relative; display: grid; grid-template-columns: repeat(var(--n), 1fr); padding: 3px; border-radius: var(--radius-pill); background: #ecece7; }
.pills::before { content: ''; position: absolute; inset: 3px auto 3px 3px; width: calc((100% - 6px) / var(--n)); border-radius: var(--radius-pill); background: var(--bg-ink); transform: translateX(calc(var(--i) * 100%)); transition: transform 320ms var(--ease-out); }
.pills button { position: relative; height: 32px; padding: 0 16px; border: 0; border-radius: var(--radius-pill); background: none; color: var(--ink-2); font-size: 13px; font-weight: 600; white-space: nowrap; cursor: pointer; transition: color var(--dur-fast); }
.pills button:hover { color: var(--ink-1); }
.pills [aria-pressed=true], .pills [aria-pressed=true]:hover { color: #fff; }
.pills span { margin-left: 6px; font-weight: 400; }
.hits { color: var(--ink-1); }

.agenda { border-top: 1px solid var(--border-ink); }
.agenda-head { padding: 20px 0 12px; }
.agenda-head .no { padding-top: 1px; color: var(--ink-1); font-size: 20px; font-weight: 700; line-height: 1.45; }
h2 button { display: inline; padding: 0; border: 0; background: none; color: inherit; font-size: 20px; font-weight: 700; line-height: 1.45; text-align: left; cursor: pointer; }
h2 .el-icon { margin-left: 8px; font-size: 14px; transition: transform var(--dur-base) var(--ease-out); }
h2 [aria-expanded=true] .el-icon { transform: rotate(180deg); }
.fold { display: grid; grid-template-rows: 0fr; visibility: hidden; transition: grid-template-rows var(--dur-base) var(--ease-out), visibility var(--dur-base); }
.fold.open { grid-template-rows: 1fr; visibility: visible; }
.fold-in { min-height: 0; overflow: hidden; }
.fold-in > .level:first-child { padding-bottom: 20px; }

.paper { padding-bottom: 12px; border-top: 1px solid var(--border-hair); }
.paper > header { padding: 18px 0 16px; }
.paper .no { line-height: 26px; }
h3 { font-size: 16px; font-weight: 700; line-height: 26px; }
.paper .prose { margin-top: 6px; }

.action { --tone: var(--ink-1); position: relative; grid-template-columns: 64px minmax(0, 1fr) minmax(248px, 280px); align-items: start; padding: 14px 0; border-top: 1px solid var(--border-hair); }
.action::after { content: ''; position: absolute; inset: -1px auto 0 0; width: 3px; background: var(--accent-vermilion); transform: scaleY(0); transition: transform var(--dur-base) var(--ease-out); }
.risk-red { --tone: var(--accent-vermilion); }
.risk-yellow { --tone: var(--accent-amber); }
.action .no { line-height: 23px; }
h4 { font-size: 15px; font-weight: 600; line-height: 1.55; text-wrap: pretty; }
.action-text { padding-right: 28px; }
.action .meta { margin-top: 2px; }
.late { color: color-mix(in srgb, var(--accent-vermilion) 86%, #000); font-weight: 600; }
.risk { display: flex; align-items: center; gap: 8px; color: color-mix(in srgb, var(--tone) 86%, #000); font-size: 13px; font-weight: 600; line-height: 23px; }
.risk i { width: 8px; height: 8px; background: var(--tone); }
.state { display: flex; align-items: center; gap: 6px; min-height: 24px; }
.state .risk { margin-right: auto; white-space: nowrap; }
.step { height: 24px; padding: 0 7px; border: 1px solid var(--border-strong); border-radius: 0; background: var(--bg-surface); color: var(--ink-1); font-size: 12px; font-weight: 600; white-space: nowrap; cursor: pointer; transition: background var(--dur-fast), color var(--dur-fast), border-color var(--dur-fast), transform var(--dur-fast) var(--ease-out); }
.step:hover:not([aria-disabled=true]) { border-color: var(--bg-ink); background: var(--bg-ink); color: #fff; }
.step:active:not([aria-disabled=true]) { transform: translateY(1px); }
.step[aria-disabled=true] { color: var(--ink-3); }
.dial { display: flex; align-items: center; }
/* 步进与回滚时滑块平滑移动，拖动时仍紧跟指针 */
.dial :deep(.el-slider__runway:not(:has(.dragging)) > .el-slider__bar) { transition: width 320ms var(--ease-out); }
.dial :deep(.el-slider__runway:not(:has(.dragging)) > .el-slider__button-wrapper) { transition: left 320ms var(--ease-out); }
.dial > span { color: var(--ink-3); font-size: 13px; }
.dial :deep(.el-slider) { --el-slider-main-bg-color: var(--tone); --el-slider-runway-bg-color: var(--border-hair); --el-slider-height: 3px; --el-slider-button-size: 14px; --el-slider-button-wrapper-offset: -17px; --el-slider-border-radius: 0; --el-slider-disabled-color: var(--tone); height: 34px; }
.dial :deep(.el-slider__runway.show-input) { margin: 0 14px 0 7px; }
.dial :deep(.el-slider__button) { border: 2px solid #fff; background: var(--tone); box-shadow: 0 0 0 1px var(--tone); }
.dial :deep(.is-disabled .el-slider__button-wrapper) { display: none; }
.dial :deep(.el-slider__input) { width: 46px; }
.dial :deep(.el-input__wrapper) { padding: 0 3px; border-radius: 0; background: none; box-shadow: none; }
.dial :deep(.el-input__wrapper:hover) { box-shadow: 0 1px 0 var(--border-strong); }
.dial :deep(.el-input__wrapper.is-focus) { box-shadow: 0 2px 0 var(--ink-1); }
.dial :deep(.is-disabled .el-input__wrapper) { background: none; box-shadow: none; }
.dial :deep(.el-input__inner) { color: var(--ink-1); font-size: 20px; font-weight: 700; text-align: right; -webkit-text-fill-color: currentColor; }

/* 从风险审计或首页跳转而来时，标出那一项行动 */
.action { transition: background-color 320ms var(--ease-out); }
.action.located { background-color: #fff; animation: v5-flash-vermilion 380ms var(--ease-out) 300ms 2; }
.action.located::after { transform: none; }
.action.located .no { color: var(--accent-vermilion); padding-left: 12px; }

.none { color: var(--ink-3); font-size: 13px; }
.level.none { padding: 14px 0; border-top: 1px solid var(--border-hair); }
.fold-in > .level.none { padding-bottom: 24px; }
.blank { display: grid; justify-items: start; gap: 16px; padding: 40px 0; border-top: 1px solid var(--border-hair); color: var(--ink-2); }
.sheet > .blank:first-child { border-top: 0; }

.audit { position: sticky; top: calc(var(--mast-height) + 24px); display: flex; flex-direction: column; max-height: calc(100dvh - var(--mast-height) - 48px); border-top: 2px solid var(--border-ink); }
.audit header { display: flex; align-items: baseline; justify-content: space-between; padding: 20px 0 14px; border-bottom: 1px solid var(--border-hair); }
.audit h2 { font-size: 20px; font-weight: 700; line-height: 1.45; }
.audit header span { color: var(--ink-3); font-size: 13px; }
.audit > .none { padding: 18px 0; }
.audit ol { overflow-y: auto; }
.audit li { position: relative; padding: 14px 12px 16px 0; border-bottom: 1px solid var(--border-hair); }
.stamp { display: flex; justify-content: space-between; color: var(--ink-3); font-size: 12px; }
.delta { display: flex; align-items: baseline; gap: 8px; margin-top: 4px; font-size: 20px; line-height: 1.4; color: var(--ink-3); }
.delta i { font-size: 14px; font-style: normal; }
.delta b { color: var(--ink-1); }
.delta span { margin-left: auto; color: var(--ink-2); font-size: 13px; }
.what { margin-top: 2px; font-size: 13px; line-height: 1.65; overflow-wrap: anywhere; }
.raw { margin-top: 4px; color: var(--ink-3); font-size: 12px; overflow-wrap: anywhere; }
/* 刚写入的记录：左侧朱红线撑开，条目随之让位 */
.audit li::before { content: ''; position: absolute; inset: 0 auto 0 0; width: 3px; background: var(--accent-vermilion); transform: scaleY(0); transition: transform var(--dur-base) var(--ease-out); }
.audit li { transition: padding var(--dur-base) var(--ease-out), background-color var(--dur-base); }
.audit li.fresh { padding-left: 16px; background-color: #fff; animation: v5-flash-vermilion 380ms var(--ease-out) 2; }
.audit li.fresh::before { transform: none; }
.audit li.audit-item-enter-active, .audit li.audit-item-move { transition: transform 320ms var(--ease-out), opacity 320ms var(--ease-out), padding var(--dur-base) var(--ease-out); }
.audit li.audit-item-enter-from { opacity: 0; transform: translateY(-16px); }
/* 时间轴只取最近 30 条，被挤出的旧记录直接移除 */
.audit li.audit-item-leave-active { display: none; transition: none; }

@media (max-width: 1280px) {
  .strip { grid-template-columns: minmax(0, 1fr) auto auto; }
  .sums { display: none; }
  .rate { width: 168px; }
}
@media (max-width: 1080px) {
  .desk { grid-template-columns: minmax(0, 1fr); margin-top: 36px; }
  .audit { position: static; max-height: 560px; }
}
@media (max-width: 850px) {
  .strip { grid-template-columns: minmax(0, 1fr); gap: 18px; padding: 20px; }
  .rate { width: auto; }
  .acts { grid-auto-flow: column; justify-content: start; }
  .level { grid-template-columns: 48px minmax(0, 1fr); }
  .action { grid-template-columns: 48px minmax(0, 1fr); }
  .action-text { padding: 0; }
  .progress { grid-column: 2; margin-top: 6px; }
  .step { height: 32px; padding: 0 10px; }
}
@media (max-width: 480px) {
  .acts { grid-auto-flow: row; justify-content: stretch; }
  .split { grid-template-columns: minmax(0, 1fr); }
  .split .add { grid-row: 4; justify-self: start; }
  .tools { flex-direction: column; align-items: stretch; }
  .tools .add { align-self: flex-start; }
  .pills button { padding: 0 4px; }
  .pills span { margin-left: 4px; }
  h2 button { font-size: 18px; }
}
</style>
