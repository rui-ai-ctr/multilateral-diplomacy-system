<template>
  <div class="diplomacy-page">
    <div class="page-header">
      <div>
        <h2>AI 外交公报智能拆解台</h2>
        <p class="subtitle">粘贴国际会议联合公报/宣言文本 → 自动提取五要素结构化 JSON → 校验预览 → 单事务原子入库</p>
      </div>
      <div style="display: flex; gap: 8px">
        <el-button size="small" @click="loadSample(1)">填入样例1（上合天津峰会）</el-button>
        <el-button size="small" @click="loadSample(2)">填入样例2（金砖数字与气候宣言）</el-button>
      </div>
    </div>

    <el-row :gutter="16">
      <el-col :span="11">
        <el-card shadow="never">
          <template #header><strong>第一步：输入会议公报 / 联合声明原文</strong></template>
          <el-form label-position="top">
            <el-form-item label="目标机制（可选提示，留空由 AI 自动识别）">
              <el-select v-model="mechanismHint" clearable placeholder="自动识别机制" style="width: 100%">
                <el-option v-for="m in ['G20','BRICS','APEC','COP','SCO','UNGA','ASEAN','FOCAC']" :key="m" :label="m" :value="m" />
              </el-select>
            </el-form-item>
            <el-form-item label="公报原文">
              <el-input
                v-model="rawText"
                type="textarea"
                :rows="15"
                placeholder="请粘贴国际会议联合公报、峰会宣言或新闻通稿（至少20字）..."
              />
            </el-form-item>
            <el-button type="primary" size="large" :loading="parsing" style="width: 100%" @click="handleParse">
              智能拆解公报五要素
            </el-button>
          </el-form>
        </el-card>
      </el-col>

      <el-col :span="13">
        <el-card shadow="never">
          <template #header>
            <div style="display: flex; justify-content: space-between; align-items: center">
              <strong>第二步：结构化 JSON 预览与单事务入库</strong>
              <el-tag v-if="engineUsed" type="success" size="small">解析引擎：{{ engineUsed }}</el-tag>
            </div>
          </template>

          <template v-if="parsedResult">
            <el-descriptions :column="2" border size="small" style="margin-bottom: 12px">
              <el-descriptions-item label="识别机制">{{ parsedResult.mechanism_code }}</el-descriptions-item>
              <el-descriptions-item label="会议编号">
                <el-input v-model="parsedResult.code" size="small" />
              </el-descriptions-item>
              <el-descriptions-item label="会议全称" :span="2">{{ parsedResult.title }}</el-descriptions-item>
              <el-descriptions-item label="东道国 / 城市">{{ parsedResult.host_country_iso }} · {{ parsedResult.host_city }}</el-descriptions-item>
              <el-descriptions-item label="起止日期">{{ parsedResult.start_date }} ~ {{ parsedResult.end_date }}</el-descriptions-item>
            </el-descriptions>

            <el-tabs v-model="activeTab">
              <el-tab-pane label="五要素结构卡片" name="visual">
                <div v-for="ag in parsedResult.agendas" :key="ag.code" class="preview-agenda">
                  <div class="preview-ag-title">
                    <el-tag size="small">{{ ag.domain }}</el-tag>
                    <strong>{{ ag.title }}</strong>
                  </div>
                  <div v-for="d in ag.outcome_docs" :key="d.doc_no" class="preview-doc">
                    <div>📄 <b>{{ d.title }}</b> ({{ d.doc_no }})</div>
                    <ul>
                      <li v-for="a in d.actions" :key="a.code">
                        ✅ {{ a.title }} — <i>{{ a.lead_agency }}</i> (截止 {{ a.due_date }})
                      </li>
                    </ul>
                  </div>
                </div>
              </el-tab-pane>
              <el-tab-pane label="原始 JSON Schema" name="json">
                <pre class="json-box">{{ JSON.stringify(parsedResult, null, 2) }}</pre>
              </el-tab-pane>
            </el-tabs>

            <div style="margin-top: 14px; display: flex; justify-content: flex-end; gap: 10px">
              <el-button
                v-if="auth.canWrite"
                type="success"
                size="large"
                :loading="committing"
                @click="handleCommit"
              >
                确认单事务入库（会议+议题+成果+行动）
              </el-button>
              <el-tag v-else type="info">当前为只读角色，无法执行入库</el-tag>
            </div>
          </template>
          <el-empty v-else description="请先在左侧粘贴公报并点击“智能拆解公报五要素”" :image-size="90" />
        </el-card>
      </el-col>
    </el-row>
  </div>
</template>

<script setup>
import { ref } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import http from '@/api/http'
import { useAuthStore } from '@/stores/auth'

const router = useRouter()
const auth = useAuthStore()

const mechanismHint = ref('')
const rawText = ref('')
const parsing = ref(false)
const committing = ref(false)
const engineUsed = ref('')
const parsedResult = ref(null)
const activeTab = ref('visual')

const SAMPLES = {
  1: `2026年上海合作组织数字丝路与绿色能源天津部长级峰会联合公报
2026年6月18日，上海合作组织成员国代表团在天津举行高级别会议，正式通过《天津数字丝路与清洁能源合作宣言》。
各方一致同意深化人工智能安全治理与跨境算力基础设施互联，建立上合数字经济联合评测实验室。
在气候能源领域，成员国承诺加速可再生能源跨境电网联通与低碳氢能标准互认，推动2030年区域绿色转型行动计划落地。`,
  2: `2026年金砖国家全球南方贸易金融与粮食安全巴西利亚峰会声明
2026年8月20日，金砖成员国领导人在巴西利亚发表《巴西利亚本币结算与农业韧性联合公报》。
各方重申扩大本币贸易结算规模与跨境支付体系互联互通，提升多边开发银行对发展中国家的优惠融资支持。
同时，启动大金砖粮食储备与农业抗旱技术共享倡议，保障全球南方国家粮食供应链稳定。`
}

const loadSample = (idx) => {
  rawText.value = SAMPLES[idx]
  mechanismHint.value = ''
}

const handleParse = async () => {
  if (rawText.value.trim().length < 20) {
    ElMessage.warning('请输入至少 20 字的公报文本')
    return
  }
  parsing.value = true
  try {
    const res = await http.post('/ai-parser/parse', {
      raw_text: rawText.value,
      mechanism_code: mechanismHint.value || null
    })
    engineUsed.value = res.engine
    parsedResult.value = res.parsed
    ElMessage.success('公报拆解完成，请核对右侧结构化预览后入库')
  } finally {
    parsing.value = false
  }
}

const handleCommit = async () => {
  committing.value = true
  try {
    const res = await http.post('/ai-parser/commit', parsedResult.value)
    ElMessage.success(
      `单事务入库成功！新增会议 [${res.code}]，含 ${res.agenda_count} 议题、${res.doc_count} 成果、${res.action_count} 行动项`
    )
    router.push(`/trace/${res.conference_id}`)
  } finally {
    committing.value = false
  }
}
</script>

<style scoped>
.preview-agenda {
  background: #f8fafc;
  border: 1px solid #e2e8f0;
  border-radius: 8px;
  padding: 10px 12px;
  margin-bottom: 10px;
}
.preview-ag-title {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-bottom: 6px;
}
.preview-doc {
  font-size: 13px;
  color: #334155;
  padding-left: 8px;
}
.preview-doc ul {
  margin: 6px 0;
  padding-left: 18px;
}
.json-box {
  background: #0f172a;
  color: #7dd3fc;
  padding: 12px;
  border-radius: 8px;
  max-height: 360px;
  overflow: auto;
  font-size: 12px;
}
</style>
