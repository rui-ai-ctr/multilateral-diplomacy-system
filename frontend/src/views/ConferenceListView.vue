<template>
  <div class="diplomacy-page">
    <div class="page-header">
      <div>
        <h2>国际会议与多边机制台账</h2>
        <p class="subtitle">内置 16 场真实多边峰会，支持多维度筛选、Excel 模板下载与批量导入</p>
      </div>
      <div style="display: flex; gap: 10px">
        <el-button @click="downloadTemplate">下载 Excel 导入模板</el-button>
        <el-upload
          v-if="auth.canWrite"
          :show-file-list="false"
          accept=".xlsx"
          :http-request="handleExcelUpload"
        >
          <el-button type="success">Excel 批量导入</el-button>
        </el-upload>
        <el-button v-if="auth.canWrite" type="primary" @click="openCreate">新增国际会议</el-button>
      </div>
    </div>

    <el-card shadow="never" style="margin-bottom: 14px">
      <el-form :inline="true" :model="filters">
        <el-form-item label="多边机制">
          <el-select v-model="filters.mechanism_id" clearable placeholder="全部机制" style="width: 170px">
            <el-option v-for="m in mechanisms" :key="m.id" :label="`${m.code} · ${m.name}`" :value="m.id" />
          </el-select>
        </el-form-item>
        <el-form-item label="年份">
          <el-select v-model="filters.year" clearable placeholder="全部年份" style="width: 120px">
            <el-option v-for="y in [2026, 2025, 2024, 2023, 2022]" :key="y" :label="`${y}年`" :value="y" />
          </el-select>
        </el-form-item>
        <el-form-item label="关键词">
          <el-input v-model="filters.keyword" clearable placeholder="会议名称/城市/主题" style="width: 220px" />
        </el-form-item>
        <el-form-item>
          <el-button type="primary" @click="fetchConferences">查询</el-button>
        </el-form-item>
      </el-form>
    </el-card>

    <el-card shadow="never">
      <el-table :data="conferences" stripe v-loading="loading">
        <el-table-column prop="code" label="会议编号" width="145" />
        <el-table-column label="机制" width="95">
          <template #default="{ row }">
            <el-tag size="small" effect="plain">{{ row.mechanism_code }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="title" label="会议全称" min-width="240" show-overflow-tooltip />
        <el-table-column label="东道国 / 城市" width="150">
          <template #default="{ row }">{{ row.host_country_name }} · {{ row.host_city }}</template>
        </el-table-column>
        <el-table-column prop="year" label="年份" width="80" />
        <el-table-column label="议题/成果/行动" width="135">
          <template #default="{ row }">
            {{ row.agenda_count }} / {{ row.doc_count }} / {{ row.action_count }}
          </template>
        </el-table-column>
        <el-table-column label="平均履约率" width="140">
          <template #default="{ row }">
            <el-progress :percentage="Math.round(row.avg_progress_pct)" :stroke-width="10" />
          </template>
        </el-table-column>
        <el-table-column label="操作" width="170" fixed="right">
          <template #default="{ row }">
            <el-button size="small" type="primary" link @click="$router.push(`/trace/${row.id}`)">
              四级溯源
            </el-button>
            <el-button size="small" type="success" link @click="exportWord(row)">
              导出简报
            </el-button>
          </template>
        </el-table-column>
      </el-table>
    </el-card>

    <el-dialog v-model="dialogVisible" title="新增国际会议" width="560px">
      <el-form :model="form" label-width="96px">
        <el-form-item label="会议编号"><el-input v-model="form.code" placeholder="如 G20-2026-USA" /></el-form-item>
        <el-form-item label="所属机制">
          <el-select v-model="form.mechanism_id" style="width: 100%">
            <el-option v-for="m in mechanisms" :key="m.id" :label="`${m.code} - ${m.name}`" :value="m.id" />
          </el-select>
        </el-form-item>
        <el-form-item label="会议全称"><el-input v-model="form.title" /></el-form-item>
        <el-form-item label="核心主题"><el-input v-model="form.theme" /></el-form-item>
        <el-form-item label="东道国">
          <el-select v-model="form.host_country_id" filterable style="width: 100%">
            <el-option v-for="c in countries" :key="c.id" :label="`${c.name_zh} (${c.iso_code})`" :value="c.id" />
          </el-select>
        </el-form-item>
        <el-form-item label="举办城市"><el-input v-model="form.host_city" /></el-form-item>
        <el-form-item label="起止日期">
          <div style="display: flex; gap: 8px; width: 100%">
            <el-date-picker v-model="form.start_date" type="date" value-format="YYYY-MM-DD" placeholder="开始日期" />
            <el-date-picker v-model="form.end_date" type="date" value-format="YYYY-MM-DD" placeholder="结束日期" />
          </div>
        </el-form-item>
        <el-form-item label="摘要"><el-input v-model="form.summary" type="textarea" rows="3" /></el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="dialogVisible = false">取消</el-button>
        <el-button type="primary" @click="submitCreate">保存</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { onMounted, reactive, ref } from 'vue'
import { ElMessage } from 'element-plus'
import http from '@/api/http'
import { useAuthStore } from '@/stores/auth'

const auth = useAuthStore()
const loading = ref(false)
const conferences = ref([])
const mechanisms = ref([])
const countries = ref([])
const dialogVisible = ref(false)

const filters = reactive({ mechanism_id: null, year: null, keyword: '' })
const form = reactive({
  mechanism_id: 1,
  code: '',
  title: '',
  theme: '',
  host_country_id: 1,
  host_city: '北京',
  start_date: '2026-10-15',
  end_date: '2026-10-16',
  year: 2026,
  status: 'planned',
  level: 'summit',
  summary: ''
})

const fetchConferences = async () => {
  loading.value = true
  try {
    conferences.value = await http.get('/conferences', { params: filters })
  } finally {
    loading.value = false
  }
}

const openCreate = () => {
  dialogVisible.value = true
}

const submitCreate = async () => {
  form.year = Number(String(form.start_date).slice(0, 4)) || 2026
  await http.post('/conferences', form)
  ElMessage.success('会议已创建并记入审计日志')
  dialogVisible.value = false
  fetchConferences()
}

const downloadTemplate = async () => {
  const token = localStorage.getItem('diplomacy_token')
  const resp = await fetch('/api/conferences/import/template', {
    headers: { Authorization: `Bearer ${token}` }
  })
  const blob = await resp.blob()
  const url = URL.createObjectURL(blob)
  const a = document.createElement('a')
  a.href = url
  a.download = 'conference_import_template.xlsx'
  a.click()
  URL.revokeObjectURL(url)
}

const handleExcelUpload = async ({ file }) => {
  const fd = new FormData()
  fd.append('file', file)
  const res = await http.post('/conferences/import/excel', fd)
  ElMessage.success(`批量导入完成：新增 ${res.created} 场，跳过重复 ${res.skipped} 场`)
  fetchConferences()
}

const exportWord = async (row) => {
  const token = localStorage.getItem('diplomacy_token')
  const resp = await fetch(`/api/export/briefing/${row.id}`, {
    headers: { Authorization: `Bearer ${token}` }
  })
  const blob = await resp.blob()
  const url = URL.createObjectURL(blob)
  const a = document.createElement('a')
  a.href = url
  a.download = `外交简报_${row.code}.docx`
  a.click()
  URL.revokeObjectURL(url)
}

onMounted(async () => {
  const [m, c] = await Promise.all([http.get('/conferences/mechanisms'), http.get('/countries')])
  mechanisms.value = m
  countries.value = c
  fetchConferences()
})
</script>
