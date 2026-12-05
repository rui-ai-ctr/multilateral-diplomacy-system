<template>
  <div class="diplomacy-page">
    <div class="page-header">
      <div>
        <h2>四级树状全链路溯源与履约追踪</h2>
        <p class="subtitle">国际会议 → 核心议题 → 成果文件 → 落实行动（拖动滑块实时更新进度并自动写入审计时间轴）</p>
      </div>
      <div style="display: flex; gap: 10px; align-items: center">
        <el-select v-model="selectedConfId" filterable style="width: 340px" @change="loadTrace">
          <el-option
            v-for="c in confOptions"
            :key="c.id"
            :label="`[${c.mechanism_code}] ${c.title}`"
            :value="c.id"
          />
        </el-select>
        <el-button type="primary" :disabled="!traceData" @click="exportWord">导出 Word 外交简报</el-button>
      </div>
    </div>

    <el-row :gutter="16" v-loading="loading">
      <el-col :span="16">
        <el-card v-if="traceData" shadow="never" style="margin-bottom: 14px">
          <div class="conf-banner">
            <div>
              <el-tag type="primary" effect="dark">{{ traceData.conference.mechanism_code }}</el-tag>
              <strong style="margin-left: 8px; font-size: 16px">{{ traceData.conference.title }}</strong>
            </div>
            <el-tag type="success">平均履约率 {{ traceData.conference.avg_progress_pct }}%</el-tag>
          </div>
          <p class="conf-meta">
            东道国：{{ traceData.conference.host_country_name }} · {{ traceData.conference.host_city }} ｜
            时间：{{ traceData.conference.start_date }} ~ {{ traceData.conference.end_date }} ｜
            主题：{{ traceData.conference.theme }}
          </p>
          <div class="participants-bar">
            <span style="color: #64748b; font-size: 12px; margin-right: 6px">主要参会国：</span>
            <el-tag
              v-for="p in traceData.participants"
              :key="p.country_id"
              size="small"
              :type="p.role_type === 'host' ? 'warning' : 'info'"
              style="margin-right: 6px; margin-bottom: 4px"
            >
              {{ p.name_zh }}({{ p.role_type === 'host' ? '东道国' : p.role_type }})
            </el-tag>
          </div>
        </el-card>

        <div v-if="traceData" class="tree-wrapper">
          <el-collapse v-model="activeAgendas">
            <el-collapse-item v-for="ag in traceData.agendas" :key="ag.id" :name="ag.id">
              <template #title>
                <div class="agenda-title">
                  <el-tag size="small" type="primary">议题 {{ ag.code }}</el-tag>
                  <el-tag size="small" effect="plain">{{ ag.domain }}</el-tag>
                  <strong>{{ ag.title }}</strong>
                </div>
              </template>
              <p class="agenda-desc">{{ ag.description }}</p>

              <div v-for="doc in ag.outcome_docs" :key="doc.id" class="doc-card">
                <div class="doc-header">
                  <div>
                    <el-tag size="small" type="warning">成果文件</el-tag>
                    <strong style="margin-left: 6px">{{ doc.title }}</strong>
                  </div>
                  <span class="doc-meta">{{ doc.doc_no }} ｜ 通过日：{{ doc.adopted_date }}</span>
                </div>
                <p class="doc-summary">{{ doc.summary }}</p>

                <div v-for="act in doc.actions" :key="act.id" class="action-row">
                  <div class="action-top">
                    <div>
                      <span class="risk-pill" :class="act.risk_level">{{ riskText(act.risk_level) }}</span>
                      <strong>{{ act.title }}</strong>
                    </div>
                    <span class="action-meta">{{ act.lead_agency }} ｜ 截止：{{ act.due_date }}</span>
                  </div>
                  <div class="slider-line">
                    <el-slider
                      v-model="act.progress_pct"
                      :disabled="!auth.canWrite"
                      show-input
                      size="small"
                      @change="(val) => onProgressChange(act, val)"
                    />
                  </div>
                </div>
                <el-empty v-if="!doc.actions.length" description="该成果暂无拆解行动项" :image-size="48" />
              </div>
              <el-empty v-if="!ag.outcome_docs.length" description="该议题暂无关联成果文件" :image-size="48" />
            </el-collapse-item>
          </el-collapse>
        </div>
      </el-col>

      <el-col :span="8">
        <el-card shadow="never">
          <template #header>
            <div style="font-weight: 700; color: #0b2a5b">全链路操作审计时间轴（实时联动）</div>
          </template>
          <el-timeline v-if="traceData && traceData.audit_timeline.length">
            <el-timeline-item
              v-for="log in traceData.audit_timeline"
              :key="log.id"
              :timestamp="formatTime(log.created_at)"
              :type="log.action_type === 'UPDATE_PROGRESS' ? 'primary' : 'success'"
            >
              <div class="log-head">
                <el-tag size="small">{{ log.action_type }}</el-tag>
                <span class="log-actor">操作人：{{ log.actor_username }}</span>
              </div>
              <div class="log-detail">{{ log.detail }}</div>
              <div v-if="log.old_value || log.new_value" class="log-diff">
                <span v-if="log.old_value">{{ log.old_value }} → </span>
                <b>{{ log.new_value }}</b>
              </div>
            </el-timeline-item>
          </el-timeline>
          <el-empty v-else description="拖动左侧行动滑块即可在此实时生成审计日志" :image-size="70" />
        </el-card>
      </el-col>
    </el-row>
  </div>
</template>

<script setup>
import { onMounted, ref } from 'vue'
import { useRoute } from 'vue-router'
import { ElMessage } from 'element-plus'
import http from '@/api/http'
import { useAuthStore } from '@/stores/auth'

const route = useRoute()
const auth = useAuthStore()

const loading = ref(false)
const confOptions = ref([])
const selectedConfId = ref(null)
const traceData = ref(null)
const activeAgendas = ref([])

const riskText = (lvl) => ({ red: '红灯预警', yellow: '黄灯关注', green: '绿灯正常' }[lvl] || lvl)
const formatTime = (iso) => (iso ? iso.replace('T', ' ').slice(0, 19) : '')

const loadTrace = async () => {
  if (!selectedConfId.value) return
  loading.value = true
  try {
    const res = await http.get(`/conferences/${selectedConfId.value}/trace`)
    traceData.value = res
    activeAgendas.value = res.agendas.map((a) => a.id)
  } finally {
    loading.value = false
  }
}

const onProgressChange = async (act, newVal) => {
  const updated = await http.patch(`/actions/${act.id}/progress`, {
    progress_pct: newVal,
    note: '全链路溯源页滑块实时更新'
  })
  act.status = updated.status
  act.risk_level = updated.risk_level
  ElMessage.success(`已更新 [${act.code}] 进度至 ${updated.progress_pct}%，风险灯：${riskText(updated.risk_level)}`)
  await loadTrace()
}

const exportWord = async () => {
  const token = localStorage.getItem('diplomacy_token')
  const resp = await fetch(`/api/export/briefing/${selectedConfId.value}`, {
    headers: { Authorization: `Bearer ${token}` }
  })
  const blob = await resp.blob()
  const url = URL.createObjectURL(blob)
  const a = document.createElement('a')
  a.href = url
  a.download = `外交简报_${traceData.value.conference.code}.docx`
  a.click()
  URL.revokeObjectURL(url)
}

onMounted(async () => {
  confOptions.value = await http.get('/conferences')
  const routeId = Number(route.params.id)
  if (routeId && confOptions.value.some((c) => c.id === routeId)) {
    selectedConfId.value = routeId
  } else if (confOptions.value.length) {
    selectedConfId.value = confOptions.value[0].id
  }
  await loadTrace()
})
</script>

<style scoped>
.conf-banner {
  display: flex;
  justify-content: space-between;
  align-items: center;
}
.conf-meta {
  margin: 8px 0;
  font-size: 13px;
  color: #475569;
}
.agenda-title {
  display: flex;
  align-items: center;
  gap: 8px;
}
.agenda-desc {
  margin: 0 0 10px;
  color: #64748b;
  font-size: 13px;
}
.doc-card {
  background: #f8fafc;
  border: 1px solid #e2e8f0;
  border-radius: 8px;
  padding: 12px 14px;
  margin-bottom: 10px;
}
.doc-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
}
.doc-meta {
  font-size: 12px;
  color: #64748b;
}
.doc-summary {
  margin: 6px 0 10px;
  font-size: 13px;
  color: #334155;
}
.action-row {
  background: #ffffff;
  border: 1px solid #e2e8f0;
  border-radius: 6px;
  padding: 10px 12px;
  margin-top: 8px;
}
.action-top {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 8px;
}
.action-meta {
  font-size: 12px;
  color: #64748b;
  white-space: nowrap;
}
.slider-line {
  margin-top: 6px;
  padding: 0 4px;
}
.risk-pill {
  display: inline-block;
  padding: 2px 7px;
  border-radius: 4px;
  font-size: 11px;
  font-weight: 700;
  margin-right: 6px;
  color: #fff;
}
.risk-pill.red { background: #ef4444; }
.risk-pill.yellow { background: #f59e0b; }
.risk-pill.green { background: #10b981; }
.log-head {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-bottom: 4px;
}
.log-actor { font-size: 12px; color: #64748b; }
.log-detail { font-size: 13px; color: #1e293b; }
.log-diff { font-size: 12px; color: #0284c7; margin-top: 4px; }
</style>
