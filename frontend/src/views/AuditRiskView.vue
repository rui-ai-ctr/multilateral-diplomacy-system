<template>
  <div class="diplomacy-page">
    <div class="page-header">
      <div>
        <h2>红黄绿灯风险中心与全链路审计日志</h2>
        <p class="subtitle">对接 MySQL 8 存储过程 sp_refresh_action_risks 与双触发器审计闭环</p>
      </div>
      <el-button
        v-if="auth.canWrite"
        type="danger"
        :loading="scanning"
        @click="triggerRiskScan"
      >
        一键触发风险巡检（存储过程）
      </el-button>
    </div>

    <el-row :gutter="14" style="margin-bottom: 14px">
      <el-col :span="6">
        <el-card shadow="hover" class="stat-card all" @click="filterRisk('')">
          <div class="stat-title">全部行动项</div>
          <div class="stat-num">{{ summary.total }}</div>
        </el-card>
      </el-col>
      <el-col :span="6">
        <el-card shadow="hover" class="stat-card red" @click="filterRisk('red')">
          <div class="stat-title">🔴 红灯高危 / 逾期</div>
          <div class="stat-num">{{ summary.red }}</div>
        </el-card>
      </el-col>
      <el-col :span="6">
        <el-card shadow="hover" class="stat-card yellow" @click="filterRisk('yellow')">
          <div class="stat-title">🟡 黄灯临期关注</div>
          <div class="stat-num">{{ summary.yellow }}</div>
        </el-card>
      </el-col>
      <el-col :span="6">
        <el-card shadow="hover" class="stat-card green" @click="filterRisk('green')">
          <div class="stat-title">🟢 绿灯正常 / 已完成</div>
          <div class="stat-num">{{ summary.green }}</div>
        </el-card>
      </el-col>
    </el-row>

    <el-card shadow="never" style="margin-bottom: 16px">
      <template #header>
        <div style="display: flex; justify-content: space-between; align-items: center">
          <strong>落实行动风险监控台账（当前筛选：{{ activeRisk || '全部' }}）</strong>
          <el-button size="small" @click="loadAll">刷新数据</el-button>
        </div>
      </template>
      <el-table :data="riskItems" stripe size="small">
        <el-table-column label="风险灯" width="95">
          <template #default="{ row }">
            <el-tag :type="riskTag(row.risk_level)" effect="dark" size="small">
              {{ riskLabel(row.risk_level) }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="mechanism_code" label="机制" width="75" />
        <el-table-column prop="title" label="落实行动内容" min-width="230" show-overflow-tooltip />
        <el-table-column prop="lead_agency" label="牵头机构" width="160" show-overflow-tooltip />
        <el-table-column prop="due_date" label="截止日期" width="105" />
        <el-table-column label="剩余天数" width="90">
          <template #default="{ row }">
            <span :style="{ color: row.days_remaining < 0 ? '#ef4444' : '#334155', fontWeight: 600 }">
              {{ row.days_remaining < 0 ? `逾期${Math.abs(row.days_remaining)}天` : `${row.days_remaining}天` }}
            </span>
          </template>
        </el-table-column>
        <el-table-column label="当前进度" width="130">
          <template #default="{ row }">
            <el-progress :percentage="row.progress_pct" :stroke-width="9" />
          </template>
        </el-table-column>
        <el-table-column label="操作" width="90">
          <template #default="{ row }">
            <el-button size="small" type="primary" link @click="$router.push(`/trace/${row.conference_id}`)">
              去处置
            </el-button>
          </template>
        </el-table-column>
      </el-table>
    </el-card>

    <el-card shadow="never">
      <template #header><strong>系统全链路审计日志（触发器 & 存储过程自动留痕）</strong></template>
      <el-table :data="auditLogs" stripe size="small">
        <el-table-column label="时间" width="165">
          <template #default="{ row }">{{ formatTime(row.created_at) }}</template>
        </el-table-column>
        <el-table-column prop="action_type" label="动作类型" width="145">
          <template #default="{ row }">
            <el-tag size="small" effect="plain">{{ row.action_type }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="actor_username" label="操作人" width="100" />
        <el-table-column prop="new_value" label="关键结果" width="220" show-overflow-tooltip />
        <el-table-column prop="detail" label="审计详情" min-width="280" show-overflow-tooltip />
      </el-table>
    </el-card>
  </div>
</template>

<script setup>
import { onMounted, reactive, ref } from 'vue'
import { ElMessage } from 'element-plus'
import http from '@/api/http'
import { useAuthStore } from '@/stores/auth'

const auth = useAuthStore()
const scanning = ref(false)
const activeRisk = ref('')
const riskItems = ref([])
const auditLogs = ref([])
const summary = reactive({ total: 0, red: 0, yellow: 0, green: 0, completed: 0, delayed: 0 })

const riskTag = (r) => ({ red: 'danger', yellow: 'warning', green: 'success' }[r] || 'info')
const riskLabel = (r) => ({ red: '红灯', yellow: '黄灯', green: '绿灯' }[r] || r)
const formatTime = (iso) => (iso ? iso.replace('T', ' ').slice(0, 19) : '')

const loadRisks = async () => {
  const res = await http.get('/audit/risks', { params: activeRisk.value ? { risk_level: activeRisk.value } : {} })
  Object.assign(summary, res.summary)
  riskItems.value = res.items
}

const loadLogs = async () => {
  auditLogs.value = await http.get('/audit/logs', { params: { limit: 40 } })
}

const loadAll = async () => {
  await Promise.all([loadRisks(), loadLogs()])
}

const filterRisk = (lvl) => {
  activeRisk.value = lvl
  loadRisks()
}

const triggerRiskScan = async () => {
  scanning.value = true
  try {
    const res = await http.post('/audit/risk-scan')
    ElMessage.success(
      `风险巡检完成（${res.engine}）：共扫描 ${res.total_scanned} 项，红灯 ${res.red_count} / 黄灯 ${res.yellow_count} / 绿灯 ${res.green_count}`
    )
    await loadAll()
  } finally {
    scanning.value = false
  }
}

onMounted(loadAll)
</script>

<style scoped>
.stat-card { cursor: pointer; text-align: center; }
.stat-title { font-size: 13px; color: #64748b; }
.stat-num { font-size: 28px; font-weight: 800; margin-top: 6px; }
.stat-card.red .stat-num { color: #ef4444; }
.stat-card.yellow .stat-num { color: #f59e0b; }
.stat-card.green .stat-num { color: #10b981; }
.stat-card.all .stat-num { color: #0b2a5b; }
</style>
