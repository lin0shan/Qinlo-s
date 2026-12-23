<script setup lang="ts">
import { apiJson } from '../../../utils/request'
import { usePageState } from '../../../composables/usePageState'
import { ref, onMounted, onUnmounted, nextTick } from 'vue'
import { useRouter } from 'vue-router'
import * as echarts from 'echarts'
import AppState from '../../../components/AppState.vue'

const API = '/api/v1/inventory'
const { state: pageState, error: pageError, run: runPage } = usePageState()

interface CostReport {
  months: string[]
  material_costs: number[]
  labor_costs: number[]
  total_costs: number[]
  profits: number[]
}

const report = ref<CostReport>({
  months: [], material_costs: [], labor_costs: [], total_costs: [], profits: [],
})

const chartRef = ref<HTMLElement | null>(null)
let chartInstance: echarts.ECharts | null = null

async function fetchReport() {
  await runPage(async () => {
    const data = await apiJson<CostReport>(`${API}/cost-report?months=6`, { silent: true })
    report.value = data as CostReport
    await nextTick()
    renderChart()
    return data
  }, { isEmpty: data => !data?.months?.length })
}

function renderChart() {
  if (!chartRef.value || report.value.months.length === 0) return

  if (!chartInstance) {
    chartInstance = echarts.init(chartRef.value)
  }

  chartInstance.setOption({
    title: { text: '成本趋势（近6月）', left: 'center', textStyle: { fontSize: 14 } },
    tooltip: { trigger: 'axis' },
    legend: { data: ['材料成本', '工时成本', '总成本', '利润'], bottom: 0 },
    grid: { left: '8%', right: '8%', bottom: '15%', top: '15%' },
    xAxis: { type: 'category', data: report.value.months },
    yAxis: { type: 'value', name: '元' },
    series: [
      { name: '材料成本', type: 'line', smooth: true, data: report.value.material_costs, itemStyle: { color: '#1989fa' } },
      { name: '工时成本', type: 'line', smooth: true, data: report.value.labor_costs, itemStyle: { color: '#ff976a' } },
      { name: '总成本', type: 'line', smooth: true, data: report.value.total_costs, itemStyle: { color: '#ee0a24' } },
      { name: '利润', type: 'line', smooth: true, data: report.value.profits, itemStyle: { color: '#07c160' } },
    ],
  })
}

function onResize() {
  chartInstance?.resize()
}

const router = useRouter()

function goSub(name: string) {
  router.push({ name })
}

onMounted(async () => {
  await fetchReport()
  window.addEventListener('resize', onResize)
})

onUnmounted(() => {
  window.removeEventListener('resize', onResize)
  chartInstance?.dispose()
  chartInstance = null
})
</script>

<template>
  <div class="page">
    <van-nav-bar title="成本看板" fixed placeholder left-arrow @click-left="goSub('Inventory')" />
    <!-- 进销存子页面快捷导航 -->
    <div class="sub-nav">
      <van-button size="small" plain type="primary" icon="home-o" @click="goSub('Inventory')">进销存</van-button>
      <van-button size="small" plain type="primary" icon="orders-o" @click="goSub('Purchases')">采购管理</van-button>
      <van-button size="small" plain type="primary" icon="balance-o" @click="goSub('Invoices')">发票核对</van-button>
      <van-button size="small" plain type="primary" icon="exchange" @click="goSub('InventoryLogs')">库存流水</van-button>
    </div>

    <AppState :state="pageState" :error="pageError" @retry="fetchReport">
      <!-- 成本趋势图 -->
      <div class="chart-container" ref="chartRef"></div>

      <!-- 汇总卡片 -->
      <div class="summary-cards">
        <div class="summary-card">
          <div class="summary-label">材料成本（累计）</div>
          <div class="summary-value material">{{ report.material_costs.reduce((a, b) => a + b, 0).toFixed(2) }}</div>
        </div>
        <div class="summary-card">
          <div class="summary-label">工时成本（累计）</div>
          <div class="summary-value labor">{{ report.labor_costs.reduce((a, b) => a + b, 0).toFixed(2) }}</div>
        </div>
        <div class="summary-card">
          <div class="summary-label">总成本（累计）</div>
          <div class="summary-value total">{{ report.total_costs.reduce((a, b) => a + b, 0).toFixed(2) }}</div>
        </div>
        <div class="summary-card">
          <div class="summary-label">利润（累计）</div>
          <div class="summary-value profit">{{ report.profits.reduce((a, b) => a + b, 0).toFixed(2) }}</div>
        </div>
      </div>

      <!-- 月度明细表 -->
      <div class="month-detail">
        <div class="section-title">月度明细</div>
        <div class="pc-table-wrap">
          <table class="pc-table">
            <thead>
              <tr>
                <th style="width:20%">月份</th>
                <th style="width:20%" class="pc-num">材料成本</th>
                <th style="width:20%" class="pc-num">工时成本</th>
                <th style="width:20%" class="pc-num">总成本</th>
                <th style="width:20%" class="pc-num">利润</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="(m, idx) in report.months" :key="m">
                <td>{{ m }}</td>
                <td class="pc-num">{{ report.material_costs[idx].toFixed(2) }}</td>
                <td class="pc-num">{{ report.labor_costs[idx].toFixed(2) }}</td>
                <td class="pc-num">{{ report.total_costs[idx].toFixed(2) }}</td>
                <td class="pc-num" :class="{ 'profit-warn': report.profits[idx] < 0 }">
                  {{ report.profits[idx].toFixed(2) }}
                </td>
              </tr>
            </tbody>
          </table>
        </div>
      </div>
    </AppState>
  </div>
</template>

<style scoped>
.sub-nav { display: flex; gap: 6px; padding: 8px 16px 0; flex-wrap: wrap; }
.chart-container { width: 100%; height: 320px; background: #fff; margin-bottom: 12px; }
.summary-cards { display: grid; grid-template-columns: repeat(2, 1fr); gap: 8px; padding: 0 16px; }
.summary-card { background: #fff; border-radius: 8px; padding: 12px; text-align: center; }
.summary-label { font-size: 12px; color: var(--color-text-3); margin-bottom: 4px; }
.summary-value { font-size: 18px; font-weight: 700; font-variant-numeric: tabular-nums; }
.summary-value.material { color: var(--color-primary); }
.summary-value.labor { color: #d96b28; }
.summary-value.total { color: var(--color-danger); }
.summary-value.profit { color: #059348; }
.month-detail { padding: 16px; }
.section-title { font-weight: 600; font-size: 14px; margin-bottom: 8px; }
.profit-warn { color: var(--color-danger); }

.pc-layout .summary-cards { grid-template-columns: repeat(4, 1fr); gap: 12px; padding: 0; }
.pc-layout .chart-container { height: 400px; border-radius: var(--radius-md); }
.pc-layout .month-detail { padding: 16px 0 0; }
</style>
