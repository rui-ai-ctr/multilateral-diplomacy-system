<template>
  <div class="diplomacy-page">
    <div class="page-header">
      <div>
        <h2>多边机制五维量化雷达对比</h2>
        <p class="subtitle">基于议题覆盖度、成果产出率、行动履约率、参与广度、风险可控度五大指标横向评估多边机制治理效能</p>
      </div>
    </div>

    <el-card shadow="never" style="margin-bottom: 14px">
      <div style="display: flex; align-items: center; gap: 12px; flex-wrap: wrap">
        <strong>选择对比机制（建议勾选 2–4 个）：</strong>
        <el-checkbox-group v-model="selectedCodes" @change="renderRadar">
          <el-checkbox-button v-for="m in mechanisms" :key="m.code" :value="m.code">
            {{ m.code }} · {{ m.name }}
          </el-checkbox-button>
        </el-checkbox-group>
      </div>
    </el-card>

    <el-row :gutter="16">
      <el-col :span="12">
        <el-card shadow="never">
          <template #header><strong>五维治理效能叠加雷达图</strong></template>
          <div ref="radarRef" style="height: 430px"></div>
        </el-card>
      </el-col>
      <el-col :span="12">
        <el-card shadow="never">
          <template #header><strong>多边机制量化指标明细表</strong></template>
          <el-table :data="mechanisms" stripe size="small">
            <el-table-column prop="code" label="机制" width="75" />
            <el-table-column prop="conference_count" label="会议" width="58" />
            <el-table-column label="议题覆盖" width="80">
              <template #default="{ row }">{{ row.scores.agenda_coverage }}</template>
            </el-table-column>
            <el-table-column label="成果产出" width="80">
              <template #default="{ row }">{{ row.scores.outcome_output }}</template>
            </el-table-column>
            <el-table-column label="行动履约" width="80">
              <template #default="{ row }">{{ row.scores.action_fulfillment }}</template>
            </el-table-column>
            <el-table-column label="参与广度" width="80">
              <template #default="{ row }">{{ row.scores.participation_breadth }}</template>
            </el-table-column>
            <el-table-column label="风险可控" width="80">
              <template #default="{ row }">{{ row.scores.risk_control }}</template>
            </el-table-column>
          </el-table>
        </el-card>
      </el-col>
    </el-row>
  </div>
</template>

<script setup>
import { nextTick, onBeforeUnmount, onMounted, ref } from 'vue'
import * as echarts from 'echarts'
import http from '@/api/http'

const radarRef = ref(null)
const dimensions = ref([])
const mechanisms = ref([])
const selectedCodes = ref(['G20', 'BRICS', 'COP', 'FOCAC'])
let chart = null

const renderRadar = () => {
  if (!radarRef.value) return
  if (!chart) chart = echarts.init(radarRef.value)
  const chosen = mechanisms.value.filter((m) => selectedCodes.value.includes(m.code))

  chart.setOption(
    {
      tooltip: { trigger: 'item' },
      legend: { bottom: 0, data: chosen.map((m) => `${m.code} ${m.name}`) },
      radar: {
        indicator: dimensions.value.map((d) => ({ name: d.name, max: d.max })),
        radius: '64%'
      },
      series: [
        {
          type: 'radar',
          areaStyle: { opacity: 0.18 },
          data: chosen.map((m) => ({
            name: `${m.code} ${m.name}`,
            value: m.radar_vector
          }))
        }
      ]
    },
    true
  )
}

onMounted(async () => {
  const res = await http.get('/analytics/mechanism-radar')
  dimensions.value = res.dimensions
  mechanisms.value = res.mechanisms
  await nextTick()
  renderRadar()
})

onBeforeUnmount(() => {
  if (chart) chart.dispose()
})
</script>
