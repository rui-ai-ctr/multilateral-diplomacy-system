<template>
  <section class="v5-page conference-page" aria-labelledby="ledger-title">
    <header class="v5-head anim-rise">
      <div>
        <p class="v5-kicker">02 / 国际会议与多边机制台账</p>
        <h1 id="ledger-title">会议台账</h1>
      </div>
      <div class="v5-head-actions">
        <el-button icon="Download" :loading="templateLoading" @click="downloadTemplate">下载导入模板</el-button>
        <el-upload
          v-if="auth.canWrite"
          :show-file-list="false"
          accept=".xlsx"
          :http-request="handleExcelUpload"
          :disabled="importing"
        >
          <el-button icon="Upload" :loading="importing">Excel 批量导入</el-button>
        </el-upload>
        <el-button v-if="auth.canWrite" type="primary" icon="Plus" @click="openCreate">新建会议</el-button>
      </div>
    </header>

    <!-- Super-rounded Data Summary Bento Strip with Smooth Number Tweening -->
    <section class="bento-strip" aria-label="台账统计摘要">
      <article class="bento-stat bento-dark anim-rise" style="--delay: 40ms">
        <span>当前检索会议</span>
        <strong>{{ tweenTotal }}<em>场</em></strong>
      </article>
      <article class="bento-stat anim-rise" style="--delay: 80ms">
        <span>覆盖多边机制</span>
        <strong>{{ tweenMechs }}<em>个</em></strong>
      </article>
      <article class="bento-stat anim-rise" style="--delay: 120ms">
        <span>产出成果文件</span>
        <strong>{{ tweenDocs }}<em>份</em></strong>
      </article>
      <article class="bento-stat anim-rise" style="--delay: 160ms">
        <span>平均履约进度</span>
        <strong>{{ tweenAvg }}<em>%</em></strong>
      </article>
    </section>

    <!-- Sharp Swiss Filter & Status/Sort Toolbar -->
    <div class="swiss-toolbar anim-rise" style="--delay: 190ms">
      <el-form :model="filters" class="filter-form" @submit.prevent="fetchConferences">
        <el-select v-model="filters.mechanism_id" aria-label="多边机制" clearable placeholder="全部机制" class="w-mech" @change="fetchConferences">
          <el-option v-for="m in mechanisms" :key="m.id" :label="`${m.code} · ${m.name}`" :value="m.id" />
        </el-select>
        <el-select v-model="filters.year" aria-label="会议年份" clearable placeholder="全部年份" class="w-year" @change="fetchConferences">
          <el-option v-for="y in yearOptions" :key="y" :label="`${y} 年`" :value="y" />
        </el-select>
        <el-input
          v-model="filters.keyword"
          aria-label="关键词"
          clearable
          prefix-icon="Search"
          placeholder="搜索会议全称、城市或主题"
          class="w-kw"
          @clear="fetchConferences"
        />
        <el-button native-type="submit">筛选</el-button>
        <el-button text @click="resetFilters">重置</el-button>
      </el-form>

      <div class="toolbar-right">
        <div class="status-pills" role="group" aria-label="状态筛选">
          <button
            v-for="st in statusTabs"
            :key="st.value"
            type="button"
            :class="{ active: statusFilter === st.value }"
            @click="statusFilter = st.value"
          >
            {{ st.label }}
          </button>
        </div>
        <el-select v-model="sortBy" aria-label="排序方式" size="small" class="w-sort">
          <el-option label="按会期最新" value="date_desc" />
          <el-option label="按履约率降序" value="progress_desc" />
          <el-option label="按履约率升序" value="progress_asc" />
          <el-option label="按成果数最多" value="docs_desc" />
        </el-select>
      </div>
    </div>

    <!-- Sharp Swiss High-Density Ledger Table -->
    <div class="swiss-ledger-frame anim-rise" style="--delay: 220ms">
      <el-table :data="displayedConferences" v-loading="loading" row-key="id" class="swiss-table" empty-text="没有符合条件的会议">
        <el-table-column prop="title" label="会议全称" min-width="250" show-overflow-tooltip>
          <template #default="{ row }">
            <div class="title-cell">
              <router-link class="conf-link" :to="`/trace/${row.id}`">{{ row.title }}</router-link>
              <span class="conf-code">{{ row.code }}</span>
            </div>
          </template>
        </el-table-column>
        <el-table-column label="机制" width="88">
          <template #default="{ row }">
            <span class="mech-tag">{{ row.mechanism_code }}</span>
          </template>
        </el-table-column>
        <el-table-column label="东道国 / 城市" width="142" show-overflow-tooltip>
          <template #default="{ row }">
            <span class="host-text">{{ row.host_country_name }} · {{ row.host_city }}</span>
          </template>
        </el-table-column>
        <el-table-column label="会期" width="132">
          <template #default="{ row }">
            <div class="date-cell">
              <span>{{ row.start_date }}</span>
              <span v-if="row.end_date !== row.start_date" class="date-end">至 {{ row.end_date }}</span>
            </div>
          </template>
        </el-table-column>
        <el-table-column label="状态" width="78">
          <template #default="{ row }">
            <span class="status-text" :class="row.status">{{ statusLabels[row.status] || row.status || '—' }}</span>
          </template>
        </el-table-column>
        <el-table-column label="议题 / 成果 / 行动" width="128" align="right">
          <template #default="{ row }">
            <span class="chain-nums">
              <b>{{ row.agenda_count }}</b> / <b>{{ row.doc_count }}</b> / <b>{{ row.action_count }}</b>
            </span>
          </template>
        </el-table-column>
        <el-table-column label="平均履约" width="118">
          <template #default="{ row }">
            <div class="pct-inline">
              <div class="pct-track"><i :style="{ width: `${Math.round(row.avg_progress_pct || 0)}%` }"></i></div>
              <span>{{ Math.round(row.avg_progress_pct || 0) }}%</span>
            </div>
          </template>
        </el-table-column>
        <el-table-column label="操作" :width="opColumnWidth" align="right">
          <template #default="{ row }">
            <div class="row-ops">
              <el-button size="small" link @click="openPreview(row)">速览</el-button>
              <el-button
                size="small"
                link
                :loading="exportingId === row.id"
                :disabled="exportingId !== null && exportingId !== row.id"
                @click="exportWord(row)"
              >
                简报
              </el-button>
              <el-button v-if="auth.canWrite" size="small" link @click="openEdit(row)">编辑</el-button>
              <el-button v-if="auth.isAdmin" size="small" link class="op-danger" @click="handleDelete(row)">删除</el-button>
            </div>
          </template>
        </el-table-column>
      </el-table>
    </div>

    <!-- Quick Preview Drawer -->
    <el-drawer v-model="previewOpen" size="min(460px, 100vw)" append-to-body>
      <template #header="{ titleId }">
        <div class="drawer-head">
          <span class="mech-tag" v-if="previewRow">{{ previewRow.mechanism_code }}</span>
          <h2 :id="titleId" class="drawer-title">{{ previewRow?.title }}</h2>
        </div>
      </template>
      <div v-if="previewRow" class="preview-body">
        <div class="preview-bento">
          <div>
            <span>会议编号</span>
            <strong>{{ previewRow.code }}</strong>
          </div>
          <div>
            <span>综合履约</span>
            <strong>{{ Math.round(previewRow.avg_progress_pct || 0) }}%</strong>
          </div>
        </div>
        <dl class="preview-meta">
          <div><dt>东道国与城市</dt><dd>{{ previewRow.host_country_name }} · {{ previewRow.host_city }}</dd></div>
          <div><dt>举办会期</dt><dd>{{ previewRow.start_date }} 至 {{ previewRow.end_date }}</dd></div>
          <div><dt>当前状态</dt><dd>{{ statusLabels[previewRow.status] || previewRow.status }}</dd></div>
          <div><dt>会议级别</dt><dd>{{ CONFERENCE_LEVEL[previewRow.level] }}</dd></div>
          <div><dt>参会国</dt><dd>{{ previewRow.participant_count }} 个</dd></div>
          <div><dt>业务链路规模</dt><dd>{{ previewRow.agenda_count }} 议题 · {{ previewRow.doc_count }} 成果 · {{ previewRow.action_count }} 行动</dd></div>
          <div v-if="previewRow.theme"><dt>核心主题</dt><dd>{{ previewRow.theme }}</dd></div>
          <div v-if="previewRow.summary"><dt>会议摘要</dt><dd class="summary-text">{{ previewRow.summary }}</dd></div>
        </dl>
        <div class="preview-actions">
          <router-link :to="`/trace/${previewRow.id}`" class="preview-primary" @click="previewOpen = false">
            进入四级全链路溯源 →
          </router-link>
          <el-button :loading="exportingId === previewRow.id" @click="exportWord(previewRow)">导出 Word 简报</el-button>
        </div>
      </div>
    </el-drawer>

    <el-dialog
      v-model="dialogVisible"
      :title="isEdit ? `编辑国际会议 · ${form.code}` : '新建国际会议'"
      width="min(680px, calc(100% - 32px))"
      :close-on-click-modal="false"
      :close-on-press-escape="!submitting"
      :show-close="!submitting"
      @closed="resetForm"
    >
      <el-alert
        v-if="isEdit"
        type="info"
        :closable="false"
        show-icon
        class="edit-notice"
        title="会议编号、所属机制与东道国创建后不可修改，其余信息均可更新。"
      />
      <el-form ref="formRef" :model="form" :rules="formRules" :disabled="submitting" label-position="top" class="dialog-form">
        <el-form-item label="会议编号" prop="code">
          <el-input v-model="form.code" :disabled="isEdit" placeholder="如 G20-2026-USA" />
        </el-form-item>
        <el-form-item label="所属机制" prop="mechanism_id">
          <el-select v-model="form.mechanism_id" :disabled="isEdit" style="width: 100%" placeholder="选择多边机制">
            <el-option v-for="m in mechanisms" :key="m.id" :label="`${m.code} - ${m.name}`" :value="m.id" />
          </el-select>
        </el-form-item>
        <el-form-item label="会议全称" prop="title" class="full-width">
          <el-input v-model="form.title" placeholder="请输入会议官方全称" />
        </el-form-item>
        <el-form-item label="核心主题" class="full-width">
          <el-input v-model="form.theme" placeholder="选填：会议核心议程主题" />
        </el-form-item>
        <el-form-item label="东道国" prop="host_country_id">
          <el-select v-model="form.host_country_id" :disabled="isEdit" filterable style="width: 100%" placeholder="选择东道国">
            <el-option v-for="c in countries" :key="c.id" :label="`${c.name_zh} (${c.iso_code})`" :value="c.id" />
          </el-select>
        </el-form-item>
        <el-form-item label="举办城市" prop="host_city">
          <el-input v-model="form.host_city" placeholder="如 日内瓦 / 约翰内斯堡" />
        </el-form-item>
        <el-form-item label="开始日期" prop="start_date">
          <el-date-picker
            v-model="form.start_date"
            type="date"
            value-format="YYYY-MM-DD"
            placeholder="选择开始日期"
            style="width: 100%"
            @change="formRef?.validateField('end_date').catch(() => {})"
          />
        </el-form-item>
        <el-form-item label="结束日期" prop="end_date">
          <el-date-picker
            v-model="form.end_date"
            type="date"
            value-format="YYYY-MM-DD"
            placeholder="选择结束日期"
            style="width: 100%"
          />
        </el-form-item>
        <el-form-item label="会议级别">
          <el-select v-model="form.level" style="width: 100%">
            <el-option v-for="(label, value) in CONFERENCE_LEVEL" :key="value" :label="label" :value="value" />
          </el-select>
        </el-form-item>
        <el-form-item label="会议状态">
          <el-radio-group v-model="form.status">
            <el-radio-button value="planned">筹备中</el-radio-button>
            <el-radio-button value="ongoing">进行中</el-radio-button>
            <el-radio-button value="concluded">已闭幕</el-radio-button>
          </el-radio-group>
        </el-form-item>
        <el-form-item label="摘要" class="full-width">
          <el-input v-model="form.summary" type="textarea" :rows="3" placeholder="选填：会议背景与成果概要" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button :disabled="submitting" @click="dialogVisible = false">取消</el-button>
        <el-button type="primary" :loading="submitting" @click="submitForm">{{ isEdit ? '保存修改' : '保存' }}</el-button>
      </template>
    </el-dialog>
  </section>
</template>

<script setup>
import { computed, onMounted, reactive, ref, shallowRef } from 'vue'
import { useRoute } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import http from '@/api/http'
import { useAuthStore } from '@/stores/auth'
import { downloadFile } from '@/utils/download'
import { useTweenNumber } from '@/utils/tween'
import { CONFERENCE_LEVEL, CONFERENCE_STATUS } from '@/utils/labels'

const route = useRoute()
const auth = useAuthStore()
const loading = ref(false)
const conferences = ref([])
const mechanisms = ref([])
const countries = ref([])
const dialogVisible = ref(false)
const isEdit = ref(false)
const editingId = ref(null)
const submitting = ref(false)
const formRef = ref(null)
const templateLoading = ref(false)
const importing = ref(false)
const exportingId = ref(null)
const statusFilter = ref('')
const sortBy = ref('date_desc')
const previewOpen = ref(false)
const previewRow = shallowRef(null)

const opColumnWidth = computed(() => (auth.isAdmin ? 224 : auth.canWrite ? 176 : 120))
const statusLabels = CONFERENCE_STATUS
// 年份取自全部会议，不随当前筛选变化
const yearOptions = ref([])
const statusTabs = [
  { value: '', label: '全部' },
  { value: 'planned', label: '筹备中' },
  { value: 'ongoing', label: '进行中' },
  { value: 'concluded', label: '已闭幕' }
]

const displayedConferences = computed(() => {
  const list = statusFilter.value
    ? conferences.value.filter((c) => c.status === statusFilter.value)
    : conferences.value.slice()
  if (sortBy.value === 'progress_desc') return list.sort((a, b) => (b.avg_progress_pct || 0) - (a.avg_progress_pct || 0))
  if (sortBy.value === 'progress_asc') return list.sort((a, b) => (a.avg_progress_pct || 0) - (b.avg_progress_pct || 0))
  if (sortBy.value === 'docs_desc') return list.sort((a, b) => (b.doc_count || 0) - (a.doc_count || 0))
  return list.sort((a, b) => String(b.start_date || '').localeCompare(String(a.start_date || '')))
})

const coveredMechanisms = computed(() => new Set(displayedConferences.value.map((c) => c.mechanism_id)).size)
const totalDocs = computed(() => displayedConferences.value.reduce((s, c) => s + (Number(c.doc_count) || 0), 0))
// 按行动数加权，与概览页口径一致；没有行动的会议不参与平均
const avgFulfillment = computed(() => {
  const rows = displayedConferences.value
  const actions = rows.reduce((n, c) => n + c.action_count, 0)
  return actions ? Math.round(rows.reduce((n, c) => n + c.avg_progress_pct * c.action_count, 0) / actions) : 0
})

const tweenTotal = useTweenNumber(() => displayedConferences.value.length)
const tweenMechs = useTweenNumber(() => coveredMechanisms.value)
const tweenDocs = useTweenNumber(() => totalDocs.value)
const tweenAvg = useTweenNumber(() => avgFulfillment.value)

const filters = reactive({ mechanism_id: null, year: null, keyword: '' })

const defaultForm = () => ({
  mechanism_id: mechanisms.value[0]?.id ?? null,
  code: '',
  title: '',
  theme: '',
  host_country_id: countries.value[0]?.id ?? null,
  host_city: '',
  start_date: '',
  end_date: '',
  status: 'planned',
  level: 'summit',
  summary: ''
})
const form = reactive(defaultForm())

const validateEndDate = (_rule, value, callback) => {
  if (!value) return callback(new Error('请选择结束日期'))
  if (form.start_date && value < form.start_date) return callback(new Error('结束日期不能早于开始日期'))
  callback()
}

const formRules = {
  code: [
    { required: true, message: '请输入会议编号', trigger: 'blur' },
    { min: 2, max: 64, message: '会议编号长度为 2–64 个字符', trigger: 'blur' }
  ],
  mechanism_id: [{ required: true, message: '请选择所属机制', trigger: 'change' }],
  title: [
    { required: true, message: '请输入会议全称', trigger: 'blur' },
    { min: 2, max: 200, message: '会议全称长度为 2–200 个字符', trigger: 'blur' }
  ],
  host_country_id: [{ required: true, message: '请选择东道国', trigger: 'change' }],
  host_city: [{ required: true, message: '请输入举办城市', trigger: 'blur' }],
  start_date: [{ required: true, message: '请选择开始日期', trigger: 'change' }],
  end_date: [{ validator: validateEndDate, trigger: 'change' }]
}

let conferenceRequest = 0
const fetchConferences = async () => {
  const request = ++conferenceRequest
  loading.value = true
  try {
    const rows = await http.get('/conferences', { params: { ...filters } })
    if (request !== conferenceRequest) return
    conferences.value = rows
  } catch {
    // 错误提示由 http 拦截器统一处理
  } finally {
    if (request === conferenceRequest) loading.value = false
  }
}

const resetFilters = () => {
  Object.assign(filters, { mechanism_id: null, year: null, keyword: '' })
  statusFilter.value = ''
  sortBy.value = 'date_desc'
  fetchConferences()
}

const openPreview = (row) => {
  previewRow.value = row
  previewOpen.value = true
}

const openCreate = () => {
  isEdit.value = false
  editingId.value = null
  Object.assign(form, defaultForm())
  dialogVisible.value = true
}

const openEdit = (row) => {
  isEdit.value = true
  editingId.value = row.id
  Object.assign(form, defaultForm(), {
    mechanism_id: row.mechanism_id,
    code: row.code,
    title: row.title,
    theme: row.theme || '',
    host_country_id: row.host_country_id,
    host_city: row.host_city,
    start_date: row.start_date,
    end_date: row.end_date,
    status: row.status,
    level: row.level,
    summary: row.summary || ''
  })
  dialogVisible.value = true
}

const resetForm = () => {
  Object.assign(form, defaultForm())
  formRef.value?.clearValidate()
  isEdit.value = false
  editingId.value = null
}

const submitForm = async () => {
  if (!auth.canWrite || submitting.value) return
  submitting.value = true
  try {
    const valid = await formRef.value?.validate().catch(() => false)
    if (!valid) return
    if (isEdit.value) {
      await http.put(`/conferences/${editingId.value}`, {
        title: form.title.trim(),
        theme: form.theme,
        host_city: form.host_city.trim(),
        start_date: form.start_date,
        end_date: form.end_date,
        level: form.level,
        status: form.status,
        summary: form.summary
      })
      ElMessage.success('会议信息已更新并记入审计日志')
    } else {
      await http.post('/conferences', {
        ...form,
        code: form.code.trim(),
        title: form.title.trim(),
        host_city: form.host_city.trim()
      })
      ElMessage.success('会议已创建并记入审计日志')
    }
    dialogVisible.value = false
    fetchConferences()
  } catch {
    // 错误提示由 http 拦截器统一处理
  } finally {
    submitting.value = false
  }
}

const handleDelete = async (row) => {
  try {
    await ElMessageBox.confirm(
      `确定删除会议「${row.title}」（${row.code}）吗？其下 ${row.agenda_count} 个议题、${row.doc_count} 份成果文件和 ${row.action_count} 个落实行动将一并删除，且不可恢复。`,
      '删除确认',
      { type: 'warning', confirmButtonText: '确认删除', cancelButtonText: '取消', confirmButtonClass: 'el-button--danger' }
    )
  } catch {
    return
  }
  try {
    await http.delete(`/conferences/${row.id}`)
    ElMessage.success(`已删除会议 ${row.code}，操作已写入审计日志`)
    fetchConferences()
  } catch {
    // 错误提示由 http 拦截器统一处理
  }
}

const downloadTemplate = async () => {
  templateLoading.value = true
  try {
    await downloadFile('/api/conferences/import/template', 'conference_import_template.xlsx')
  } finally {
    templateLoading.value = false
  }
}

const handleExcelUpload = async ({ file }) => {
  const fd = new FormData()
  fd.append('file', file)
  importing.value = true
  try {
    const res = await http.post('/conferences/import/excel', fd)
    ElMessage.success(`批量导入完成：新增 ${res.created} 场，跳过重复 ${res.skipped} 场`)
    if (Array.isArray(res.errors) && res.errors.length > 0) {
      const preview = res.errors.slice(0, 3).join('；')
      const suffix = res.errors.length > 3 ? ` 等 ${res.errors.length} 条错误` : ''
      ElMessage.warning(`部分行未导入：${preview}${suffix}`)
    }
    fetchConferences()
  } catch {
    // 错误提示由 http 拦截器统一处理
  } finally {
    importing.value = false
  }
}

const exportWord = async (row) => {
  exportingId.value = row.id
  try {
    const ok = await downloadFile(`/api/export/briefing/${row.id}`, `外交简报_${row.code}.docx`)
    if (ok) ElMessage.success('外交简报已生成并开始下载')
  } finally {
    exportingId.value = null
  }
}

onMounted(async () => {
  if (route.query.mechanism_id) filters.mechanism_id = Number(route.query.mechanism_id) || null
  if (route.query.year) filters.year = Number(route.query.year) || null
  fetchConferences()
  try {
    const [m, c, all] = await Promise.all([http.get('/conferences/mechanisms'), http.get('/countries'), http.get('/analytics/dashboard')])
    mechanisms.value = m
    countries.value = c
    yearOptions.value = all.by_year.map((y) => y.year).sort((a, b) => b - a)
    if (!dialogVisible.value) Object.assign(form, defaultForm())
  } catch {
    // 错误提示由 http 拦截器统一处理
  }
})
</script>

<style scoped>
@keyframes riseIn {
  from { opacity: 0; transform: translateY(10px); }
  to { opacity: 1; transform: translateY(0); }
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

.v5-head {
  display: flex;
  align-items: flex-end;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 16px;
}

.v5-kicker {
  margin: 0 0 6px;
  font-size: 12px;
  font-weight: 700;
  letter-spacing: 0.08em;
  color: var(--ink-3, #6b6b67);
}

.v5-head h1 {
  margin: 0;
  font-size: 30px;
  font-weight: 700;
  letter-spacing: -0.03em;
  line-height: 1.15;
}

.v5-head-actions {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 10px;
}

.v5-head-actions :deep(.el-button + .el-button) {
  margin-left: 0;
}

/* Super-rounded Bento Summary Strip */
.bento-strip {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 14px;
}

.bento-stat {
  background: var(--bg-surface, #ffffff);
  border: 1px solid var(--border-hair, #e4e4df);
  border-radius: var(--radius-bento, 26px);
  padding: 18px 24px;
  box-shadow: var(--shadow-bento);
  display: flex;
  flex-direction: column;
  gap: 8px;
  transition: transform 180ms var(--ease-out), border-color 180ms ease, box-shadow 180ms ease;
}

.bento-stat:hover {
  transform: translateY(-3px);
  border-color: var(--border-ink, #0b0b0c);
  box-shadow: var(--shadow-lift);
}

.bento-stat span { font-size: 12px; color: var(--ink-3, #6b6b67); }
.bento-stat strong { font-size: 36px; font-weight: 700; line-height: 1; letter-spacing: -0.04em; }
.bento-stat em { margin-left: 4px; font-style: normal; font-size: 13px; font-weight: 500; color: var(--ink-3, #6b6b67); }

.bento-dark {
  background: var(--bg-ink, #0b0b0c);
  color: #ffffff;
  border-color: var(--bg-ink, #0b0b0c);
}
.bento-dark span, .bento-dark em { color: rgba(255, 255, 255, 0.65); }

/* Sharp Swiss Toolbar */
.swiss-toolbar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 12px;
  padding: 14px 0;
  border-top: 1.5px solid var(--border-ink, #0b0b0c);
  border-bottom: 1px solid var(--border-hair, #e4e4df);
}

.filter-form,
.toolbar-right {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 8px;
}

.w-mech { width: 162px; }
.w-year { width: 106px; }
.w-kw { width: 214px; }
.w-sort { width: 132px; }

.status-pills {
  display: inline-flex;
  padding: 2px;
  border-radius: 999px;
  background: #eaeae4;
  gap: 2px;
}

.status-pills button {
  border: 0;
  background: transparent;
  padding: 4px 11px;
  border-radius: 999px;
  font-size: 12px;
  font-weight: 600;
  color: var(--ink-2, #4a4a48);
  cursor: pointer;
  transition: background 150ms ease, color 150ms ease;
}

.status-pills button.active {
  background: var(--bg-ink, #0b0b0c);
  color: #ffffff;
}

.swiss-ledger-frame {
  background: var(--bg-surface, #ffffff);
  border: 1px solid var(--border-hair, #e4e4df);
  border-radius: 0;
}

.swiss-table :deep(.el-table__header th) {
  background: #fafaf8;
  color: var(--ink-3, #6b6b67);
  font-size: 12px;
  font-weight: 600;
}

.swiss-table :deep(.el-table__cell) { padding: 12px 0; }
.swiss-table :deep(.el-table__row) { transition: background-color 140ms ease; }

.title-cell { display: flex; flex-direction: column; gap: 2px; }
.conf-link { color: var(--ink-1, #0b0b0c); font-weight: 600; font-size: 14px; text-decoration: none; transition: color 140ms ease; }
.conf-link:hover { color: var(--accent-vermilion, #e63312); text-decoration: underline; text-underline-offset: 3px; }
.conf-code { font-size: 12px; color: var(--ink-3, #6b6b67); }

.mech-tag { display: inline-block; padding: 2px 7px; border: 1px solid var(--border-ink, #0b0b0c); font-size: 11px; font-weight: 700; letter-spacing: 0.04em; }
.host-text { font-size: 13px; color: var(--ink-2, #4a4a48); }
.date-cell { display: flex; flex-direction: column; font-size: 12.5px; color: var(--ink-2, #4a4a48); }
.date-end { font-size: 11.5px; color: var(--ink-3, #6b6b67); }

.status-text { font-size: 12px; font-weight: 600; color: var(--ink-2, #4a4a48); }
.status-text.ongoing { color: var(--accent-vermilion, #e63312); }

.chain-nums { font-size: 12.5px; color: var(--ink-3, #6b6b67); }
.chain-nums b { color: var(--ink-1, #0b0b0c); font-weight: 600; }

.pct-inline { display: flex; align-items: center; gap: 8px; font-size: 12.5px; font-weight: 600; }
.pct-track { flex: 1; height: 3px; background: var(--border-hair, #e4e4df); overflow: hidden; }
.pct-track i { display: block; height: 100%; background: var(--ink-1, #0b0b0c); transition: width 420ms var(--ease-out); }

.row-ops { display: inline-flex; align-items: center; gap: 10px; }
.op-danger { color: var(--accent-vermilion, #e63312) !important; }

/* Quick Preview Drawer */
.drawer-head { display: flex; flex-direction: column; align-items: flex-start; gap: 8px; }
.drawer-title { margin: 0; font-size: 18px; font-weight: 700; line-height: 1.35; color: var(--ink-1, #0b0b0c); }
.preview-body { display: flex; flex-direction: column; gap: 20px; }
.preview-bento {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 12px;
  padding: 16px 20px;
  border-radius: 22px;
  background: var(--bg-ink, #0b0b0c);
  color: #ffffff;
}
.preview-bento span { display: block; font-size: 11px; color: rgba(255, 255, 255, 0.65); }
.preview-bento strong { font-size: 20px; font-weight: 700; }
.preview-meta { margin: 0; display: flex; flex-direction: column; border-top: 1px solid var(--border-hair); }
.preview-meta > div { display: flex; justify-content: space-between; gap: 12px; padding: 12px 0; border-bottom: 1px solid var(--border-hair); font-size: 13px; }
.preview-meta dt { color: var(--ink-3); flex-shrink: 0; }
.preview-meta dd { margin: 0; text-align: right; color: var(--ink-1); font-weight: 500; }
.summary-text { text-align: left !important; line-height: 1.65; color: var(--ink-2) !important; }
.preview-actions { display: flex; flex-direction: column; gap: 10px; }
.preview-primary {
  display: block;
  text-align: center;
  padding: 11px 16px;
  background: var(--bg-ink, #0b0b0c);
  color: #ffffff;
  font-size: 13.5px;
  font-weight: 600;
  text-decoration: none;
  transition: background 150ms ease;
}
.preview-primary:hover { background: var(--accent-vermilion, #e63312); }

.edit-notice { margin-bottom: 16px; }
.dialog-form { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); column-gap: 16px; }
.full-width { grid-column: 1 / -1; }

@media (prefers-reduced-motion: reduce) {
  .anim-rise { animation: none; }
}

@media (max-width: 960px) {
  .bento-strip { grid-template-columns: repeat(2, minmax(0, 1fr)); }
}

@media (max-width: 640px) {
  .bento-strip, .dialog-form { grid-template-columns: 1fr; }
  .w-mech, .w-year, .w-kw, .w-sort { width: 100%; }
}
</style>
