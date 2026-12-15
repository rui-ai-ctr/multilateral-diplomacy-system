<template>
  <section class="v5-page parser-page" aria-labelledby="parser-title">
    <header class="v5-head anim-rise">
      <div>
        <p class="v5-kicker">04 / 外交公报结构化解析</p>
        <h1 id="parser-title">公报解析</h1>
      </div>
      <div class="v5-head-actions">
        <el-dropdown split-button :disabled="busy" @click="loadSample(1)" @command="loadSample">
          填入示例公报
          <template #dropdown>
            <el-dropdown-menu>
              <el-dropdown-item :command="1">上合组织天津峰会</el-dropdown-item>
              <el-dropdown-item :command="2">金砖国家巴西利亚峰会</el-dropdown-item>
              <el-dropdown-item :command="3">G20 气候与主权债务联合声明</el-dropdown-item>
            </el-dropdown-menu>
          </template>
        </el-dropdown>
        <el-button v-if="parsedResult" @click="clearPreview">清空预览</el-button>
      </div>
    </header>

    <!-- Animated 4-Step Workflow Stepper -->
    <ol class="v5-stepper anim-rise" style="--delay: 50ms" aria-label="解析流程进度">
      <li v-for="(step, idx) in workflowSteps" :key="step.id" :class="{ active: currentStep === idx + 1, done: currentStep > idx + 1 }">
        <span class="step-num">0{{ idx + 1 }}</span>
        <span class="step-label">{{ step.label }}</span>
      </li>
    </ol>

    <div class="parser-grid" :class="{ expanded: Boolean(parsedResult) }">
      <!-- Sharp Swiss Editorial Source Input -->
      <section class="swiss-pane source-pane anim-rise" style="--delay: 90ms" aria-labelledby="input-title">
        <div class="pane-head">
          <h2 id="input-title">公报原文</h2>
          <span class="pane-meta">{{ rawText.trim().length }} 字</span>
        </div>

        <el-form label-position="top" class="pane-body" :disabled="busy">
          <div class="hint-row">
            <el-form-item label="机制提示（选填）">
              <el-select v-model="mechanismHint" clearable filterable :loading="mechLoading" placeholder="自动识别机制">
                <el-option v-for="m in mechanisms" :key="m.id" :label="`${m.code} · ${m.name}`" :value="m.code" />
              </el-select>
            </el-form-item>
            <el-form-item label="东道国提示（选填）">
              <el-select v-model="countryHint" clearable filterable :loading="mechLoading" placeholder="自动识别东道国">
                <el-option v-for="c in countries" :key="c.id" :label="`${c.name_zh} (${c.iso_code})`" :value="c.iso_code" />
              </el-select>
            </el-form-item>
          </div>

          <el-form-item label="粘贴联合公报、峰会宣言或新闻通稿（至少 20 字）">
            <el-input
              v-model="rawText"
              type="textarea"
              :rows="parsedResult ? 16 : 12"
              class="source-textarea"
              placeholder="在此粘贴外交公报全文，系统将提取会议元数据、核心议题、成果文件与落实行动。"
            />
          </el-form-item>

          <Transition name="fade-slide">
            <div v-if="parsing" class="parsing-indicator" role="status">
              <span class="pulse-dot"></span>
              <span>正在识别多边机制、议题结构与可量化落实行动…</span>
            </div>
          </Transition>

          <div class="source-foot">
            <span v-if="sourceModified" class="dirty-note">原文已修改，如需按新内容覆盖右侧校对请重新解析。</span>
            <span v-else class="pane-meta">支持 OpenAI 兼容模型与内置外交语义规则双引擎</span>
            <el-button type="primary" :disabled="busy" :loading="parsing" @click="handleParse">
              {{ parsing ? '正在解析公报…' : parsedResult ? '重新解析' : '解析公报' }}
            </el-button>
          </div>
        </el-form>
      </section>

      <!-- Structured Verification Pane with Smooth Slide-In -->
      <Transition name="pane-enter">
        <section v-if="parsedResult" class="swiss-pane output-pane" aria-labelledby="output-title" :aria-busy="busy">
          <div class="pane-head">
            <h2 id="output-title">结构化校对</h2>
            <div class="pane-tabs" role="tablist">
              <button type="button" :class="{ active: activeTab === 'visual' }" @click="activeTab = 'visual'">校对视图</button>
              <button type="button" :class="{ active: activeTab === 'json' }" @click="activeTab = 'json'">JSON 详情</button>
            </div>
          </div>

          <div class="pane-body">
            <!-- Super-rounded Summary Pill Bento -->
            <div class="parse-bento-summary">
              <div>
                <span>提取议题</span>
                <strong>{{ parsedResult.agendas?.length ?? 0 }}</strong>
              </div>
              <div>
                <span>成果文件</span>
                <strong>{{ extractedDocCount }}</strong>
              </div>
              <div>
                <span>落实行动</span>
                <strong>{{ extractedActionCount }}</strong>
              </div>
              <div v-if="engineUsed">
                <span>解析方式</span>
                <strong class="engine-val">{{ engineUsed }}</strong>
              </div>
            </div>

            <template v-if="activeTab === 'visual'">
              <div class="section-block">
                <h3>01 / 会议主信息</h3>
                <el-form label-position="top" size="small" :disabled="busy || !!commitResult" class="hint-row">
                  <el-form-item label="识别机制">
                    <el-select v-model="parsedResult.mechanism_code" filterable>
                      <el-option v-for="m in mechanisms" :key="m.id" :label="`${m.code} · ${m.name}`" :value="m.code" />
                    </el-select>
                  </el-form-item>
                  <el-form-item label="会议编号">
                    <el-input v-model="parsedResult.code" />
                  </el-form-item>
                  <el-form-item label="会议全称" class="full-span">
                    <el-input v-model="parsedResult.title" />
                  </el-form-item>
                  <el-form-item label="东道国">
                    <el-select v-model="parsedResult.host_country_iso" filterable>
                      <el-option v-for="c in countries" :key="c.id" :label="`${c.name_zh} (${c.iso_code})`" :value="c.iso_code" />
                    </el-select>
                  </el-form-item>
                  <el-form-item label="举办城市">
                    <el-input v-model="parsedResult.host_city" />
                  </el-form-item>
                  <el-form-item label="开始日期">
                    <el-date-picker v-model="parsedResult.start_date" type="date" value-format="YYYY-MM-DD" />
                  </el-form-item>
                  <el-form-item label="结束日期">
                    <el-date-picker v-model="parsedResult.end_date" type="date" value-format="YYYY-MM-DD" />
                  </el-form-item>
                </el-form>
              </div>

              <div class="section-block">
                <h3>02 / 议题、成果与可增删修订行动项</h3>
                <p v-if="!parsedResult.agendas?.length" class="pane-meta">本次解析未提取到议题。</p>
                <article
                  v-for="(ag, ai) in parsedResult.agendas"
                  :key="ag.code || ai"
                  class="agenda-block anim-rise"
                  :style="{ '--delay': `${ai * 60}ms` }"
                >
                  <div class="agenda-top">
                    <strong>{{ String(ai + 1).padStart(2, '0') }} · {{ ag.title }}</strong>
                    <span v-if="ag.domain" class="domain-tag">{{ ag.domain }}</span>
                  </div>
                  <p v-if="ag.description" class="agenda-desc">{{ ag.description }}</p>

                  <div v-for="(doc, di) in ag.outcome_docs || []" :key="doc.doc_no || di" class="doc-block">
                    <div class="doc-top">
                      <span>{{ doc.title }} <small>{{ doc.doc_no }}</small></span>
                      <button
                        v-if="!commitResult"
                        type="button"
                        class="mini-add-btn"
                        :disabled="busy"
                        @click="addAction(doc)"
                      >
                        + 添加行动
                      </button>
                    </div>
                    <div v-for="(act, actIdx) in doc.actions || []" :key="act.code || actIdx" class="action-edit-row">
                      <div class="action-title-line">
                        <el-input v-model="act.title" size="small" :disabled="busy || !!commitResult" placeholder="行动标题" />
                        <button
                          v-if="!commitResult"
                          type="button"
                          class="mini-del-btn"
                          title="移除此行动项"
                          :disabled="busy"
                          @click="removeAction(doc, actIdx)"
                        >
                          ×
                        </button>
                      </div>
                      <div class="action-edit-meta">
                        <el-input v-model="act.lead_agency" size="small" :disabled="busy || !!commitResult" placeholder="牵头机构" />
                        <el-date-picker
                          v-model="act.due_date"
                          type="date"
                          size="small"
                          value-format="YYYY-MM-DD"
                          :disabled="busy || !!commitResult"
                        />
                      </div>
                    </div>
                  </div>
                </article>
              </div>
            </template>

            <div v-else class="json-wrap">
              <div class="json-bar">
                <span class="pane-meta">结构化入库载荷预览</span>
                <el-button size="small" @click="copyJson">复制 JSON</el-button>
              </div>
              <pre class="json-box" tabindex="0">{{ liveJson }}</pre>
            </div>

            <div class="commit-bar">
              <div v-if="commitResult" class="commit-done" role="status">
                <span>已成功写入会议 <strong>{{ commitResult.code }}</strong></span>
                <router-link :to="`/trace/${commitResult.conference_id}`" class="go-trace">前往履约溯源 →</router-link>
              </div>
              <el-button
                v-else-if="auth.canWrite"
                type="primary"
                :disabled="busy"
                :loading="committing"
                @click="handleCommit"
              >
                确认入库
              </el-button>
              <span v-else class="pane-meta">当前只读角色仅可预览解析结果。</span>
            </div>
          </div>
        </section>
      </Transition>
    </div>
  </section>
</template>

<script setup>
import { computed, onMounted, ref } from 'vue'
import { ElMessage } from 'element-plus'
import http from '@/api/http'
import { useAuthStore } from '@/stores/auth'

const auth = useAuthStore()

const mechanismHint = ref('')
const countryHint = ref('')
const rawText = ref('')
const lastParsedText = ref('')
const parsing = ref(false)
const committing = ref(false)
const engineUsed = ref('')
const parsedResult = ref(null)
const commitResult = ref(null)
const activeTab = ref('visual')
const mechanisms = ref([])
const countries = ref([])
const mechLoading = ref(false)

const workflowSteps = [
  { id: 1, label: '输入公报原文' },
  { id: 2, label: '语义提取结构' },
  { id: 3, label: '人工校对修订' },
  { id: 4, label: '正式入库溯源' }
]

const currentStep = computed(() => {
  if (commitResult.value) return 4
  if (parsedResult.value) return 3
  if (parsing.value) return 2
  return 1
})

const busy = computed(() => parsing.value || committing.value)
const sourceModified = computed(() => Boolean(parsedResult.value) && rawText.value !== lastParsedText.value)

const extractedDocCount = computed(() =>
  (parsedResult.value?.agendas || []).reduce((s, a) => s + (a.outcome_docs?.length || 0), 0)
)
const extractedActionCount = computed(() =>
  (parsedResult.value?.agendas || []).reduce(
    (s, a) => s + (a.outcome_docs || []).reduce((ds, d) => ds + (d.actions?.length || 0), 0),
    0
  )
)
const liveJson = computed(() => (parsedResult.value ? JSON.stringify(parsedResult.value, null, 2) : ''))

const clearPreview = () => {
  parsedResult.value = null
  engineUsed.value = ''
  commitResult.value = null
  lastParsedText.value = ''
  activeTab.value = 'visual'
}

const addAction = (doc) => {
  if (!Array.isArray(doc.actions)) doc.actions = []
  const idx = doc.actions.length + 1
  const fallbackDue = parsedResult.value?.end_date || '2026-12-31'
  doc.actions.push({
    code: `${doc.doc_no || 'ACT'}-${String(idx).padStart(2, '0')}`,
    title: '新增待落实外交行动项',
    lead_agency: '联合秘书处工作组',
    due_date: fallbackDue,
    progress_pct: 0
  })
}

const removeAction = (doc, idx) => {
  if (!Array.isArray(doc.actions)) return
  doc.actions.splice(idx, 1)
}

const copyJson = async () => {
  try {
    await navigator.clipboard.writeText(liveJson.value)
    ElMessage.success('已复制结构化 JSON')
  } catch {
    ElMessage.warning('当前浏览器不支持自动剪贴板写入')
  }
}

onMounted(async () => {
  mechLoading.value = true
  try {
    const [m, c] = await Promise.all([http.get('/conferences/mechanisms'), http.get('/countries')])
    mechanisms.value = m
    countries.value = c
  } catch {
    // 错误提示由 http 拦截器统一处理
  } finally {
    mechLoading.value = false
  }
})

const SAMPLES = {
  1: `2026年上海合作组织数字丝路与绿色能源天津部长级峰会联合公报
2026年6月18日，上海合作组织成员国代表团在天津举行高级别会议，正式通过《天津数字丝路与清洁能源合作宣言》。
各方一致同意深化人工智能安全治理与跨境算力基础设施互联，建立上合数字经济联合评测实验室。
在气候能源领域，成员国承诺加速可再生能源跨境电网联通与低碳氢能标准互认，推动2030年区域绿色转型行动计划落地。`,
  2: `2026年金砖国家全球南方贸易金融与粮食安全巴西利亚峰会声明
2026年8月20日，金砖成员国领导人在巴西利亚发表《巴西利亚本币结算与农业韧性联合公报》。
各方重申扩大本币贸易结算规模与跨境支付体系互联互通，提升多边开发银行对发展中国家的优惠融资支持。
同时，启动大金砖粮食储备与农业抗旱技术共享倡议，保障全球南方国家粮食供应链稳定。`,
  3: `2026年二十国集团公正能源转型与主权债务重塑联合声明
2026年11月12日，二十国集团成员国财政与环境部长在约翰内斯堡举行联合会议，正式发布《G20 可持续融资与气候韧性行动方案》。
各方承诺在2027年第一季度前完成低收入国家主权债务重组快速审核框架试点，并扩大气候适应专项基金规模。
同时，建立全球关键矿产绿色供应链透明溯源工作组，推动清洁能源技术向发展中经济体开放转让。`
}

const loadSample = (idx) => {
  if (busy.value) return
  rawText.value = SAMPLES[idx]
  mechanismHint.value = ''
  countryHint.value = ''
}

const handleParse = async () => {
  if (busy.value) return
  if (rawText.value.trim().length < 20) {
    ElMessage.warning('请输入至少 20 字的公报文本')
    return
  }
  parsing.value = true
  commitResult.value = null
  try {
    const res = await http.post('/ai-parser/parse', {
      raw_text: rawText.value,
      mechanism_code: mechanismHint.value || null
    })
    engineUsed.value = res.engine
    lastParsedText.value = rawText.value
    parsedResult.value = {
      ...res.parsed,
      host_country_iso: countryHint.value || res.parsed.host_country_iso
    }
    activeTab.value = 'visual'
    ElMessage.success('公报解析完成，可直接在右侧增删修订后入库')
  } catch {
    // 错误提示由 http 拦截器统一处理
  } finally {
    parsing.value = false
  }
}

const validateParsed = () => {
  const p = parsedResult.value
  const missing = [
    [p.code?.trim(), '会议编号'],
    [p.title?.trim(), '会议全称'],
    [p.host_city?.trim(), '举办城市'],
    [p.start_date, '开始日期'],
    [p.end_date, '结束日期']
  ].find(([v]) => !v)
  if (missing) return `请填写${missing[1]}`
  if (p.end_date < p.start_date) return '结束日期不能早于开始日期'
  return ''
}

const handleCommit = async () => {
  if (!auth.canWrite || !parsedResult.value || busy.value || commitResult.value) return
  const err = validateParsed()
  if (err) {
    ElMessage.warning(err)
    return
  }
  const p = parsedResult.value
  const payload = {
    ...p,
    code: p.code.trim(),
    title: p.title.trim(),
    host_city: p.host_city.trim(),
    year: Number(String(p.start_date).slice(0, 4)) || p.year
  }
  committing.value = true
  try {
    const res = await http.post('/ai-parser/commit', payload)
    ElMessage.success(
      `已入库会议 [${res.code}]，含 ${res.agenda_count} 议题、${res.doc_count} 成果、${res.action_count} 行动项`
    )
    commitResult.value = res
  } catch {
    // 错误提示由 http 拦截器统一处理
  } finally {
    committing.value = false
  }
}
</script>

<style scoped>
@keyframes riseIn {
  from { opacity: 0; transform: translateY(10px); }
  to { opacity: 1; transform: translateY(0); }
}

@keyframes pulseDot {
  0%, 100% { opacity: 1; transform: scale(1); }
  50% { opacity: 0.35; transform: scale(0.8); }
}

.anim-rise {
  animation: riseIn 320ms var(--ease-out, cubic-bezier(0.16, 1, 0.3, 1)) var(--delay, 0ms) both;
}

.pane-enter-enter-active { transition: opacity 280ms var(--ease-out), transform 280ms var(--ease-out); }
.pane-enter-leave-active { transition: opacity 180ms ease; }
.pane-enter-enter-from { opacity: 0; transform: translateX(16px); }
.pane-enter-leave-to { opacity: 0; }

.fade-slide-enter-active, .fade-slide-leave-active { transition: opacity 200ms ease, transform 200ms ease; }
.fade-slide-enter-from, .fade-slide-leave-to { opacity: 0; transform: translateY(-4px); }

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

.v5-kicker { margin: 0 0 6px; font-size: 12px; font-weight: 700; letter-spacing: 0.08em; color: var(--ink-3, #6b6b67); }
.v5-head h1 { margin: 0; font-size: 30px; font-weight: 700; letter-spacing: -0.03em; }
.v5-head-actions { display: flex; align-items: center; gap: 10px; }

/* Stepper */
.v5-stepper {
  margin: 0;
  padding: 0;
  list-style: none;
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  border-top: 1px solid var(--border-hair, #e4e4df);
  border-bottom: 1px solid var(--border-hair, #e4e4df);
}

.v5-stepper li {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 12px 14px;
  font-size: 13px;
  color: var(--ink-3, #6b6b67);
  border-bottom: 2px solid transparent;
  transition: color 180ms ease, border-color 180ms ease;
}

.v5-stepper li.active {
  color: var(--ink-1, #0b0b0c);
  font-weight: 700;
  border-bottom-color: var(--accent-vermilion, #e63312);
}

.v5-stepper li.done {
  color: var(--ink-1, #0b0b0c);
  border-bottom-color: var(--border-ink, #0b0b0c);
}

.step-num { font-size: 11px; font-weight: 700; opacity: 0.7; }
.v5-stepper li.active .step-num { color: var(--accent-vermilion, #e63312); opacity: 1; }

.parser-grid {
  display: grid;
  grid-template-columns: minmax(0, 860px);
  gap: 20px;
  align-items: start;
}

.parser-grid.expanded {
  grid-template-columns: minmax(0, 10fr) minmax(0, 14fr);
}

.swiss-pane {
  background: var(--bg-surface, #ffffff);
  border: 1px solid var(--border-hair, #e4e4df);
  border-top: 1.5px solid var(--border-ink, #0b0b0c);
  border-radius: 0;
}

.pane-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 14px 20px;
  border-bottom: 1px solid var(--border-hair, #e4e4df);
}

.pane-head h2 { margin: 0; font-size: 15px; font-weight: 700; }
.pane-meta { font-size: 12px; color: var(--ink-3, #6b6b67); }

.pane-tabs { display: inline-flex; border: 1px solid var(--border-hair, #e4e4df); }
.pane-tabs button { border: 0; background: transparent; padding: 4px 12px; font-size: 12px; font-weight: 600; color: var(--ink-2, #4a4a48); cursor: pointer; }
.pane-tabs button.active { background: var(--bg-ink, #0b0b0c); color: #ffffff; }

.pane-body { padding: 18px 20px 20px; }
.hint-row { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); column-gap: 14px; }
.hint-row :deep(.el-select), .hint-row :deep(.el-date-editor) { width: 100%; }
.full-span { grid-column: 1 / -1; }
.source-textarea :deep(.el-textarea__inner) { line-height: 1.75; font-size: 14px; }

.parsing-indicator {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 10px 14px;
  margin-bottom: 12px;
  background: #fafaf8;
  border-left: 3px solid var(--accent-vermilion, #e63312);
  font-size: 13px;
  font-weight: 500;
}

.pulse-dot {
  width: 8px;
  height: 8px;
  border-radius: 50%;
  background: var(--accent-vermilion, #e63312);
  animation: pulseDot 1.1s ease-in-out infinite;
}

.source-foot { display: flex; align-items: center; justify-content: space-between; gap: 12px; margin-top: 4px; }
.dirty-note { font-size: 12px; color: var(--accent-amber, #b86b08); font-weight: 500; }

/* Super-rounded Bento Summary inside Output */
.parse-bento-summary {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 12px;
  padding: 14px 20px;
  margin-bottom: 20px;
  border-radius: var(--radius-bento, 26px);
  background: var(--bg-ink, #0b0b0c);
  color: #ffffff;
}

.parse-bento-summary span { display: block; font-size: 11px; color: rgba(255, 255, 255, 0.65); }
.parse-bento-summary strong { font-size: 24px; font-weight: 700; }
.parse-bento-summary .engine-val { font-size: 13px; font-weight: 600; }

.section-block + .section-block { margin-top: 20px; padding-top: 18px; border-top: 1px solid var(--border-hair, #e4e4df); }
.section-block h3 { margin: 0 0 12px; font-size: 13px; font-weight: 700; letter-spacing: 0.04em; color: var(--ink-2, #4a4a48); }

.agenda-block { padding: 14px 0; border-top: 1px solid var(--border-hair, #e4e4df); }
.agenda-top { display: flex; align-items: center; justify-content: space-between; gap: 8px; font-size: 14px; }
.domain-tag { padding: 2px 8px; border: 1px solid var(--border-ink, #0b0b0c); font-size: 11px; font-weight: 600; }
.agenda-desc { margin: 6px 0 0; font-size: 12.5px; color: var(--ink-3, #6b6b67); line-height: 1.6; }

.doc-block { margin-top: 10px; padding-left: 12px; border-left: 2px solid var(--border-ink, #0b0b0c); }
.doc-top { display: flex; align-items: center; justify-content: space-between; font-size: 13px; font-weight: 600; margin-bottom: 8px; }
.doc-top small { margin-left: 6px; color: var(--ink-3, #6b6b67); font-weight: 500; }

.mini-add-btn {
  border: 1px solid var(--border-hair);
  background: transparent;
  padding: 2px 8px;
  font-size: 11.5px;
  font-weight: 600;
  color: var(--ink-1);
  cursor: pointer;
}
.mini-add-btn:hover { border-color: var(--border-ink); }

.action-edit-row { display: grid; gap: 6px; padding: 8px 0; border-top: 1px dashed var(--border-hair, #e4e4df); }
.action-title-line { display: flex; gap: 6px; align-items: center; }
.mini-del-btn {
  width: 24px;
  height: 24px;
  border: 1px solid var(--border-hair);
  background: transparent;
  color: var(--ink-3);
  cursor: pointer;
  flex-shrink: 0;
}
.mini-del-btn:hover { color: var(--accent-vermilion); border-color: var(--accent-vermilion); }

.action-edit-meta { display: grid; grid-template-columns: 1fr 140px; gap: 8px; }

.json-bar { display: flex; justify-content: space-between; align-items: center; margin-bottom: 8px; }
.json-box { margin: 0; padding: 16px; max-height: 520px; overflow: auto; background: #fafaf8; border: 1px solid var(--border-hair, #e4e4df); font-size: 12px; line-height: 1.6; }

.commit-bar { margin-top: 20px; padding-top: 16px; border-top: 1.5px solid var(--border-ink, #0b0b0c); display: flex; align-items: center; justify-content: flex-end; }
.commit-done { width: 100%; display: flex; align-items: center; justify-content: space-between; font-size: 13.5px; }
.go-trace { color: var(--accent-vermilion, #e63312); font-weight: 700; text-decoration: none; }
.go-trace:hover { text-decoration: underline; }

@media (prefers-reduced-motion: reduce) {
  .anim-rise, .pulse-dot { animation: none; }
}

@media (max-width: 1024px) {
  .parser-grid.expanded { grid-template-columns: 1fr; }
}

@media (max-width: 640px) {
  .v5-stepper { grid-template-columns: repeat(2, minmax(0, 1fr)); }
  .hint-row, .parse-bento-summary, .action-edit-meta { grid-template-columns: 1fr; }
}
</style>
