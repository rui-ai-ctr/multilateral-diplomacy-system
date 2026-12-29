<template>
  <section class="v5-page parser-page" aria-labelledby="parser-title">
    <header class="v5-head anim-rise">
      <div>
        <p class="v5-kicker">外交公报结构化解析</p>
        <h1 id="parser-title">公报解析</h1>
      </div>
      <div class="v5-head-actions">
        <el-dropdown split-button :disabled="busy" @click="loadSample(1)" @command="loadSample">
          填入示例公报
          <template #dropdown>
            <el-dropdown-menu>
              <el-dropdown-item :command="1">上合组织比什凯克峰会</el-dropdown-item>
              <el-dropdown-item :command="2">二十国集团迈阿密峰会</el-dropdown-item>
            </el-dropdown-menu>
          </template>
        </el-dropdown>
        <el-button :aria-expanded="showEngine" @click="showEngine = !showEngine">引擎设置</el-button>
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
      <EngineSettings
        v-show="showEngine"
        class="engine-slot anim-rise"
        style="--delay: 130ms"
        @change="engineConfig = $event"
      />

      <!-- Sharp Swiss Editorial Source Input -->
      <section class="swiss-pane source-pane anim-rise" style="--delay: 90ms" aria-labelledby="input-title">
        <div class="pane-head">
          <h2 id="input-title">联网搜索会议</h2>
          <span v-if="showSource" class="pane-meta">{{ rawText.trim().length }} 字</span>
        </div>

        <el-form label-position="top" class="pane-body" :disabled="busy">
          <el-form-item label="输入会议名称，由 DeepSeek 联网搜索并自动解析">
            <div class="search-row">
              <el-input
                v-model="searchQuery"
                maxlength="300"
                clearable
                size="large"
                placeholder="例如：2026年上合组织比什凯克峰会"
                @keydown.enter.prevent="handleSearch"
              />
              <el-button type="primary" size="large" :disabled="busy" :loading="searching" @click="handleSearch">
                {{ searching ? '正在搜索…' : '搜索并解析' }}
              </el-button>
            </div>
          </el-form-item>

          <p v-if="searchError" class="search-error" role="alert">
            {{ searchError }}。也可以点右上角“填入示例公报”，不联网演示。
          </p>

          <div v-if="!parsedResult" class="quick-row">
            <span>点一下直接搜索</span>
            <button v-for="name in QUICK_SEARCHES" :key="name" type="button" :disabled="busy" @click="quickSearch(name)">{{ name }}</button>
          </div>

          <div v-if="pasteMode" class="hint-row">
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

          <el-form-item v-if="showSource" :label="sources.length ? '搜到的资料（可以修改后重新解析）' : '公报原文（至少 20 字）'">
            <el-input
              v-model="rawText"
              type="textarea"
              :rows="parsedResult ? 16 : 12"
              class="source-textarea"
              placeholder="把公报全文粘贴到这里，再点“解析公报”。"
            />
          </el-form-item>

          <div v-if="sources.length" class="source-list">
            <span>资料来源</span>
            <a v-for="s in sources" :key="s.url" :href="s.url" target="_blank" rel="noopener noreferrer">{{ s.title }}</a>
          </div>

          <Transition name="fade-slide">
            <div v-if="searching" class="parsing-indicator" role="status">
              <span class="pulse-dot"></span>
              <span>DeepSeek 正在联网搜索并整理资料，已用 {{ elapsed }} 秒</span>
            </div>
            <div v-else-if="parsing" class="parsing-indicator" role="status">
              <span class="pulse-dot"></span>
              <span>{{ engineConfig?.configured ? `${engineConfig.engine} 正在逐段解析，已用 ${elapsed} 秒，长公报可能需要几分钟` : '正在用内置规则生成结果…' }}</span>
            </div>
          </Transition>

          <div class="source-foot">
            <span v-if="showSource && sourceModified" class="dirty-note">原文已修改，如需按新内容覆盖右侧校对请重新解析。</span>
            <button v-else-if="!sources.length" type="button" class="paste-toggle" :disabled="busy" @click="togglePaste">
              {{ showSource ? '收起，改用联网搜索' : '已有公报原文？改为粘贴' }}
            </button>
            <span v-else></span>
            <el-button v-if="showSource" :type="sources.length ? '' : 'primary'" :disabled="busy" :loading="parsing" @click="handleParse">
              {{ parsing ? '正在解析…' : parsedResult ? '重新解析' : '解析公报' }}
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

            <p v-if="parseNotice" class="parse-notice" role="status">{{ parseNotice }}</p>

            <template v-if="activeTab === 'visual'">
              <div class="section-block">
                <h3>会议主信息</h3>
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
                  <el-form-item label="会议级别">
                    <el-select v-model="parsedResult.level">
                      <el-option v-for="(name, key) in CONFERENCE_LEVEL" :key="key" :label="name" :value="key" />
                    </el-select>
                  </el-form-item>
                  <el-form-item label="会议主题">
                    <el-input v-model="parsedResult.theme" maxlength="255" placeholder="原文未写明可留空" />
                  </el-form-item>
                  <el-form-item label="会议摘要" class="full-span">
                    <el-input v-model="parsedResult.summary" type="textarea" autosize />
                  </el-form-item>
                </el-form>
              </div>

              <div class="section-block">
                <h3>议题、成果与可增删修订行动项</h3>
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
                    <p class="doc-meta">
                      {{ DOC_TYPES[doc.doc_type] }} · {{ BINDING_LEVELS[doc.binding_level] }} · {{ doc.adopted_date }}
                    </p>
                    <p v-if="doc.summary && doc.summary !== ag.description" class="agenda-desc">{{ doc.summary }}</p>
                    <div v-for="(act, actIdx) in doc.actions || []" :key="act.code || actIdx" class="action-edit-row">
                      <div class="action-title-line">
                        <el-input v-model="act.title" type="textarea" autosize resize="none" size="small" :disabled="busy || !!commitResult" placeholder="行动标题" />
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
import { computed, onMounted, onUnmounted, ref } from 'vue'
import { ElMessage } from 'element-plus'
import http from '@/api/http'
import EngineSettings from '@/components/EngineSettings.vue'
import { BINDING_LEVELS, CONFERENCE_LEVEL, DOC_TYPES } from '@/utils/labels'
import { useAuthStore } from '@/stores/auth'

const auth = useAuthStore()

const mechanismHint = ref('')
const countryHint = ref('')
const rawText = ref('')
const lastParsedText = ref('')
const parsing = ref(false)
const searchQuery = ref('')
const searching = ref(false)
const searchError = ref('')
const sources = ref([])
const pasteMode = ref(false)
const showSource = computed(() => pasteMode.value || sources.value.length > 0)

// 示例库中没有这两场会议，搜索后可以直接演示入库
const QUICK_SEARCHES = ['2026年上合组织比什凯克峰会', '2026年二十国集团迈阿密峰会']
const committing = ref(false)
const engineUsed = ref('')
const engineConfig = ref(null)
const showEngine = ref(false)
const parseNotice = ref('')
const elapsed = ref(0)
let timer = 0
const parsedResult = ref(null)
const commitResult = ref(null)
const activeTab = ref('visual')
const mechanisms = ref([])
const countries = ref([])
const mechLoading = ref(false)

const workflowSteps = [
  { id: 1, label: '输入会议名称' },
  { id: 2, label: '联网搜索与提取' },
  { id: 3, label: '人工校对修订' },
  { id: 4, label: '正式入库溯源' }
]

const currentStep = computed(() => {
  if (commitResult.value) return 4
  if (parsedResult.value) return 3
  if (parsing.value || searching.value) return 2
  return 1
})

const busy = computed(() => searching.value || parsing.value || committing.value)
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
  parseNotice.value = ''
  commitResult.value = null
  lastParsedText.value = ''
  if (!pasteMode.value) rawText.value = ''
  sources.value = []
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

// 示例依据公开报道整理，两场会议均未录入示例库，可直接用于演示入库
const SAMPLES = {
  1: `上海合作组织成员国元首理事会会议（比什凯克）
2026年9月1日，上海合作组织成员国元首理事会会议在吉尔吉斯斯坦比什凯克举行，发表《上海合作组织二十五周年比什凯克宣言》。
成员国将落实《上合组织未来10年（2026—2035年）发展战略》，提升组织在国际事务中的作用。
成员国签署应对气候变化合作备忘录，并落实生物多样性保护联合行动计划（2026—2031年）。
各方支持发展中小企业，扩大区域贸易与投资合作。`,
  2: `二十国集团领导人第二十一次峰会（迈阿密）
2026年12月14日至15日，二十国集团领导人第二十一次峰会在美国迈阿密举行，会后发表《多拉尔宣言》，部分成员未签署。
各方就能源供应链韧性、关键矿产和债务处理形成一定共识。
会议讨论了人工智能发展与治理，各方立场存在分歧。
轮值主席国由美国移交英国，下一次峰会将于2027年在曼彻斯特举行。`
}

const loadSample = (idx) => {
  if (busy.value) return
  rawText.value = SAMPLES[idx]
  sources.value = []
  pasteMode.value = true
  searchError.value = ''
  mechanismHint.value = ''
  countryHint.value = ''
}

const quickSearch = (name) => {
  searchQuery.value = name
  handleSearch()
}

const togglePaste = () => {
  pasteMode.value = !pasteMode.value
  if (!pasteMode.value) clearPreview()
}

const handleSearch = async () => {
  if (busy.value) return
  const query = searchQuery.value.trim()
  if (query.length < 2) {
    ElMessage.warning('请输入会议名称')
    return
  }
  if (!engineConfig.value?.configured) {
    showEngine.value = true
    ElMessage.warning('联网生成需要先接入 DeepSeek，请填写密钥')
    return
  }
  searching.value = true
  searchError.value = ''
  elapsed.value = 0
  timer = setInterval(() => elapsed.value++, 1000)
  try {
    const res = await http.post('/ai-parser/search', { query }, { timeout: 330000, silent: true })
    clearPreview()
    rawText.value = res.text
    sources.value = res.sources
    pasteMode.value = false
    // 以搜到的实际会议为准，不用提示覆盖机制和东道国
    mechanismHint.value = ''
    countryHint.value = ''
  } catch (err) {
    const detail = err.response?.data?.detail
    searchError.value = typeof detail === 'string' ? detail : '搜索没有成功，请检查系统是否还在运行'
    return
  } finally {
    clearInterval(timer)
    searching.value = false
  }
  await handleParse()
}

const handleParse = async () => {
  if (busy.value) return
  if (rawText.value.trim().length < 20) {
    ElMessage.warning('请输入至少 20 字的公报文本')
    return
  }
  parsing.value = true
  elapsed.value = 0
  timer = setInterval(() => elapsed.value++, 1000)
  try {
    const res = await http.post('/ai-parser/parse', {
      raw_text: rawText.value,
      mechanism_code: mechanismHint.value || null
    }, { timeout: 330000 })
    commitResult.value = null
    engineUsed.value = res.engine
    parseNotice.value = res.notice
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
    clearInterval(timer)
    parsing.value = false
  }
}

onUnmounted(() => clearInterval(timer))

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
    host_city: p.host_city.trim()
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
  padding: 0 0 40px;
  color: var(--ink-1);
  font-variant-numeric: tabular-nums;
}

.v5-head {
  display: flex;
  align-items: flex-end;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 16px;
}

.v5-kicker { margin: 0; color: var(--ink-3); font-size: 13px; font-weight: 500; }
.v5-head h1 { margin: 0; font-size: 34px; font-weight: 900; line-height: 1.3; }
.v5-head-actions { display: flex; align-items: center; gap: 10px; }

/* Stepper */
.v5-stepper {
  margin: 0;
  padding: 0;
  list-style: none;
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  border-top: 1px solid var(--border-hair);
  border-bottom: 1px solid var(--border-hair);
}

.v5-stepper li {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 12px 14px;
  font-size: 13px;
  color: var(--ink-3);
  border-bottom: 2px solid transparent;
  transition: color 180ms ease, border-color 180ms ease;
}

.v5-stepper li.active {
  color: var(--ink-1);
  font-weight: 700;
  border-bottom-color: var(--accent-land);
}

.v5-stepper li.done {
  color: var(--ink-1);
  border-bottom-color: var(--border-ink);
}

.step-num { font-size: 12px; font-weight: 700; opacity: 0.7; }
.v5-stepper li.active .step-num { color: var(--accent-land); opacity: 1; }

.parser-grid {
  display: grid;
  grid-template-columns: minmax(0, 1fr);
  gap: 20px;
  align-items: start;
}

.parser-grid.expanded {
  grid-template-columns: minmax(0, 10fr) minmax(0, 14fr);
}

.engine-slot { grid-column: 1 / -1; }

.search-row { display: flex; gap: 10px; width: 100%; }
.search-error { margin: 0 0 16px; font-size: 13px; line-height: 1.6; color: var(--accent-overdue); }
.quick-row { display: flex; flex-wrap: wrap; align-items: center; gap: 8px; margin-bottom: 18px; font-size: 13px; color: var(--ink-3); }
.quick-row button { padding: 6px 12px; border: 1px solid var(--border-hair); border-radius: var(--radius-sm); background: transparent; color: var(--ink-1); font: inherit; cursor: pointer; }
.quick-row button:hover:not(:disabled) { border-color: var(--border-ink); }
.quick-row button:disabled { opacity: .5; cursor: default; }
.paste-toggle { padding: 0; border: 0; background: none; color: var(--accent-ocean); font: inherit; font-size: 13px; cursor: pointer; }
.source-list { display: flex; flex-wrap: wrap; gap: 4px 14px; margin-bottom: 14px; font-size: 12.5px; line-height: 1.7; color: var(--ink-3); }
.source-list a { color: var(--accent-ocean); overflow-wrap: anywhere; }

.parse-notice {
  margin: 0 0 20px;
  padding: 10px 14px;
  border: 1px solid var(--accent-amber);
  border-radius: var(--radius-bento);
  color: var(--accent-amber);
  font-size: 13px;
  line-height: 1.6;
}

.doc-meta { margin: 0 0 6px; font-size: 12px; color: var(--ink-3); }

.swiss-pane {
  background: var(--bg-surface);
  border: 1px solid var(--border-hair);
  border-top: 1px solid var(--border-strong);
  border-radius: var(--radius-bento);
  overflow: hidden;
}

.pane-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 14px 20px;
  border-bottom: 1px solid var(--border-hair);
}

.pane-head h2 { margin: 0; font-size: 15px; font-weight: 700; }
.pane-meta { font-size: 12px; color: var(--ink-3); }

.pane-tabs { display: inline-flex; padding: 2px; border-radius: 6px; background: rgba(22, 38, 63, .1); }
.pane-tabs button { border: 0; border-radius: 4px; background: transparent; padding: 5px 14px; font-size: 12px; font-weight: 600; color: var(--ink-2); cursor: pointer; }
.pane-tabs button.active { background: var(--bg-ink); color: #ffffff; }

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
  background: var(--bg-rail);
  border-radius: 8px;
  font-size: 13px;
  font-weight: 500;
}

.pulse-dot {
  width: 8px;
  height: 8px;
  border-radius: 50%;
  background: var(--accent-land);
  animation: pulseDot 1.1s ease-in-out infinite;
}

.source-foot { display: flex; align-items: center; justify-content: space-between; gap: 12px; margin-top: 4px; }
.dirty-note { font-size: 12px; color: var(--accent-amber); font-weight: 500; }

/* Super-rounded Bento Summary inside Output */
.parse-bento-summary {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 12px;
  padding: 14px 20px;
  margin-bottom: 20px;
  border-radius: var(--radius-bento);
  background: var(--accent-done);
  color: #ffffff;
}

.parse-bento-summary span { display: block; font-size: 12px; color: rgba(255, 255, 255, .82); }
.parse-bento-summary strong { font-size: 24px; font-weight: 700; }
.parse-bento-summary .engine-val { font-size: 13px; font-weight: 600; }

.section-block + .section-block { margin-top: 20px; padding-top: 18px; border-top: 1px solid var(--border-hair); }
.section-block h3 { margin: 0 0 12px; font-size: 13px; font-weight: 700; letter-spacing: 0.04em; color: var(--ink-2); }

.agenda-block { padding: 14px 0; border-top: 1px solid var(--border-hair); }
.agenda-top { display: flex; align-items: center; justify-content: space-between; gap: 8px; font-size: 14px; }
.domain-tag { padding: 2px 8px; border-radius: 4px; background: rgba(22, 38, 63, .1); font-size: 12px; font-weight: 600; }
.agenda-desc { margin: 6px 0 0; font-size: 12.5px; color: var(--ink-3); line-height: 1.6; }

.doc-block { margin-top: 10px; padding-left: 12px; border-left: 2px solid var(--border-strong); }
.doc-top { display: flex; align-items: center; justify-content: space-between; font-size: 13px; font-weight: 600; margin-bottom: 8px; }
.doc-top small { margin-left: 6px; color: var(--ink-3); font-weight: 500; }

.mini-add-btn {
  border: 1px solid var(--border-hair);
  border-radius: 4px;
  background: transparent;
  padding: 2px 10px;
  font-size: 12px;
  font-weight: 600;
  color: var(--ink-1);
  cursor: pointer;
}
.mini-add-btn:hover { border-color: var(--border-ink); }

.action-edit-row { display: grid; gap: 6px; padding: 8px 0; border-top: 1px dashed var(--border-hair); }
.action-title-line { display: flex; gap: 6px; align-items: center; }
.mini-del-btn {
  width: 24px;
  height: 24px;
  border: 1px solid var(--border-hair);
  border-radius: 8px;
  background: transparent;
  color: var(--ink-3);
  cursor: pointer;
  flex-shrink: 0;
}
.mini-del-btn:hover { color: var(--accent-overdue); border-color: var(--accent-overdue); }

.action-edit-meta :deep(.el-date-editor) { width: 100%; }

.action-edit-meta { display: grid; grid-template-columns: 1fr 140px; gap: 8px; }

.json-bar { display: flex; justify-content: space-between; align-items: center; margin-bottom: 8px; }
.json-box { margin: 0; padding: 16px; max-height: 520px; overflow: auto; background: var(--bg-rail); border: 1px solid var(--border-hair); border-radius: 8px; font-size: 12px; line-height: 1.6; }

.commit-bar { margin-top: 20px; padding-top: 16px; border-top: 1px solid var(--border-strong); display: flex; align-items: center; justify-content: flex-end; }
.commit-done { width: 100%; display: flex; align-items: center; justify-content: space-between; font-size: 13.5px; }
.go-trace { color: var(--accent-land); font-weight: 700; text-decoration: none; }
.go-trace:hover { text-decoration: underline; }

@media (prefers-reduced-motion: reduce) {
  .anim-rise, .pulse-dot { animation: none; }
}

@media (max-width: 1024px) {
  .parser-grid, .parser-grid.expanded { grid-template-columns: minmax(0, 1fr); }
}

@media (max-width: 640px) {
  .v5-stepper { grid-template-columns: repeat(2, minmax(0, 1fr)); }
  .hint-row, .parse-bento-summary, .action-edit-meta { grid-template-columns: 1fr; }
}
</style>
