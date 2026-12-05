<template>
  <div class="dashboard-screen">
    <header class="screen-header">
      <div>
        <h1>全球多边外交与国际会议治理态势大屏</h1>
        <p>五要素业务闭环：机制 → 会议 → 议题 → 成果文件 → 落实行动（离线世界地图 GeoJSON）</p>
      </div>
      <div class="header-actions">
        <el-button type="primary" size="small" @click="loadData">刷新态势</el-button>
        <el-button type="warning" size="small" @click="$router.push('/ai-parser')">AI 公报拆解</el-button>
      </div>
    </header>

    <section class="kpi-grid">
      <div class="kpi-card">
        <div class="kpi-label">多边外交机制</div>
        <div class="kpi-val cyan">{{ kpi.mechanism_count }}</div>
      </div>
      <div class="kpi-card">
        <div class="kpi-label">国际会议台账</div>
        <div class="kpi-val blue">{{ kpi.conference_count }}</div>
      </div>
      <div class="kpi-card">
        <div class="kpi-label">核心议题 / 成果</div>
        <div class="kpi-val gold">{{ kpi.agenda_count }} / {{ kpi.doc_count }}</div>
      </div>
      <div class="kpi-card">
        <div class="kpi-label">落实行动项总数</div>
        <div class="kpi-val white">{{ kpi.action_count }}</div>
      </div>
      <div class="kpi-card">
        <div class="kpi-label">全球平均履约率</div>
        <div class="kpi-val green">{{ kpi.avg_progress_pct }}%</div>
      </div>
      <div class="kpi-card risk-card" @click="$router.push('/audit-risk')">
        <div class="kpi-label">红 / 黄 / 绿灯分布</div>
        <div class="kpi-val">
          <span class="dot-red">{{ kpi.red_risk_count }}</span> /
          <span class="dot-yellow">{{ kpi.yellow_risk_count }}</span> /
          <span class="dot-green">{{ kpi.green_risk_count }}</span>
        </div>
      </div>
    </section>

    <section class="charts-main">
      <div class="panel map-panel">
        <div class="panel-title">全球多边峰会主办热力分布（离线世界地图）</div>
        <div ref="worldMapRef" class="chart-box map-box"></div>
      </div>
      <div class="side-panels">
        <div class="panel">
          <div class="panel-title">治理议题领域分布</div>
          <div ref="domainChartRef" class="chart-box small-box"></div>
        </div>
        <div class="panel">
          <div class="panel-title">多边机制活跃度排行</div>
          <div ref="mechChartRef" class="chart-box small-box"></div>
        </div>
      </div>
    </section>

    <section class="panel bottom-panel">
      <div class="panel-title">年度多边会议与成果/行动产出趋势</div>
      <div ref="yearChartRef" class="chart-box trend-box"></div>
    </section>
  </div>
</template>

<script setup>
import { nextTick, onBeforeUnmount, onMounted, reactive, ref } from 'vue'
import * as echarts from 'echarts'
import http from '@/api/http'

const worldMapRef = ref(null)
const domainChartRef = ref(null)
const mechChartRef = ref(null)
const yearChartRef = ref(null)

let charts = []
let mapRegistered = false

const kpi = reactive({
  mechanism_count: 0,
  conference_count: 0,
  agenda_count: 0,
  doc_count: 0,
  action_count: 0,
  avg_progress_pct: 0,
  red_risk_count: 0,
  yellow_risk_count: 0,
  green_risk_count: 0
})

const ensureWorldMap = async () => {
  if (mapRegistered) return
  const resp = await fetch('/geo/world.json')
  const geoJson = await resp.json()
  echarts.registerMap('world', geoJson)
  mapRegistered = true
}

const renderCharts = (data) => {
  charts.forEach((c) => c.dispose())
  charts = []

  // 1. 世界地图
  const mapChart = echarts.init(worldMapRef.value)
  mapChart.setOption({
    backgroundColor: 'transparent',
    tooltip: {
      trigger: 'item',
      backgroundColor: '#0b2447',
      borderColor: '#38bdf8',
      textStyle: { color: '#f8fafc' },
      formatter: (params) => {
        const d = params.data
        if (!d) return `${params.name}：暂无主办峰会记录`
        return `
          <div style="font-weight:700;margin-bottom:4px;">${d.name_zh || params.name}</div>
          <div>主办会议：<b>${d.value}</b> 场</div>
          <div>产出成果：<b>${d.outcome_doc_count || 0}</b> 份</div>
          <div>平均履约率：<b>${d.avg_progress_pct || 0}%</b></div>
        `
      }
    },
    visualMap: {
      min: 0,
      max: 4,
      left: 14,
      bottom: 14,
      text: ['高频主办', '未主办'],
      textStyle: { color: '#94a3b8' },
      inRange: { color: ['#102a4c', '#1d4ed8', '#38bdf8', '#f5b942'] }
    },
    geo: {
      map: 'world',
      roam: true,
      zoom: 1.18,
      itemStyle: {
        areaColor: '#102a4c',
        borderColor: '#2563eb',
        borderWidth: 0.7
      },
      emphasis: {
        itemStyle: { areaColor: '#0284c7' },
        label: { show: false }
      }
    },
    series: [
      {
        name: '主办热力',
        type: 'map',
        geoIndex: 0,
        data: data.world_heatmap
      },
      {
        name: '峰会坐标',
        type: 'effectScatter',
        coordinateSystem: 'geo',
        rippleEffect: { brushType: 'stroke', scale: 3.2 },
        symbolSize: (val) => Math.max(10, (val[2] || 1) * 6),
        itemStyle: { color: '#f5b942', shadowBlur: 10, shadowColor: '#f5b942' },
        data: data.world_heatmap.map((item) => ({
          ...item,
          value: item.coords
        }))
      }
    ]
  })
  charts.push(mapChart)

  // 2. 议题领域环形图
  const domainChart = echarts.init(domainChartRef.value)
  domainChart.setOption({
    backgroundColor: 'transparent',
    tooltip: { trigger: 'item', formatter: '{b}：{c} 项 ({d}%)' },
    legend: {
      orient: 'vertical',
      right: 8,
      top: 'middle',
      itemWidth: 10,
      itemHeight: 10,
      textStyle: { color: '#cbd5e1', fontSize: 12 }
    },
    series: [
      {
        type: 'pie',
        radius: ['46%', '74%'],
        center: ['36%', '50%'],
        itemStyle: { borderRadius: 5, borderColor: '#0d213d', borderWidth: 2 },
        label: { show: false },
        emphasis: {
          label: { show: true, fontSize: 13, fontWeight: 'bold', color: '#f8fafc' }
        },
        data: data.by_domain
      }
    ]
  })
  charts.push(domainChart)

  // 3. 多边机制柱状图
  const mechChart = echarts.init(mechChartRef.value)
  mechChart.setOption({
    backgroundColor: 'transparent',
    tooltip: { trigger: 'axis' },
    grid: { top: 14, right: 16, bottom: 26, left: 40 },
    xAxis: {
      type: 'category',
      data: data.by_mechanism.map((m) => m.code),
      axisLabel: { color: '#cbd5e1', fontSize: 11 }
    },
    yAxis: {
      type: 'value',
      minInterval: 1,
      axisLabel: { color: '#94a3b8' },
      splitLine: { lineStyle: { color: 'rgba(148,163,184,0.15)' } }
    },
    series: [
      {
        type: 'bar',
        barWidth: 22,
        itemStyle: {
          borderRadius: [4, 4, 0, 0],
          color: new echarts.graphic.LinearGradient(0, 0, 0, 1, [
            { offset: 0, color: '#38bdf8' },
            { offset: 1, color: '#1d4ed8' }
          ])
        },
        data: data.by_mechanism.map((m) => m.count)
      }
    ]
  })
  charts.push(mechChart)

  // 4. 年度趋势图
  const yearChart = echarts.init(yearChartRef.value)
  yearChart.setOption({
    backgroundColor: 'transparent',
    tooltip: { trigger: 'axis' },
    legend: { top: 0, textStyle: { color: '#cbd5e1' } },
    grid: { top: 34, right: 20, bottom: 26, left: 42 },
    xAxis: {
      type: 'category',
      data: data.by_year.map((y) => `${y.year}年`),
      axisLabel: { color: '#cbd5e1' }
    },
    yAxis: {
      type: 'value',
      axisLabel: { color: '#94a3b8' },
      splitLine: { lineStyle: { color: 'rgba(148,163,184,0.15)' } }
    },
    series: [
      { name: '国际会议数', type: 'bar', data: data.by_year.map((y) => y.conferences), itemStyle: { color: '#38bdf8' } },
      { name: '成果文件数', type: 'line', smooth: true, data: data.by_year.map((y) => y.docs), itemStyle: { color: '#f5b942' } },
      { name: '落实行动数', type: 'line', smooth: true, data: data.by_year.map((y) => y.actions), itemStyle: { color: '#34d399' } }
    ]
  })
  charts.push(yearChart)
}

const loadData = async () => {
  await ensureWorldMap()
  const data = await http.get('/analytics/dashboard')
  Object.assign(kpi, data.kpi)
  await nextTick()
  renderCharts(data)
}

const onResize = () => charts.forEach((c) => c.resize())

onMounted(() => {
  loadData()
  window.addEventListener('resize', onResize)
})

onBeforeUnmount(() => {
  window.removeEventListener('resize', onResize)
  charts.forEach((c) => c.dispose())
})
</script>

<style scoped>
.dashboard-screen {
  min-height: 100vh;
  background: radial-gradient(circle at top right, #0e2a52 0%, #061326 60%);
  color: #f8fafc;
  padding: 18px 22px;
}

.screen-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 16px;
  padding-bottom: 12px;
  border-bottom: 1px solid rgba(56, 189, 248, 0.25);
}

.screen-header h1 {
  margin: 0;
  font-size: 22px;
  letter-spacing: 1px;
  background: linear-gradient(90deg, #ffffff, #7dd3fc);
  -webkit-background-clip: text;
  -webkit-text-fill-color: transparent;
}

.screen-header p {
  margin: 4px 0 0;
  font-size: 12px;
  color: #94a3b8;
}

.kpi-grid {
  display: grid;
  grid-template-columns: repeat(6, 1fr);
  gap: 12px;
  margin-bottom: 16px;
}

.kpi-card {
  background: rgba(13, 33, 61, 0.85);
  border: 1px solid rgba(56, 189, 248, 0.24);
  border-radius: 10px;
  padding: 14px 16px;
}

.risk-card {
  cursor: pointer;
}

.kpi-label {
  font-size: 12px;
  color: #94a3b8;
}

.kpi-val {
  margin-top: 6px;
  font-size: 24px;
  font-weight: 800;
}

.cyan { color: #38bdf8; }
.blue { color: #60a5fa; }
.gold { color: #f5b942; }
.white { color: #f8fafc; }
.green { color: #34d399; }
.dot-red { color: #f87171; }
.dot-yellow { color: #fbbf24; }
.dot-green { color: #34d399; }

.charts-main {
  display: grid;
  grid-template-columns: 2fr 1fr;
  gap: 14px;
  margin-bottom: 14px;
}

.side-panels {
  display: flex;
  flex-direction: column;
  gap: 14px;
}

.panel {
  background: rgba(13, 33, 61, 0.82);
  border: 1px solid rgba(56, 189, 248, 0.24);
  border-radius: 10px;
  padding: 12px 14px;
}

.panel-title {
  font-size: 14px;
  font-weight: 600;
  color: #7dd3fc;
  margin-bottom: 8px;
}

.map-box { height: 420px; }
.small-box { height: 190px; }
.trend-box { height: 220px; }
</style>
