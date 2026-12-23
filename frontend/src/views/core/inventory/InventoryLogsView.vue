<script setup lang="ts">
import { apiJson } from '../../../utils/request'
import { usePageState } from '../../../composables/usePageState'

type TagType = 'default' | 'primary' | 'success' | 'warning' | 'danger'
import { ref, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import { useLayout } from '../../../composables/useLayout'
import AppState from '../../../components/AppState.vue'

const { state: pageState, error: pageError, run: runPage } = usePageState()
const API = '/api/v1/inventory'

interface InventoryLog {
  id: number; material_id: number; material_name: string
  batch_id: number | null; lot_no: string; change_type: string
  qty: number; ref_type: string; ref_id: number; created_at: string | null
}

const logs = ref<InventoryLog[]>([])
const total = ref(0)
const page = ref(1)
const loading = ref(false)
const refreshing = ref(false)

/* 筛选 */
const filterMaterialId = ref<number | null>(null)
const filterChangeType = ref<string>('')
const changeTypes = ['采购入库', '领料出库', '销售出库', '盘盈', '盘亏']

/* 材料选项 */
interface Material { id: number; code: string; name: string }
const materials = ref<Material[]>([])

function logParams(): string {
  const params = new URLSearchParams({ page: String(page.value), page_size: '50' })
  if (filterMaterialId.value) params.set('material_id', String(filterMaterialId.value))
  if (filterChangeType.value) params.set('change_type', filterChangeType.value)
  return params.toString()
}

async function fetchLogs(showRefresh = false) {
  if (showRefresh) refreshing.value = true
  await runPage(async () => {
    const data = await apiJson<{ items: InventoryLog[]; total: number }>(`${API}/inventory-logs?${logParams()}`, { silent: true })
    logs.value = data.items || []
    total.value = data.total || 0
    return data
  }, { isEmpty: data => !data?.items?.length })
  refreshing.value = false
}

async function onLoad() {
  if (loading.value || logs.value.length >= total.value) return
  page.value++
  loading.value = true
  const data = await apiJson<{ items: InventoryLog[]; total: number }>(`${API}/inventory-logs?${logParams()}`, { silent: true })
  logs.value = [...logs.value, ...(data.items || [])]
  total.value = data.total || 0
  loading.value = false
}

function onRefresh() { page.value = 1; fetchLogs(true) }
function onFilter() { page.value = 1; fetchLogs() }

function qtyColor(qty: number): string {
  return qty > 0 ? '#07c160' : '#ee0a24'
}

function changeTypeTag(type: string): TagType {
  if (type.includes('入库') || type.includes('盘盈')) return 'success'
  if (type.includes('出库') || type.includes('盘亏')) return 'danger'
  return 'primary'
}

const { isPC } = useLayout()
const router = useRouter()

function goSub(name: string) {
  router.push({ name })
}

onMounted(async () => {
  /* 加载材料列表用于筛选 */
  const data = await apiJson<{ items: Material[] }>(`${API}/materials?page=1&page_size=200`, { silent: true })
  materials.value = data.items || []
  fetchLogs()
})
</script>

<template>
  <div class="page">
    <van-nav-bar title="库存流水" fixed placeholder left-arrow @click-left="goSub('Inventory')" />
    <!-- 进销存子页面快捷导航 -->
    <div class="sub-nav">
      <van-button size="small" plain type="primary" icon="home-o" @click="goSub('Inventory')">进销存</van-button>
      <van-button size="small" plain type="primary" icon="orders-o" @click="goSub('Purchases')">采购管理</van-button>
      <van-button size="small" plain type="primary" icon="balance-o" @click="goSub('Invoices')">发票核对</van-button>
      <van-button size="small" plain type="primary" icon="chart-trending-o" @click="goSub('CostReport')">成本看板</van-button>
    </div>

    <!-- 筛选栏 -->
    <div class="filter-bar">
      <select v-model="filterMaterialId" class="filter-select" @change="onFilter">
        <option :value="null">全部材料</option>
        <option v-for="m in materials" :key="m.id" :value="m.id">{{ m.code }} | {{ m.name }}</option>
      </select>
      <select v-model="filterChangeType" class="filter-select" @change="onFilter">
        <option value="">全部类型</option>
        <option v-for="t in changeTypes" :key="t" :value="t">{{ t }}</option>
      </select>
    </div>

    <AppState :state="pageState" :error="pageError" empty-text="暂无库存流水" @retry="fetchLogs">
    <van-pull-refresh v-model="refreshing" @refresh="onRefresh" success-text="刷新成功">
      <van-list v-model:loading="loading" :finished="logs.length >= total" finished-text="没有更多了" @load="onLoad">

        <!-- PC 表格视图 -->
        <div v-if="isPC" class="data-table-wrap">
          <table class="data-table">
            <thead>
              <tr>
                <th style="width:4%">#</th>
                <th>材料</th>
                <th style="width:12%">批次号</th>
                <th style="width:10%">类型</th>
                <th style="width:8%">数量</th>
                <th style="width:12%">关联单据</th>
                <th style="width:15%">时间</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="(l, idx) in logs" :key="l.id">
                <td>{{ idx + 1 }}</td>
                <td>{{ l.material_name }}</td>
                <td>{{ l.lot_no || '-' }}</td>
                <td><van-tag :type="changeTypeTag(l.change_type)" size="medium">{{ l.change_type }}</van-tag></td>
                <td :style="{ color: qtyColor(l.qty) }" class="num-cell">{{ l.qty > 0 ? '+' : '' }}{{ l.qty }}</td>
                <td>{{ l.ref_type }}#{{ l.ref_id }}</td>
                <td>{{ l.created_at?.substring(0, 16).replace('T', ' ') || '-' }}</td>
              </tr>
            </tbody>
          </table>
        </div>

        <!-- 移动端卡片视图 -->
        <template v-else>
        <van-card v-for="(l, idx) in logs" :key="l.id" :title="`${idx + 1}. ${l.material_name}`">
          <template #desc>
            <span style="color:#999;font-size:12px">批次: {{ l.lot_no || '-' }} | {{ l.ref_type }}#{{ l.ref_id }}</span>
          </template>
          <template #tags>
            <van-tag :type="changeTypeTag(l.change_type)">{{ l.change_type }}</van-tag>
          </template>
          <template #price>
            <span :style="{ color: qtyColor(l.qty), fontWeight: '700' }">{{ l.qty > 0 ? '+' : '' }}{{ l.qty }}</span>
          </template>
          <template #footer>
            <span style="font-size:11px;color:#999">{{ l.created_at?.substring(0, 16).replace('T', ' ') || '-' }}</span>
          </template>
        </van-card>
        </template>
      </van-list>
    </van-pull-refresh>
    </AppState>
  </div>
</template>

<style scoped>
/* 子导航 */
.sub-nav {
  display: flex; gap: 6px; padding: 8px 16px 0; flex-wrap: wrap;
}

.filter-bar {
  display: flex; gap: 8px; padding: 8px 16px; background: #fff; border-bottom: 1px solid #f0f0f0;
}
.filter-select {
  flex: 1; border: 1px solid #d8d8d8; padding: 6px 10px; border-radius: 4px; font-size: 13px; background: #fff;
}

.data-table-wrap { overflow-x: auto; }
.data-table {
  width: 100%; table-layout: fixed; border-collapse: collapse;
  font-size: 13px; background: #fff; border: 1px solid #d8d8d8; border-radius: 8px; overflow: hidden;
}
.data-table th {
  background: #f5f7fa; color: #555; font-weight: 600; padding: 10px 8px;
  text-align: left; white-space: nowrap; border: 1px solid #e0e0e0;
}
.data-table th:first-child { border-left: none; }
.data-table td { padding: 10px 8px; border: 1px solid #e9e9e9; vertical-align: middle; }
.data-table td:first-child { border-left: none; }
.data-table tbody tr:nth-child(even) { background: #fafbfc; }
.data-table tbody tr:hover { background: #edf4ff; }
.num-cell { text-align: right; font-variant-numeric: tabular-nums; }
</style>
