<template>
  <section class="page" aria-labelledby="activity-title">
    <header class="page-head v5-rise">
      <div>
        <p class="page-kicker">07 / 会议期间与筹备阶段的日程协调</p>
        <h1 id="activity-title">外交活动</h1>
      </div>
      <div class="page-actions">
        <el-button v-if="auth.canWrite" type="primary" icon="Plus" @click="openForm()">安排活动</el-button>
      </div>
    </header>

    <section v-if="upcoming.length" class="next v5-rise" :style="{ '--v5-i': 1 }" aria-label="近期安排">
      <article v-for="(a, i) in upcoming" :key="a.id" class="stat" :class="{ dark: i === 0 }">
        <span>{{ a.start_time }}，{{ daysTo(a) }}</span>
        <h2>{{ a.title }}</h2>
        <p>{{ a.venue }}</p>
        <p>{{ ACTIVITY_STATUS[a.status] }}<template v-if="a.remark">，{{ a.remark }}</template></p>
      </article>
    </section>

    <section class="block v5-rise" :style="{ '--v5-i': 2 }" aria-labelledby="list-title">
      <header>
        <h2 id="list-title">全部活动</h2>
        <p>共 {{ rows.length }} 项。同一会议、同一地点的时间不能重叠，由数据库触发器校验</p>
      </header>
      <div class="filters">
        <el-select v-model="conferenceId" clearable filterable placeholder="全部会议" aria-label="会议" class="wide">
          <el-option v-for="c in conferences" :key="c.id" :label="c.title" :value="c.id" />
        </el-select>
        <el-select v-model="type" clearable placeholder="全部类型" aria-label="活动类型"><el-option v-for="(l, v) in ACTIVITY_TYPES" :key="v" :label="l" :value="v" /></el-select>
        <el-select v-model="status" clearable placeholder="全部状态" aria-label="活动状态"><el-option v-for="(l, v) in ACTIVITY_STATUS" :key="v" :label="l" :value="v" /></el-select>
      </div>
      <el-table v-loading="loading" :data="rows" row-key="id" class="frame" empty-text="没有符合条件的活动">
        <el-table-column label="时间" width="160">
          <template #default="{ row }"><div class="stack"><strong>{{ row.start_time.slice(0, 10) }}</strong><span>{{ range(row) }}</span></div></template>
        </el-table-column>
        <el-table-column label="活动" min-width="250">
          <template #default="{ row }"><div class="stack"><strong>{{ row.title }}</strong><span>{{ ACTIVITY_TYPES[row.activity_type] }}<template v-if="row.remark">，{{ row.remark }}</template></span></div></template>
        </el-table-column>
        <el-table-column label="所属会议" min-width="230">
          <template #default="{ row }"><router-link class="text-link" :to="`/trace/${row.conference_id}`">{{ row.conference_title }}</router-link></template>
        </el-table-column>
        <el-table-column prop="venue" label="地点" min-width="160" />
        <el-table-column label="参与国" min-width="190">
          <template #default="{ row }">
            <span :title="row.countries.map((c) => c.name_zh).join('、')">{{ row.countries.slice(0, 4).map((c) => c.name_zh).join('、') || '未登记' }}<template v-if="row.countries.length > 4"> 等 {{ row.countries.length }} 国</template></span>
          </template>
        </el-table-column>
        <el-table-column label="状态" width="86"><template #default="{ row }"><span class="state" :class="row.status">{{ ACTIVITY_STATUS[row.status] }}</span></template></el-table-column>
        <el-table-column v-if="auth.canWrite" label="操作" width="112" align="right">
          <template #default="{ row }">
            <el-button link size="small" @click="openForm(row)">编辑</el-button>
            <el-button link size="small" @click="remove(row)">删除</el-button>
          </template>
        </el-table-column>
      </el-table>
    </section>

    <el-dialog v-model="visible" :title="editingId ? '编辑活动' : '安排活动'" width="min(620px, calc(100% - 32px))" :close-on-click-modal="false">
      <el-form ref="formRef" :model="form" :rules="rules" label-position="top" class="grid" :disabled="saving">
        <el-form-item label="所属会议" prop="conference_id" class="full">
          <el-select v-model="form.conference_id" filterable placeholder="选择会议" @change="form.country_ids = []">
            <el-option v-for="c in conferences" :key="c.id" :label="c.title" :value="c.id" />
          </el-select>
        </el-form-item>
        <el-form-item label="活动名称" prop="title" class="full"><el-input v-model="form.title" maxlength="200" /></el-form-item>
        <el-form-item label="类型"><el-select v-model="form.activity_type"><el-option v-for="(l, v) in ACTIVITY_TYPES" :key="v" :label="l" :value="v" /></el-select></el-form-item>
        <el-form-item label="状态"><el-select v-model="form.status"><el-option v-for="(l, v) in ACTIVITY_STATUS" :key="v" :label="l" :value="v" /></el-select></el-form-item>
        <el-form-item label="起止时间" prop="period" class="full">
          <el-date-picker v-model="form.period" type="datetimerange" value-format="YYYY-MM-DDTHH:mm:ss" format="YYYY-MM-DD HH:mm" start-placeholder="开始时间" end-placeholder="结束时间" />
        </el-form-item>
        <el-form-item label="地点" prop="venue" class="full"><el-input v-model="form.venue" maxlength="120" /></el-form-item>
        <el-form-item label="参与国（只能从该会议参会国中选择）" class="full">
          <el-select v-model="form.country_ids" multiple filterable :loading="membersLoading" placeholder="选填" no-data-text="请先选择会议">
            <el-option v-for="p in members" :key="p.country_id" :label="p.name_zh" :value="p.country_id" />
          </el-select>
        </el-form-item>
        <el-form-item label="协调事项" class="full"><el-input v-model="form.remark" maxlength="255" placeholder="选填，如同传语种、签证、场地协议" /></el-form-item>
      </el-form>
      <template #footer>
        <el-button :disabled="saving" @click="visible = false">取消</el-button>
        <el-button type="primary" :loading="saving" @click="save">保存</el-button>
      </template>
    </el-dialog>
  </section>
</template>

<script setup>
import { computed, onMounted, reactive, ref, watch } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import http from '@/api/http'
import { useAuthStore } from '@/stores/auth'
import { ACTIVITY_STATUS, ACTIVITY_TYPES } from '@/utils/labels'

const auth = useAuthStore()
const loading = ref(false)
const activities = ref([])
const conferences = ref([])
const conferenceId = ref(null)
const type = ref('')
const status = ref('')

const rows = computed(() => activities.value.filter((a) =>
  (!conferenceId.value || a.conference_id === conferenceId.value) && (!type.value || a.activity_type === type.value) && (!status.value || a.status === status.value)))
const timeOf = (text) => new Date(text.replace(' ', 'T')).getTime()
const upcoming = computed(() => activities.value
  .filter((a) => ['planned', 'confirmed'].includes(a.status) && timeOf(a.start_time) > Date.now())
  .sort((a, b) => a.start_time.localeCompare(b.start_time)).slice(0, 3))
const daysTo = (a) => {
  const days = Math.ceil((timeOf(a.start_time.slice(0, 10) + ' 00:00') - Date.now()) / 86400000)
  return days <= 0 ? '今天' : `${days} 天后`
}
const range = (a) => {
  const sameDay = a.start_time.slice(0, 10) === a.end_time.slice(0, 10)
  return `${a.start_time.slice(11)} 至 ${sameDay ? a.end_time.slice(11) : a.end_time}`
}

const load = async () => {
  loading.value = true
  try {
    activities.value = await http.get('/activities')
  } catch {
    // 错误提示由 http 拦截器统一处理
  } finally {
    loading.value = false
  }
}

// ---------- 新增与编辑 ----------
const visible = ref(false)
const saving = ref(false)
const editingId = ref(null)
const formRef = ref(null)
const members = ref([])
const membersLoading = ref(false)
const blank = () => ({ conference_id: conferenceId.value, title: '', activity_type: 'plenary', status: 'planned', period: null, venue: '', country_ids: [], remark: '' })
const form = reactive(blank())
const need = (message, trigger = 'blur') => [{ required: true, message, trigger }]
const rules = { conference_id: need('请选择会议', 'change'), title: need('请输入活动名称'), period: need('请选择起止时间', 'change'), venue: need('请输入地点') }

watch(() => form.conference_id, async (id) => {
  members.value = []
  if (!id) return
  membersLoading.value = true
  try {
    const trace = await http.get(`/conferences/${id}/trace`)
    if (form.conference_id === id) members.value = trace.participants
  } catch {
    // 错误提示由 http 拦截器统一处理
  } finally {
    membersLoading.value = false
  }
})

const openForm = (row) => {
  editingId.value = row?.id ?? null
  Object.assign(form, blank(), row && {
    conference_id: row.conference_id, title: row.title, activity_type: row.activity_type, status: row.status, venue: row.venue,
    remark: row.remark || '', country_ids: row.countries.map((c) => c.id),
    period: [row.start_time, row.end_time].map((t) => `${t.replace(' ', 'T')}:00`)
  })
  formRef.value?.clearValidate()
  visible.value = true
}

const save = async () => {
  if (!(await formRef.value.validate().catch(() => false))) return
  const { period, ...rest } = form
  const body = { ...rest, start_time: period[0], end_time: period[1], remark: form.remark || null }
  saving.value = true
  try {
    if (editingId.value) await http.put(`/activities/${editingId.value}`, body)
    else await http.post('/activities', body)
    ElMessage.success('活动已保存')
    visible.value = false
    load()
  } catch {
    // 时间冲突等业务提示由 http 拦截器统一处理
  } finally {
    saving.value = false
  }
}

const remove = async (row) => {
  try {
    await ElMessageBox.confirm(`确定删除活动「${row.title}」吗？此操作不可恢复。`, '删除确认', { type: 'warning', confirmButtonText: '确认删除', cancelButtonText: '取消', confirmButtonClass: 'el-button--danger' })
    await http.delete(`/activities/${row.id}`)
    ElMessage.success('活动已删除')
    load()
  } catch {
    // 取消，或由 http 拦截器提示错误
  }
}

onMounted(async () => {
  load()
  try {
    conferences.value = await http.get('/conferences')
  } catch {
    // 错误提示由 http 拦截器统一处理
  }
})
</script>

<style scoped>
.next { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 14px; }
.next h2 { margin: 8px 0 6px; font-size: 18px; line-height: 1.45; }
.next p { color: var(--ink-2); font-size: 13px; }
.next .dark p { color: rgba(255, 255, 255, .76); }
.filters { display: flex; flex-wrap: wrap; gap: 8px; padding-bottom: 14px; }
.filters .el-select { width: 140px; }
.filters .wide { width: 340px; }
.stack { display: grid; }
.stack strong { font-weight: 600; }
.stack span { color: var(--ink-3); font-size: 12px; }
.state { font-size: 13px; font-weight: 600; color: var(--ink-3); }
.state.planned { color: var(--accent-amber); }
.state.confirmed { color: var(--ink-1); }
.state.cancelled { text-decoration: line-through; }
.grid { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); column-gap: 16px; }
.grid .full { grid-column: 1 / -1; }
.grid .el-select, .grid :deep(.el-date-editor) { width: 100%; }
@media (max-width: 850px) {
  .next, .grid { grid-template-columns: minmax(0, 1fr); }
  .filters .el-select, .filters .wide { width: 100%; }
}
</style>
