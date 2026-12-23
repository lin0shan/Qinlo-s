<script setup lang="ts">
import { apiJson } from '../../../utils/request'
import { usePageState } from '../../../composables/usePageState'
import { ref, onMounted, onUnmounted, nextTick } from 'vue'
import * as echarts from 'echarts'
import AppState from '../../../components/AppState.vue'

const API = '/api/v1/quote'
const { state: pageState, error: pageError, run: runPage } = usePageState()

interface StatusDist { name: string; value: number }
interface MonthTrend { period: string; count: number; total_amount: number }

interface ReportData {
  total: number; confirmed: number; win_rate: number; avg_amount: number
  status_distribution: StatusDist[]
  monthly_trend: MonthTrend[]
}

const report = ref<ReportData | null>(null)
const statusChart = ref<HTMLElement | null>(null)
const trendChart = ref<HTMLElement | null>(null)
let statusChartInstance: echarts.ECharts | null = null
let trendChartInstance: echarts.ECharts | null = null

async function fetchReport() {
  await runPage(async () => {
    const data = await apiJson<ReportData>(`${API}/report/overview`, { silent: true })
    report.value = data as ReportData
    await nextTick()
    renderCharts()
    return data
  }, { isEmpty: data => !data?.monthly_trend?.length && !data?.status_distribution?.length })
}

function renderCharts() {
  if (!report.value) return

  if (statusChart.value) {
    if (!statusChartInstance) statusChartInstance = echarts.init(statusChart.value)
    statusChartInstance.setOption({
      tooltip: { trigger: 'item' },
      legend: { bottom: '0%' },
      series: [{
        type: 'pie',
        radius: ['40%', '70%'],
        avoidLabelOverlap: false,
        itemStyle: { borderRadius: 6, borderColor: '#fff', borderWidth: 2 },
        label: { show: true, formatter: '{b}\n{d}%' },
        data: report.value.status_distribution.map(d => ({
          ...d,
          itemStyle: {
            color: {
              '草稿': '#999', '已发送': '#1989fa', '已确认': '#07c160',
              '已拒绝': '#ee0a24', '已转化': '#ff976a',
            }[d.name] || '#999',
          },
        })),
      }],
    })
  }

  if (trendChart.value) {
    if (!trendChartInstance) trendChartInstance = echarts.init(trendChart.value)
    trendChartInstance.setOption({
      tooltip: { trigger: 'axis' },
      legend: { data: ['报价数量', '报价总额'], bottom: '0%' },
      grid: { left: '3%', right: '4%', bottom: '10%', containLabel: true },
      xAxis: { type: 'category', data: report.value.monthly_trend.map(m => m.period) },
      yAxis: [{ type: 'value', name: '数量' }, { type: 'value', name: '金额' }],
      series: [
        {
          name: '报价数量', type: 'bar', data: report.value.monthly_trend.map(m => m.count),
          itemStyle: { color: '#1989fa', borderRadius: [4, 4, 0, 0] },
        },
        {
          name: '报价总额', type: 'line', yAxisIndex: 1,
          data: report.value.monthly_trend.map(m => m.total_amount),
          lineStyle: { color: '#07c160' }, itemStyle: { color: '#07c160' },
        },
      ],
    })
  }
}

function onResize() {
  statusChartInstance?.resize()
  trendChartInstance?.resize()
}

onMounted(() => {
  fetchReport()
  window.addEventListener('resize', onResize)
})

onUnmounted(() => {
  window.removeEventListener('resize', onResize)
  statusChartInstance?.dispose()
  trendChartInstance?.dispose()
  statusChartInstance = null
  trendChartInstance = null
})
</script>

<template>
  <div class="page">
    <van-nav-bar title="报价分析" fixed placeholder />

    <AppState :state="pageState" :error="pageError" @retry="fetchReport">
      <div v-if="report" class="report-content">
        <!-- 概览卡片 -->
        <div class="overview-cards">
          <div class="ov-card">
            <span class="ov-value">{{ report.total }}</span>
            <span class="ov-label">总报价</span>
          </div>
          <div class="ov-card">
            <span class="ov-value success">{{ report.win_rate }}%</span>
            <span class="ov-label">成交率</span>
          </div>
          <div class="ov-card">
            <span class="ov-value">{{ report.avg_amount }}</span>
            <span class="ov-label">平均报价</span>
          </div>
          <div class="ov-card">
            <span class="ov-value warning">{{ report.confirmed }}</span>
            <span class="ov-label">已成交</span>
          </div>
        </div>

        <!-- 图表区：PC 并排 / 移动端上下 -->
        <div class="charts-grid">
          <div class="chart-panel">
            <div class="chart-title">报价状态分布</div>
            <div ref="statusChart" class="chart-box"></div>
          </div>
          <div class="chart-panel">
            <div class="chart-title">报价月度趋势</div>
            <div ref="trendChart" class="chart-box"></div>
          </div>
        </div>
      </div>
    </AppState>
  </div>
</template>

<style scoped>
.report-content { padding: 16px; }
.overview-cards { display: grid; grid-template-columns: 1fr 1fr; gap: 10px; margin-bottom: 20px; }
.ov-card {
  background: #fff; border-radius: 8px; padding: 16px; text-align: center;
  box-shadow: var(--shadow-card);
}
.ov-value { display: block; font-size: 24px; font-weight: 700; color: var(--color-primary); }
.ov-value.success { color: #059348; }
.ov-value.warning { color: #d96b28; }
.ov-label { font-size: 12px; color: var(--color-text-3); margin-top: 4px; }
.chart-title {
  font-weight: 600; font-size: 15px; margin: 16px 0 8px; padding-left: 4px;
  border-left: 3px solid var(--color-primary);
}
.chart-panel { background: #fff; border-radius: var(--radius-md); margin-bottom: 12px; }
.chart-box { width: 100%; height: 280px; }

.pc-layout .report-content { padding: 0; }
.pc-layout .overview-cards { grid-template-columns: repeat(4, 1fr); }
.pc-layout .charts-grid { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 16px; }
.pc-layout .chart-panel { margin-bottom: 0; }
.pc-layout .chart-box { height: 340px; }
</style>
