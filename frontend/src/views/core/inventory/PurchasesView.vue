<script setup lang="ts">
import { apiJson, isQueuedResult, submitJson } from '../../../utils/request'
import { usePageState } from '../../../composables/usePageState'
import { confirmDanger } from '../../../composables/useDangerAction'

type TagType = 'default' | 'primary' | 'success' | 'warning' | 'danger'
import { ref, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import { showToast } from 'vant'
import { useLayout } from '../../../composables/useLayout'
import AppState from '../../../components/AppState.vue'

const { state: pageState, error: pageError, run: runPage } = usePageState()
const API = '/api/v1/inventory'

interface PurchaseItem {
  id: number; material_id: number; material_name: string
  lot_no: string; qty: number; unit_price: number; amount: number
}

interface PurchaseOrder {
  id: number; code: string; supplier_id: number | null; supplier_name: string
  total_amount: number; status: string; remark: string
  items: PurchaseItem[]; created_at: string | null
}

interface Material { id: number; code: string; name: string; unit: string }
interface Supplier { id: number; name: string }

const orders = ref<PurchaseOrder[]>([])
const total = ref(0)
const page = ref(1)
const loading = ref(false)
const refreshing = ref(false)

const showForm = ref(false)
const suppliers = ref<Supplier[]>([])
const materials = ref<Material[]>([])

/* 新建采购单表单 */
interface FormItem {
  material_id: number | null; lot_no: string; qty: number; unit_price: number
}
const form = ref({
  supplier_id: null as number | null,
  remark: '',
  items: [{ material_id: null, lot_no: '', qty: 1, unit_price: 0 }] as FormItem[],
})

async function fetchOrders(showRefresh = false) {
  if (showRefresh) refreshing.value = true
  await runPage(async () => {
    const params = new URLSearchParams({ page: String(page.value), page_size: '20' })
    const data = await apiJson<{ items: PurchaseOrder[]; total: number }>(`${API}/purchases?${params}`, { silent: true })
    orders.value = data.items || []
    total.value = data.total || 0
    return data
  }, { isEmpty: data => !data?.items?.length })
  refreshing.value = false
}

async function onLoad() {
  if (loading.value || orders.value.length >= total.value) return
  page.value++
  loading.value = true
  const params = new URLSearchParams({ page: String(page.value), page_size: '20' })
  const data = await apiJson<{ items: PurchaseOrder[]; total: number }>(`${API}/purchases?${params}`, { silent: true })
  orders.value = [...orders.value, ...(data.items || [])]
  total.value = data.total || 0
  loading.value = false
}

function onRefresh() { page.value = 1; fetchOrders(true) }

function addItem() {
  form.value.items.push({ material_id: null, lot_no: '', qty: 1, unit_price: 0 })
}

function removeItem(idx: number) {
  if (form.value.items.length <= 1) return
  form.value.items.splice(idx, 1)
}

function onMaterialChange(item: FormItem) {
  if (item.material_id) {
    const m = materials.value.find(x => x.id === item.material_id)
    if (m) item.unit_price = 0
  }
}

function formTotal(): number {
  return form.value.items.reduce((sum, i) => sum + i.qty * i.unit_price, 0)
}

async function openCreate() {
  form.value = {
    supplier_id: null,
    remark: '',
    items: [{ material_id: null, lot_no: '', qty: 1, unit_price: 0 }],
  }
  /* 加载供应商和材料列表 */
  const [supData, matData] = await Promise.all([
    apiJson<Supplier[]>(`${API}/suppliers`, { silent: true }),
    apiJson<{ items: Material[] }>(`${API}/materials?page=1&page_size=200`, { silent: true }),
  ])
  suppliers.value = supData
  materials.value = matData.items || []
  showForm.value = true
}

async function saveOrder() {
  /* 校验 */
  for (const item of form.value.items) {
    if (!item.material_id) { showToast('请选择材料'); return }
    if (!item.lot_no.trim()) { showToast('请填写批次号'); return }
    if (item.qty <= 0) { showToast('数量必须大于0'); return }
  }

  const data = await submitJson<{ code: string }>(`${API}/purchases`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(form.value),
  })
  if (isQueuedResult(data) || !data) return
  showToast(`采购单 ${data.code} 创建成功`)
  showForm.value = false
  await fetchOrders()
}

async function inboundOrder(o: PurchaseOrder) {
  if (!await confirmDanger({ level: 'medium', title: '确认入库', message: `采购单 ${o.code} 入库后将创建批次记录，确认执行？` })) return
  const data = await submitJson(`${API}/purchases/${o.id}/inbound`, { method: 'POST', successMessage: '入库完成' })
  if (isQueuedResult(data) || !data) return
  await fetchOrders()
}

function statusType(status: string): TagType {
  if (status === '待入库') return 'warning'
  if (status === '已入库') return 'success'
  return 'primary'
}

const { isPC } = useLayout()
const router = useRouter()

function goSub(name: string) {
  router.push({ name })
}

onMounted(() => fetchOrders())
</script>

<template>
  <div class="page">
    <van-nav-bar title="采购管理" fixed placeholder left-arrow @click-left="goSub('Inventory')" />
    <!-- 进销存子页面快捷导航 -->
    <div class="sub-nav">
      <van-button size="small" plain type="primary" icon="home-o" @click="goSub('Inventory')">进销存</van-button>
      <van-button size="small" plain type="primary" icon="balance-o" @click="goSub('Invoices')">发票核对</van-button>
      <van-button size="small" plain type="primary" icon="exchange" @click="goSub('InventoryLogs')">库存流水</van-button>
      <van-button size="small" plain type="primary" icon="chart-trending-o" @click="goSub('CostReport')">成本看板</van-button>
    </div>
    <van-button type="primary" block @click="openCreate" style="margin:8px 16px">新增采购单</van-button>

    <AppState :state="pageState" :error="pageError" empty-text="暂无采购单" @retry="fetchOrders">
    <van-pull-refresh v-model="refreshing" @refresh="onRefresh" success-text="刷新成功">
      <van-list v-model:loading="loading" :finished="orders.length >= total" finished-text="没有更多了" @load="onLoad">

        <!-- PC 表格视图 -->
        <div v-if="isPC" class="data-table-wrap">
          <table class="data-table">
            <thead>
              <tr>
                <th style="width:5%">#</th>
                <th style="width:12%">采购单号</th>
                <th>供应商</th>
                <th style="width:8%">明细数</th>
                <th style="width:10%">总金额</th>
                <th style="width:8%">状态</th>
                <th style="width:12%">创建时间</th>
                <th style="width:10%">操作</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="(o, idx) in orders" :key="o.id">
                <td>{{ idx + 1 }}</td>
                <td><code class="cell-code">{{ o.code }}</code></td>
                <td>{{ o.supplier_name || '-' }}</td>
                <td>{{ o.items.length }}</td>
                <td class="num-cell">{{ o.total_amount.toFixed(2) }}</td>
                <td><van-tag :type="statusType(o.status)" size="medium">{{ o.status }}</van-tag></td>
                <td>{{ o.created_at?.substring(0, 16).replace('T', ' ') || '-' }}</td>
                <td>
                  <van-button v-if="o.status === '待入库'" size="mini" type="success" @click="inboundOrder(o)">入库</van-button>
                  <van-button v-else size="mini" disabled>已入库</van-button>
                </td>
              </tr>
            </tbody>
          </table>
        </div>

        <!-- 移动端卡片视图 -->
        <template v-else>
        <van-card v-for="(o, idx) in orders" :key="o.id" :title="`${idx + 1}. ${o.code}`">
          <template #desc>
            <span style="color:#999;font-size:12px">{{ o.supplier_name || '未选供应商' }} | {{ o.items.length }}项明细</span>
          </template>
          <template #tags>
            <van-tag :type="statusType(o.status)">{{ o.status }}</van-tag>
          </template>
          <template #price>
            <span style="font-weight:700;font-size:16px">{{ o.total_amount.toFixed(2) }}</span>
          </template>
          <template #footer>
            <van-button v-if="o.status === '待入库'" size="mini" type="success" @click="inboundOrder(o)">入库</van-button>
            <van-button v-else size="mini" disabled>已入库</van-button>
          </template>
        </van-card>
        </template>
      </van-list>
    </van-pull-refresh>
    </AppState>

    <!-- 新建采购单弹窗 -->
    <van-popup v-model:show="showForm" position="bottom" :style="{ height: '85%' }" round>
      <van-nav-bar title="新增采购单" left-text="取消" @click-left="showForm = false" />
      <div style="padding:16px;overflow-y:auto;max-height:calc(85vh - 50px)">
        <!-- 供应商选择 -->
        <van-field label="供应商">
          <template #input>
            <select v-model="form.supplier_id" class="van-select">
              <option :value="null">未选</option>
              <option v-for="s in suppliers" :key="s.id" :value="s.id">{{ s.name }}</option>
            </select>
          </template>
        </van-field>

        <!-- 明细列表 -->
        <div class="item-header">
          <span>采购明细</span>
          <van-button size="mini" type="primary" @click="addItem">添加</van-button>
        </div>

        <div v-for="(item, idx) in form.items" :key="idx" class="item-row">
          <div class="item-row-header">
            <span>明细 {{ idx + 1 }}</span>
            <van-button v-if="form.items.length > 1" size="mini" type="danger" @click="removeItem(idx)">删除</van-button>
          </div>
          <van-field label="材料">
            <template #input>
              <select v-model="item.material_id" class="van-select" @change="onMaterialChange(item)">
                <option :value="null">请选择</option>
                <option v-for="m in materials" :key="m.id" :value="m.id">{{ m.code }} | {{ m.name }} ({{ m.unit }})</option>
              </select>
            </template>
          </van-field>
          <van-field v-model="item.lot_no" label="批次号" required placeholder="如 LOT20260806-01" />
          <van-field v-model="item.qty" label="数量" type="digit" required />
          <van-field v-model="item.unit_price" label="单价" type="number" required />
          <div class="item-amount">小计：{{ (item.qty * item.unit_price).toFixed(2) }}</div>
        </div>

        <!-- 合计 -->
        <div class="form-total">合计：{{ formTotal().toFixed(2) }}</div>

        <van-field v-model="form.remark" label="备注" placeholder="选填" />
        <van-button type="primary" block @click="saveOrder" style="margin-top:16px">创建采购单</van-button>
      </div>
    </van-popup>
  </div>
</template>

<style scoped>
/* 子导航 */
.sub-nav {
  display: flex;
  gap: 6px;
  padding: 8px 16px 0;
  flex-wrap: wrap;
}

/* PC 表格 */
.data-table-wrap {
  overflow-x: auto;
}
.data-table {
  width: 100%;
  table-layout: fixed;
  border-collapse: collapse;
  font-size: 13px;
  background: #fff;
  border: 1px solid #d8d8d8;
  border-radius: 8px;
  overflow: hidden;
}
.data-table th {
  background: #f5f7fa;
  color: #555;
  font-weight: 600;
  padding: 10px 8px;
  text-align: left;
  white-space: nowrap;
  border: 1px solid #e0e0e0;
}
.data-table th:first-child {
  border-left: none;
}
.data-table td {
  padding: 10px 8px;
  border: 1px solid #e9e9e9;
  vertical-align: middle;
}
.data-table td:first-child {
  border-left: none;
}
.cell-code {
  display: inline-block;
  font-size: 12px;
  background: #f5f5f5;
  padding: 2px 6px;
  border-radius: 3px;
  letter-spacing: 0.5px;
}
.data-table tbody tr:nth-child(even) {
  background: #fafbfc;
}
.data-table tbody tr:hover {
  background: #edf4ff;
}
.num-cell {
  text-align: right;
  font-variant-numeric: tabular-nums;
}

/* 表单 */
.van-select {
  flex: 1;
  border: none;
  background: #f5f5f5;
  padding: 6px 10px;
  border-radius: 4px;
  font-size: 14px;
}
.item-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 12px 0 8px;
  font-weight: 600;
  font-size: 14px;
}
.item-row {
  background: #f9f9f9;
  border-radius: 8px;
  padding: 12px;
  margin-bottom: 12px;
}
.item-row-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 8px;
  font-size: 13px;
  color: #666;
}
.item-amount {
  text-align: right;
  font-size: 13px;
  color: #1989fa;
  font-weight: 600;
  padding: 4px 0;
}
.form-total {
  text-align: right;
  font-size: 16px;
  font-weight: 700;
  padding: 12px 0;
  color: #ee0a24;
}
</style>
