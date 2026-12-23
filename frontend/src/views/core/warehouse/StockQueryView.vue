<script setup lang="ts">
import { apiJson, isQueuedResult, submitJson } from '../../../utils/request'
import { usePageState } from '../../../composables/usePageState'
import { confirmDanger } from '../../../composables/useDangerAction'
import { useLayout } from '../../../composables/useLayout'
import { onMounted, ref } from 'vue'
import AppState from '../../../components/AppState.vue'

const { state: pageState, error: pageError, run: runPage } = usePageState()
const API = '/api/v1/warehouse'
const { isPC } = useLayout()

interface StockRow {
  batch_id: number; material_code: string; material_name: string; lot_no: string
  qty: number; cost_price: number; location_code: string; warehouse_id: number | null
}
interface LogRow { id: number; material_name: string; change_type: string; qty: number; created_at: string | null }
interface Count {
  id: number; code: string; status: string; warehouse_name: string
  items: Array<{ id: number; material_id: number; book_qty: number; actual_qty: number; diff_qty: number }>
}
interface Transfer { id: number; code: string; qty: number; status: string; created_at: string | null }

const stock = ref<StockRow[]>([])
const logs = ref<LogRow[]>([])
const counts = ref<Count[]>([])
const transfers = ref<Transfer[]>([])
const materials = ref<Array<{ id: number; code: string; name: string }>>([])
const warehouses = ref<Array<{ id: number; name: string }>>([])
const locations = ref<Array<{ id: number; code: string; warehouse_id: number }>>([])
const filter = ref({ material_id: 0, warehouse_id: 0, location_id: 0 })
const countForm = ref({ warehouse_id: 0 })
const recordForm = ref({ material_id: 0, actual_qty: 0, location_code: '' })
const transferForm = ref({ material_id: 0, from_location_code: '', to_location_code: '', qty: 1 })

async function fetchAll() {
  await runPage(async () => {
    const [materialData, warehouseData, locationData, stockData, logData, countData, transferData] = await Promise.all([
      apiJson<{ items: typeof materials.value }>('/api/v1/inventory/materials?page=1&page_size=100', { silent: true }),
      apiJson<{ items: typeof warehouses.value }>(`${API}/warehouses`, { silent: true }),
      apiJson<{ items: typeof locations.value }>(`${API}/locations`, { silent: true }),
      apiJson<{ items: StockRow[] }>(`${API}/stock`, { silent: true }),
      apiJson<{ items: LogRow[] }>(`${API}/stock-logs?page=1&page_size=50`, { silent: true }),
      apiJson<{ items: Count[] }>(`${API}/stock-counts?page=1&page_size=50`, { silent: true }),
      apiJson<{ items: Transfer[] }>(`${API}/stock-transfers`, { silent: true }),
    ])
    materials.value = materialData.items || []
    warehouses.value = warehouseData.items || []
    locations.value = locationData.items || []
    stock.value = stockData.items || []
    logs.value = logData.items || []
    counts.value = countData.items || []
    transfers.value = transferData.items || []
    if (!countForm.value.warehouse_id && warehouses.value.length) countForm.value.warehouse_id = warehouses.value[0].id
    if (!recordForm.value.material_id && materials.value.length) recordForm.value.material_id = materials.value[0].id
    if (!transferForm.value.material_id && materials.value.length) transferForm.value.material_id = materials.value[0].id
    return stockData
  }, { isEmpty: data => !data?.items?.length })
}

async function queryStock() {
  const params = new URLSearchParams()
  if (filter.value.material_id) params.set('material_id', String(filter.value.material_id))
  if (filter.value.warehouse_id) params.set('warehouse_id', String(filter.value.warehouse_id))
  if (filter.value.location_id) params.set('location_id', String(filter.value.location_id))
  const data = await apiJson<{ items: StockRow[] }>(`${API}/stock?${params}`, { silent: true })
  stock.value = data.items || []
}

async function createCount() {
  const data = await submitJson(`${API}/stock-counts`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(countForm.value),
    successMessage: '盘点单已创建',
  })
  if (isQueuedResult(data) || !data) return
  await fetchAll()
}

async function recordCount(count: Count) {
  if (!recordForm.value.material_id) return
  const data = await submitJson(`${API}/stock-counts/${count.id}/record`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(recordForm.value),
    successMessage: '实盘已录入',
  })
  if (isQueuedResult(data) || !data) return
  await fetchAll()
}

async function finishCount(count: Count) {
  if (!await confirmDanger({ level: 'medium', title: '完成盘点', message: `盘点单 ${count.code} 完成后将按实盘数调整库存，确认执行？` })) return
  const data = await submitJson(`${API}/stock-counts/${count.id}/finish`, {
    method: 'POST', successMessage: '盘点已完成',
  })
  if (isQueuedResult(data) || !data) return
  await fetchAll()
}

async function transfer() {
  const data = await submitJson(`${API}/stock-transfers`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(transferForm.value),
    successMessage: '调拨完成',
  })
  if (isQueuedResult(data) || !data) return
  await fetchAll()
}

onMounted(fetchAll)
</script>

<template>
  <div class="page">
    <van-nav-bar title="库存与盘点" fixed placeholder />
    <AppState :state="pageState" :error="pageError" empty-text="暂无库存数据" @retry="fetchAll">
    <h4>实时库存</h4>
    <div class="inline">
      <select v-model.number="filter.material_id" class="select">
        <option :value="0">全部物料</option>
        <option v-for="item in materials" :key="item.id" :value="item.id">{{ item.code }}</option>
      </select>
      <select v-model.number="filter.warehouse_id" class="select">
        <option :value="0">全部仓库</option>
        <option v-for="item in warehouses" :key="item.id" :value="item.id">{{ item.name }}</option>
      </select>
      <van-button size="mini" @click="queryStock">查询</van-button>
    </div>
    <div v-if="isPC" class="pc-table-wrap">
      <table class="pc-table">
        <thead>
          <tr>
            <th style="width:15%">物料编码</th>
            <th>物料名称</th>
            <th style="width:14%">批次</th>
            <th style="width:12%">库位</th>
            <th style="width:110px" class="pc-num">数量</th>
            <th style="width:110px" class="pc-num">成本</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="item in stock" :key="item.batch_id">
            <td class="ellipsis">{{ item.material_code }}</td>
            <td class="ellipsis">{{ item.material_name }}</td>
            <td class="ellipsis">{{ item.lot_no }}</td>
            <td class="ellipsis">{{ item.location_code || '未分配' }}</td>
            <td class="pc-num">{{ item.qty }}</td>
            <td class="pc-num">{{ item.cost_price }}</td>
          </tr>
          <tr v-if="stock.length === 0"><td colspan="6" class="pc-empty">暂无库存</td></tr>
        </tbody>
      </table>
    </div>
    <div v-else>
      <van-cell
        v-for="item in stock"
        :key="item.batch_id"
        :title="`${item.material_code} · ${item.lot_no}`"
        :label="`库位 ${item.location_code || '未分配'} · 成本 ${item.cost_price}`"
        :value="`${item.qty}`"
      />
    </div>

    <h4>库存流水</h4>
    <div v-if="isPC" class="pc-table-wrap">
      <table class="pc-table">
        <thead>
          <tr>
            <th>物料</th>
            <th style="width:14%">变更类型</th>
            <th style="width:110px" class="pc-num">数量</th>
            <th style="width:160px">时间</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="item in logs" :key="item.id">
            <td class="ellipsis">{{ item.material_name }}</td>
            <td>{{ item.change_type }}</td>
            <td class="pc-num">{{ item.qty }}</td>
            <td class="ellipsis">{{ item.created_at || '' }}</td>
          </tr>
          <tr v-if="logs.length === 0"><td colspan="4" class="pc-empty">暂无库存流水</td></tr>
        </tbody>
      </table>
    </div>
    <div v-else>
      <van-cell
        v-for="item in logs"
        :key="item.id"
        :title="`${item.material_name} · ${item.change_type}`"
        :value="`${item.qty}`"
        :label="item.created_at || ''"
      />
    </div>

    <h4>盘点</h4>
    <div class="inline">
      <select v-model.number="countForm.warehouse_id" class="select">
        <option v-for="item in warehouses" :key="item.id" :value="item.id">{{ item.name }}</option>
      </select>
      <van-button size="mini" type="primary" @click="createCount">新建盘点</van-button>
    </div>
    <div v-if="isPC">
      <div v-for="count in counts" :key="count.id" class="card">
        <p>{{ count.code }} · {{ count.status }} · {{ count.warehouse_name }}</p>
        <div class="pc-table-wrap">
          <table class="pc-table">
            <thead>
              <tr>
                <th style="width:110px">物料</th>
                <th style="width:110px" class="pc-num">账面</th>
                <th style="width:110px" class="pc-num">实盘</th>
                <th style="width:110px" class="pc-num">差异</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="item in count.items" :key="item.id">
                <td>{{ item.material_id }}</td>
                <td class="pc-num">{{ item.book_qty }}</td>
                <td class="pc-num">{{ item.actual_qty }}</td>
                <td class="pc-num">{{ item.diff_qty }}</td>
              </tr>
              <tr v-if="count.items.length === 0"><td colspan="4" class="pc-empty">暂无盘点明细</td></tr>
            </tbody>
          </table>
        </div>
        <div class="inline">
          <select v-model.number="recordForm.material_id" class="pc-input select">
            <option v-for="item in materials" :key="item.id" :value="item.id">{{ item.code }}</option>
          </select>
          <input v-model.number="recordForm.actual_qty" class="pc-input input" type="number" min="0" placeholder="实盘数量" />
          <select v-model="recordForm.location_code" class="pc-input select">
            <option value="">未指定库位</option>
            <option v-for="item in locations" :key="item.id" :value="item.code">{{ item.code }}</option>
          </select>
          <van-button size="mini" @click="recordCount(count)">录入实盘</van-button>
          <van-button v-if="count.status !== '已完成'" size="mini" type="primary" @click="finishCount(count)">完成盘点</van-button>
        </div>
      </div>
    </div>
    <div v-else>
      <div v-for="count in counts" :key="count.id" class="card">
        <p>{{ count.code }} · {{ count.status }} · {{ count.warehouse_name }}</p>
        <p v-for="item in count.items" :key="item.id" class="hint">
          物料 {{ item.material_id }}：账 {{ item.book_qty }} / 实 {{ item.actual_qty }} / 差 {{ item.diff_qty }}
        </p>
        <div class="inline">
          <select v-model.number="recordForm.material_id" class="select">
            <option v-for="item in materials" :key="item.id" :value="item.id">{{ item.code }}</option>
          </select>
          <input v-model.number="recordForm.actual_qty" class="input" type="number" min="0" placeholder="实盘数量" />
          <select v-model="recordForm.location_code" class="select">
            <option value="">未指定库位</option>
            <option v-for="item in locations" :key="item.id" :value="item.code">{{ item.code }}</option>
          </select>
        </div>
        <div class="actions">
          <van-button size="mini" @click="recordCount(count)">录入实盘</van-button>
          <van-button v-if="count.status !== '已完成'" size="mini" type="primary" @click="finishCount(count)">完成盘点</van-button>
        </div>
      </div>
    </div>

    <h4>库位调拨</h4>
    <select v-model.number="transferForm.material_id" class="select">
      <option v-for="item in materials" :key="item.id" :value="item.id">{{ item.code }} {{ item.name }}</option>
    </select>
    <div class="inline">
      <select v-model="transferForm.from_location_code" class="select">
        <option value="">来源库位</option>
        <option v-for="item in locations" :key="item.id" :value="item.code">{{ item.code }}</option>
      </select>
      <select v-model="transferForm.to_location_code" class="select">
        <option value="">目标库位</option>
        <option v-for="item in locations" :key="item.id" :value="item.code">{{ item.code }}</option>
      </select>
      <input v-model.number="transferForm.qty" class="input" type="number" min="1" placeholder="数量" />
    </div>
    <van-button size="small" type="primary" @click="transfer">调拨</van-button>
    <div v-if="isPC" class="pc-table-wrap">
      <table class="pc-table">
        <thead>
          <tr>
            <th style="width:20%">调拨单号</th>
            <th style="width:110px" class="pc-num">数量</th>
            <th style="width:110px">状态</th>
            <th>创建时间</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="item in transfers" :key="item.id">
            <td class="ellipsis">{{ item.code }}</td>
            <td class="pc-num">{{ item.qty }}</td>
            <td>{{ item.status }}</td>
            <td class="ellipsis">{{ item.created_at || '' }}</td>
          </tr>
          <tr v-if="transfers.length === 0"><td colspan="4" class="pc-empty">暂无调拨记录</td></tr>
        </tbody>
      </table>
    </div>
    <div v-else>
      <van-cell v-for="item in transfers" :key="item.id" :title="item.code" :label="item.created_at || ''" :value="`${item.qty} · ${item.status}`" />
    </div>
    </AppState>
  </div>
</template>

<style scoped>
.page { padding: 12px 12px 40px; }
.inline { display: flex; gap: 6px; align-items: center; margin: 8px 0; }
.select { flex: 1; min-width: 0; padding: 8px; border: 1px solid #dcdee0; border-radius: 4px; }
.input { flex: 1; min-width: 0; padding: 8px; border: 1px solid #dcdee0; border-radius: 4px; }
.card { background: #fff; padding: 10px; border-radius: 6px; margin: 8px 0; }
.actions { display: flex; gap: 8px; margin-top: 8px; }
.hint { color: #969799; font-size: 12px; }
.pc-input { padding: 6px 8px; border: 1px solid #dcdee0; border-radius: 4px; font-size: 13px; }
.pc-empty { text-align: center; color: #969799; padding: 24px 0; }
</style>
