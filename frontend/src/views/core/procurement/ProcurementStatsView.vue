<script setup lang="ts">
import { apiJson } from '../../../utils/request'
import { usePageState } from '../../../composables/usePageState'
import { useLayout } from '../../../composables/useLayout'
import { onMounted, ref } from 'vue'
import AppState from '../../../components/AppState.vue'

const { isPC } = useLayout()
const { state: pageState, error: pageError, run: runPage } = usePageState()

interface Stats {
  request_total: number; request_approved: number; plan_total: number; order_total: number
  request_to_plan_rate: number; plan_to_order_rate: number
  delivered_total: number; on_time_total: number; on_time_rate: number
  warning_count: number; reminder_count: number; change_request_count: number
  workload: Record<string, number>
}
const stats = ref<Stats | null>(null)

async function fetchStats() {
  await runPage(async () => {
    const data = await apiJson<Stats>('/api/v1/procurement/stats/procurement', { silent: true })
    stats.value = data
    return data
  })
}

const workloadLabels: Record<string, string> = {
  purchase_request: '请购单',
  purchase_plan: '计划单',
  purchase_order: '采购订单',
  reminder: '催货记录',
  change_request: '变更请求',
}

onMounted(fetchStats)
</script>

<template>
  <div class="page">
    <van-nav-bar title="采购统计" fixed placeholder />
    <div class="toolbar">
      <van-button size="small" @click="fetchStats">刷新</van-button>
    </div>
    <AppState :state="pageState" :error="pageError" @retry="fetchStats">
    <div v-if="stats" class="grid">
      <div class="card"><span>请购单</span><strong>{{ stats.request_total }}</strong></div>
      <div class="card"><span>已批准</span><strong>{{ stats.request_approved }}</strong></div>
      <div class="card"><span>计划单</span><strong>{{ stats.plan_total }}</strong></div>
      <div class="card"><span>采购订单</span><strong>{{ stats.order_total }}</strong></div>
      <div class="card"><span>请购转计划</span><strong>{{ stats.request_to_plan_rate }}%</strong></div>
      <div class="card"><span>计划转订单</span><strong>{{ stats.plan_to_order_rate }}%</strong></div>
      <div class="card"><span>及时率</span><strong>{{ stats.on_time_rate }}%</strong></div>
      <div class="card"><span>逾期/临期</span><strong>{{ stats.warning_count }}</strong></div>
      <div class="card"><span>催货记录</span><strong>{{ stats.reminder_count }}</strong></div>
      <div class="card"><span>变更请求</span><strong>{{ stats.change_request_count }}</strong></div>
    </div>
    <div v-if="stats" class="workload">
      <h4>工作量统计</h4>
      <!-- PC 端工作量统计：固定列宽表格 -->
      <div v-if="isPC" class="pc-table-wrap">
        <table class="pc-table">
          <thead>
            <tr>
              <th>统计项</th>
              <th style="width:130px" class="pc-num">数量</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="(value, key) in stats.workload" :key="key">
              <td class="ellipsis">{{ workloadLabels[key] || key }}</td>
              <td class="pc-num">{{ value }}</td>
            </tr>
          </tbody>
        </table>
      </div>
      <div v-else>
        <van-cell
          v-for="(value, key) in stats.workload"
          :key="key"
          :title="workloadLabels[key] || key"
          :value="`${value}`"
        />
      </div>
    </div>
    </AppState>
  </div>
</template>

<style scoped>
.page { padding: 12px; }
.toolbar { display: flex; justify-content: flex-end; margin-bottom: 10px; }
.grid { display: grid; grid-template-columns: repeat(2, 1fr); gap: 8px; }
.card { background: #fff; padding: 16px; border-radius: 8px; display: flex; flex-direction: column; gap: 8px; }
.card span { color: #969799; font-size: 12px; }
.card strong { font-size: 22px; }
.workload { margin-top: 16px; }
/* PC 端增大卡片列数并限制表格宽度，避免宽屏留白失衡 */
@media (min-width: 1280px) {
  .grid { grid-template-columns: repeat(5, 1fr); gap: 12px; }
  .workload { margin-top: 20px; max-width: 720px; }
}
</style>
