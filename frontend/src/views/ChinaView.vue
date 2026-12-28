<template>
  <section class="page" aria-labelledby="china-title" :aria-busy="loading">
    <header class="page-head v5-rise">
      <div>
        <p class="page-kicker">多边外交与全球治理</p>
        <h1 id="china-title">中国方案</h1>
        <p class="page-lead">从人类命运共同体理念到四大全球倡议，中国持续为多边合作提供公共产品。本页把每项倡议与会议成果、落实行动逐一对应，看倡议写进了哪些文件，又落实到哪一步。</p>
      </div>
    </header>

    <template v-if="data">
      <div class="stat-row v5-rise" :style="{ '--v5-i': 1 }">
        <article class="stat dark"><span>中国主办</span><strong>{{ data.summary.hosted_count }}<em>场会议</em></strong></article>
        <article class="stat"><span>中国参与</span><strong>{{ data.summary.joined_count }}<em>场，含主办与筹备中</em></strong></article>
        <article class="stat"><span>参与机制</span><strong>{{ data.summary.mechanism_count }}<em>个</em></strong></article>
        <article class="stat"><span>关联中国方案的成果</span><strong>{{ data.summary.linked_doc_count }}<em>/ {{ data.summary.doc_count }} 份</em></strong></article>
        <article class="stat"><span>相关行动平均进度</span><strong>{{ data.summary.linked_progress }}<em>%</em></strong></article>
      </div>

      <section class="block v5-rise" :style="{ '--v5-i': 2 }" aria-labelledby="initiative-title">
        <header>
          <h2 id="initiative-title">倡议提出与落地</h2>
          <p>按提出时间排列，点击查看对应成果</p>
        </header>
        <div class="timeline" role="tablist" aria-label="中国理念与全球倡议">
          <button v-for="n in data.initiatives" :key="n.code" type="button" role="tab" :aria-selected="n.code === active?.code" @click="activeCode = n.code">
            <time :datetime="n.proposed_date">{{ n.proposed_date.slice(0, 7).replace('-', '.') }}</time>
            <strong>{{ n.name }}</strong>
            <span>{{ n.doc_count }} 份成果，{{ n.action_count }} 项行动</span>
          </button>
        </div>
        <div v-if="active" :key="active.code" class="detail v5-rise">
          <div class="idea">
            <h3>{{ active.name }}</h3>
            <p class="core">{{ active.core_idea }}</p>
            <dl>
              <div><dt>提出时间</dt><dd>{{ active.proposed_date }}</dd></div>
              <div><dt>提出场合</dt><dd>{{ active.occasion }}</dd></div>
              <div><dt>涉及会议</dt><dd>{{ active.conference_count }} 场</dd></div>
              <div><dt>行动平均进度</dt><dd>{{ active.action_count ? `${active.avg_progress_pct}%` : '暂无行动' }}</dd></div>
            </dl>
          </div>
          <ul class="docs">
            <li v-for="d in active.docs" :key="d.doc_id">
              <div>
                <strong>{{ d.doc_title }}</strong>
                <p>
                  <span class="relation" :class="d.relation_type">{{ RELATION[d.relation_type] }}</span>
                  <router-link class="text-link" :to="`/trace/${d.conference_id}`">{{ d.conference_title }}</router-link>
                </p>
              </div>
              <div v-if="d.action_count" class="bar" :aria-label="`${d.action_count} 项行动，平均进度 ${d.avg_progress_pct}%`">
                <i><i :style="{ width: `${d.avg_progress_pct}%` }"></i></i><b>{{ Math.round(d.avg_progress_pct) }}%</b>
              </div>
              <span v-else class="bar none">暂无行动</span>
            </li>
          </ul>
        </div>
        <p class="note">“文件写入”指成果文件写入该理念或文件由中方发起；“理念契合”为本课程项目依据主题所作标注，不代表文件原文。</p>
      </section>

      <div class="columns">
        <section class="block v5-rise" :style="{ '--v5-i': 3 }" aria-labelledby="host-title">
          <header><h2 id="host-title">中国主场外交</h2><p>{{ data.hosted.length }} 场</p></header>
          <ol class="hosted">
            <li v-for="c in data.hosted" :key="c.id">
              <time :datetime="c.start_date">{{ c.start_date }}<span>{{ c.host_city }}</span></time>
              <div>
                <router-link :to="`/trace/${c.id}`"><strong>{{ c.title }}</strong></router-link>
                <p>{{ c.summary }}</p>
                <p class="meta"><span>{{ c.participant_count }} 个参会国</span><span>{{ c.doc_count }} 份成果</span><span>{{ c.action_count }} 项行动，进度 {{ c.avg_progress_pct }}%</span></p>
              </div>
            </li>
          </ol>
        </section>
        <section class="block v5-rise" :style="{ '--v5-i': 4 }" aria-labelledby="partner-title">
          <header><h2 id="partner-title">多边场合的伙伴</h2><p>与中国共同参会次数，前 12 位</p></header>
          <ul class="partners">
            <li v-for="p in data.partners" :key="p.name_zh">
              <span>{{ p.name_zh }}</span><i><i :style="{ width: `${p.meeting_count / data.partners[0].meeting_count * 100}%` }"></i></i><b>{{ p.meeting_count }}</b>
            </li>
          </ul>
        </section>
      </div>
    </template>
    <p v-else class="empty">{{ loading ? '正在读取…' : '数据暂时无法读取。' }}<button v-if="!loading" type="button" class="text-link" @click="load">重新加载</button></p>
  </section>
</template>

<script setup>
import { computed, onMounted, ref, shallowRef } from 'vue'
import http from '@/api/http'

const RELATION = { explicit: '文件写入', aligned: '理念契合' }
const loading = ref(true)
const data = shallowRef(null)
const activeCode = ref('BRI')
const active = computed(() => data.value?.initiatives.find((n) => n.code === activeCode.value) || data.value?.initiatives[0])

const load = async () => {
  loading.value = true
  try {
    data.value = await http.get('/china/overview')
  } catch {
    // 错误提示由 http 拦截器统一处理
  } finally {
    loading.value = false
  }
}
onMounted(load)
</script>

<style scoped>
button { padding: 0; border: 0; background: none; color: inherit; font: inherit; text-align: left; cursor: pointer; }
ul, ol, dl, dd { margin: 0; padding: 0; list-style: none; }
.timeline { display: grid; grid-template-columns: repeat(7, minmax(0, 1fr)); border-top: 1px solid var(--border-hair); }
.timeline button { position: relative; display: grid; align-content: start; gap: 4px; padding: 18px 12px 16px 0; border-bottom: 1px solid var(--border-hair); }
.timeline button + button { padding-left: 14px; }
.timeline button::before { content: ''; position: absolute; top: -1px; left: 0; right: 0; height: 3px; background: var(--accent-land); transform: scaleX(0); transform-origin: left; transition: transform var(--dur-base) var(--ease-out); }
.timeline [aria-selected=true]::before { transform: none; }
.timeline time { color: var(--ink-3); font-size: 13px; }
.timeline strong { font-size: 16px; line-height: 1.45; }
.timeline span { color: var(--ink-3); font-size: 12px; }
.timeline button:hover strong { text-decoration: underline; text-decoration-thickness: 1px; text-underline-offset: 4px; }
.timeline [aria-selected=true] time { color: var(--accent-land); font-weight: 600; }
.detail { display: grid; grid-template-columns: minmax(0, 4fr) minmax(0, 8fr); gap: 20px clamp(28px, 4vw, 64px); padding: 26px 0 18px; }
.idea h3 { font-size: 24px; font-weight: 700; line-height: 1.35; }
.core { margin: 8px 0 16px; font-size: 16px; line-height: 1.8; color: var(--ink-2); }
.idea dl div { display: grid; grid-template-columns: 7em 1fr; padding: 8px 0; border-top: 1px solid var(--border-hair); font-size: 13px; }
dt { color: var(--ink-3); }
.docs { max-height: 430px; overflow-y: auto; }
.docs li { display: grid; grid-template-columns: minmax(0, 1fr) 150px; align-items: center; gap: 20px; padding: 12px 12px 12px 0; border-bottom: 1px solid var(--border-hair); }
.docs strong { font-size: 15px; font-weight: 600; }
.docs p { display: flex; flex-wrap: wrap; gap: 4px 12px; margin-top: 2px; color: var(--ink-2); font-size: 13px; }
.relation { color: var(--ink-3); }
.relation.explicit { color: var(--accent-land); font-weight: 600; }
.bar { display: flex; align-items: center; gap: 10px; font-size: 13px; }
.bar > i, .partners li > i { flex: 1; height: 8px; border-radius: 4px; background: var(--track); }
.bar i i, .partners i i { display: block; height: 100%; border-radius: 4px; background: var(--accent-land); }
.partners i i { background: var(--accent-done); }
.bar b { width: 38px; text-align: right; }
.bar.none { color: var(--ink-3); }
.note { color: var(--ink-3); font-size: 12px; }
.columns { display: grid; grid-template-columns: minmax(0, 8fr) minmax(0, 4fr); gap: clamp(28px, 4vw, 64px); margin-top: 8px; }
.hosted li { display: grid; grid-template-columns: 116px minmax(0, 1fr); gap: 16px; padding: 16px 0; border-top: 1px solid var(--border-hair); }
.hosted time { font-size: 14px; font-weight: 600; }
.hosted time span { display: block; color: var(--ink-3); font-size: 13px; font-weight: 400; }
.hosted strong { font-size: 16px; }
.hosted a:hover strong { text-decoration: underline; text-decoration-thickness: 1px; text-underline-offset: 4px; }
.hosted p { max-width: 46em; margin-top: 4px; color: var(--ink-2); line-height: 1.75; }
.hosted .meta { display: flex; flex-wrap: wrap; gap: 0 18px; color: var(--ink-3); font-size: 13px; }
.partners li { display: grid; grid-template-columns: 7.5em 1fr 24px; align-items: center; gap: 12px; padding: 8px 0; border-top: 1px solid var(--border-hair); font-size: 14px; }
.partners b { text-align: right; }
.empty { display: flex; gap: 12px; padding: 48px 0; color: var(--ink-3); }
@media (max-width: 1080px) {
  .timeline { grid-template-columns: repeat(2, minmax(0, 1fr)); }
  .timeline button, .timeline button + button { padding: 14px 12px; }
  .detail, .columns { grid-template-columns: minmax(0, 1fr); }
}
@media (max-width: 640px) {
  .docs li { grid-template-columns: minmax(0, 1fr); gap: 6px; }
}
</style>
