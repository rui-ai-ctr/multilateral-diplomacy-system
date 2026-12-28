<template>
  <section class="page" aria-labelledby="query-title">
    <header class="page-head v5-rise">
      <div>
        <p class="page-kicker">数据库设计与核心查询</p>
        <h1 id="query-title">核心查询</h1>
      </div>
      <div class="tabs" role="tablist">
        <button type="button" role="tab" :aria-selected="tab === 'query'" @click="tab = 'query'">查询演示</button>
        <button type="button" role="tab" :aria-selected="tab === 'schema'" @click="tab = 'schema'">数据库结构</button>
      </div>
    </header>

    <p v-if="database" class="engine v5-rise" :style="{ '--v5-i': 1 }">
      <b>{{ database.version }}</b><span>{{ database.tables.length }} 张表</span><span>{{ totalRows }} 行数据</span>
      <span v-for="(n, label) in database.objects" :key="label">{{ n }} 个{{ label }}</span>
    </p>

    <div v-if="tab === 'query'" class="lab v5-rise" :style="{ '--v5-i': 2 }">
      <nav class="list" aria-label="查询清单">
        <button v-for="(q, i) in queries" :key="q.id" type="button" :aria-current="q.id === current?.id" @click="select(q)">
          <span>{{ String(i + 1).padStart(2, '0') }}</span>
          <strong>{{ q.title }}</strong>
          <small>{{ q.tags.join('、') }}</small>
        </button>
      </nav>
      <article v-if="current" class="panel">
        <header>
          <h2>{{ current.title }}</h2>
          <p>{{ current.desc }}</p>
        </header>
        <pre class="sql" tabindex="0" aria-label="SQL 语句"><code><template v-for="(t, i) in tokens" :key="i"><b v-if="t.key">{{ t.text }}</b><template v-else>{{ t.text }}</template></template></code></pre>
        <div class="run">
          <el-button type="primary" :loading="busy === 'run'" @click="execute('run')">运行</el-button>
          <el-button :loading="busy === 'explain'" @click="execute('explain')">查看执行计划</el-button>
          <span v-if="result" role="status">{{ result.kind === 'run' ? `返回 ${result.rows.length} 行，用时 ${result.elapsed_ms} 毫秒` : '执行计划' }}</span>
        </div>
        <div v-if="result" class="result frame" tabindex="0" aria-label="查询结果">
          <table>
            <thead><tr><th v-for="c in result.columns" :key="c" scope="col">{{ c }}</th></tr></thead>
            <tbody><tr v-for="(row, i) in result.rows" :key="i"><td v-for="c in result.columns" :key="c" :class="{ num: isShort(row[c]) }">{{ row[c] ?? 'NULL' }}</td></tr></tbody>
          </table>
        </div>
      </article>
    </div>

    <div v-else class="schema v5-rise">
      <div class="figures">
        <figure v-for="f in FIGURES" :key="f.src">
          <figcaption>{{ f.title }}<a class="text-link" :href="f.src" target="_blank">查看大图</a></figcaption>
          <div class="frame"><img :src="f.src" :alt="f.title" /></div>
        </figure>
      </div>
      <ul v-if="database" class="tables">
        <li v-for="t in database.tables" :key="t.name"><code>{{ t.name }}</code><b>{{ t.rows }}</b></li>
      </ul>
    </div>
  </section>
</template>

<script setup>
import { computed, onMounted, ref, shallowRef } from 'vue'
import http from '@/api/http'

const FIGURES = [
  { src: '/er-concept.svg', title: '概念模型：11 个实体与 16 个联系' },
  { src: '/er.svg', title: '逻辑模型：16 张表与主外键关系' }
]
const tab = ref('query')
const queries = shallowRef([])
const database = shallowRef(null)
const current = shallowRef(null)
const result = shallowRef(null)
const busy = ref('')
// 数字与日期不换行
const isShort = (v) => typeof v === 'number' || /^\d{4}-\d{2}-\d{2}/.test(v)
const totalRows = computed(() => database.value.tables.reduce((n, t) => n + t.rows, 0))

const KEYWORDS = /\b(SELECT|DISTINCT|FROM|LEFT JOIN|JOIN|ON|WHERE|AND|OR|NOT|EXISTS|IN|GROUP BY|HAVING|ORDER BY|PARTITION BY|OVER|LIMIT|AS|CASE|WHEN|THEN|ELSE|END|WITH|UNION ALL|DESC|ASC|COUNT|SUM|AVG|ROUND|RANK|NULLIF|YEAR)\b/
const tokens = computed(() => current.value.sql.split(KEYWORDS).map((text, i) => ({ text, key: i % 2 === 1 })))

const execute = async (kind) => {
  const { id } = current.value
  busy.value = kind
  try {
    const data = await http.get(`/queries/${id}/${kind}`)
    if (current.value.id === id) result.value = { kind, ...data }
  } catch {
    // 错误提示由 http 拦截器统一处理
  } finally {
    busy.value = ''
  }
}
const select = (q) => {
  current.value = q
  result.value = null
  execute('run')
}

onMounted(async () => {
  http.get('/queries/database').then((d) => (database.value = d)).catch(() => {})
  try {
    queries.value = await http.get('/queries')
    select(queries.value[0])
  } catch {
    // 错误提示由 http 拦截器统一处理
  }
})
</script>

<style scoped>
.tabs button, .list button { padding: 0; border: 0; background: none; color: inherit; font: inherit; cursor: pointer; }
.tabs { display: flex; padding: 3px; border-radius: var(--radius-pill); background: rgba(22, 38, 63, .1); }
.tabs button { height: 32px; padding: 0 18px; border-radius: var(--radius-pill); color: var(--ink-2); font-size: 13px; font-weight: 600; }
.tabs [aria-selected=true] { background: var(--bg-ink); color: #fff; }
.engine { display: flex; flex-wrap: wrap; gap: 4px 22px; padding: 12px 0; border-top: 1px solid var(--border-strong); border-bottom: 1px solid var(--border-hair); color: var(--ink-2); font-size: 13px; }
.engine b { color: var(--ink-1); }
.lab { display: grid; grid-template-columns: 300px minmax(0, 1fr); gap: clamp(24px, 3vw, 48px); align-items: start; }
.list button { position: relative; border-radius: 8px; display: grid; grid-template-columns: 30px 1fr; width: 100%; padding: 11px 8px 11px 12px; border-bottom: 1px solid var(--border-hair); text-align: left; }
.list span { color: var(--ink-3); font-size: 12px; line-height: 22px; }
.list strong { font-size: 14px; line-height: 22px; }
.list small { grid-column: 2; color: var(--ink-3); font-size: 12px; }
.list button:hover { background: var(--bg-hover); }
.list [aria-current=true], .list [aria-current=true]:hover { background: var(--bg-subtle); }
.panel { min-width: 0; }
.panel h2 { font-size: 22px; font-weight: 700; }
.panel header p { margin-top: 4px; color: var(--ink-2); line-height: 1.75; }
.sql { max-height: 400px; overflow: auto; margin: 16px 0 14px; padding: 18px 22px; border-radius: var(--radius-bento); background: var(--bg-ink); color: rgba(255, 255, 255, .84); font: 13px/1.75 Consolas, 'SFMono-Regular', 'Microsoft YaHei', monospace; }
.sql b { color: #a9bdd8; font-weight: 400; }
.sql code { font-family: inherit; }
.run { display: flex; flex-wrap: wrap; align-items: center; gap: 10px; }
.run .el-button + .el-button { margin: 0; }
.run span { color: var(--ink-3); font-size: 13px; }
.result { max-height: 480px; margin-top: 14px; overflow: auto; }
table { width: 100%; border-collapse: collapse; font-size: 13px; }
th, td { padding: 9px 14px; border-bottom: 1px solid var(--border-hair); text-align: left; vertical-align: top; }
th { position: sticky; top: 0; background: var(--bg-rail); color: var(--ink-3); font-weight: 600; white-space: nowrap; }
td { min-width: 5em; }
td.num { white-space: nowrap; }
.schema { display: grid; grid-template-columns: minmax(0, 1fr) 260px; gap: 28px; align-items: start; }
.figures { display: grid; gap: 28px; min-width: 0; }
figure { margin: 0; }
figcaption { display: flex; justify-content: space-between; margin-bottom: 8px; font-weight: 600; }
figcaption a { font-weight: 400; font-size: 13px; }
figure img { width: 100%; max-width: 1100px; margin: 0 auto; padding: 16px; }
figure:first-child img { max-width: 720px; }
.tables { margin: 0; padding: 0; border-top: 1px solid var(--border-strong); list-style: none; }
.tables li { display: flex; justify-content: space-between; padding: 8px 0; border-bottom: 1px solid var(--border-hair); font-size: 13px; }
.tables code { font-family: Consolas, 'SFMono-Regular', monospace; }
@media (max-width: 1000px) {
  .lab, .schema { grid-template-columns: minmax(0, 1fr); }
}
</style>
