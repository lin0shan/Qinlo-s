<script setup lang="ts">
import { apiJson, ApiError, isQueuedResult, submitJson } from '../../../utils/request'
import { focusFirstError, requiredRule, numberRule, type FormFailedInfo, type FormRuleMap } from '../../../utils/formRules'
import { usePageState } from '../../../composables/usePageState'

type TagType = 'default' | 'primary' | 'success' | 'warning' | 'danger'
import { ref, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import { showToast } from 'vant'
import { useLayout } from '../../../composables/useLayout'
import AppState from '../../../components/AppState.vue'

const { state: pageState, error: pageError, run: runPage } = usePageState()
const API = '/api/v1/inventory'

interface Invoice {
  id: number; invoice_no: string; supplier_id: number | null; supplier_name: string
  invoice_date: string; tax_amount: number; total_with_tax: number
  status: string; remark: string; diff: number; diff_reason: string
  purchase_orders: { id: number; code: string; total_amount: number; status: string }[]
  created_at: string | null
}

interface Supplier { id: number; name: string }
interface PurchaseOrder { id: number; code: string; total_amount: number; status: string }

const invoices = ref<Invoice[]>([])
const total = ref(0)
const page = ref(1)
const loading = ref(false)
const refreshing = ref(false)
const showForm = ref(false)
const formRef = ref<{ scrollToField?: (name: string) => void; submit?: () => void } | null>(null)
const suppliers = ref<Supplier[]>([])
const pendingOrders = ref<PurchaseOrder[]>([])

const editingInvoice = ref<Invoice | null>(null)
const diffReasonPopup = ref(false)
const diffReason = ref('')
const currentCheckInvoiceId = ref<number | null>(null)

const form = ref({
  invoice_no: '',
  supplier_id: null as number | null,
  invoice_date: '',
  tax_amount: 0,
  total_with_tax: 0,
  remark: '',
  purchase_order_ids: [] as number[],
})

const rules: FormRuleMap = {
  invoice_no: [requiredRule('请填写发票号')],
  invoice_date: [requiredRule('请选择开票日期')],
  total_with_tax: [requiredRule('请填写价税合计'), numberRule('价税合计必须为非负数字', { min: 0 })],
}

function onFormFailed(info: FormFailedInfo) {
  focusFirstError(formRef, info)
}

async function fetchInvoices(showRefresh = false) {
  if (showRefresh) refreshing.value = true
  await runPage(async () => {
    const params = new URLSearchParams({ page: String(page.value), page_size: '20' })
    const data = await apiJson<{ items: Invoice[]; total: number }>(`${API}/invoices?${params}`, { silent: true })
    invoices.value = data.items || []
    total.value = data.total || 0
    return data
  }, { isEmpty: data => !data?.items?.length })
  refreshing.value = false
}

async function onLoad() {
  if (loading.value || invoices.value.length >= total.value) return
  page.value++
  loading.value = true
  const params = new URLSearchParams({ page: String(page.value), page_size: '20' })
  const data = await apiJson<{ items: Invoice[]; total: number }>(`${API}/invoices?${params}`, { silent: true })
  invoices.value = [...invoices.value, ...(data.items || [])]
  total.value = data.total || 0
  loading.value = false
}

function onRefresh() { page.value = 1; fetchInvoices(true) }

async function openCreate() {
  editingInvoice.value = null
  form.value = {
    invoice_no: '', supplier_id: null, invoice_date: new Date().toISOString().substring(0, 10),
    tax_amount: 0, total_with_tax: 0, remark: '', purchase_order_ids: [],
  }
  const [supData, ordData] = await Promise.all([
    apiJson<Supplier[]>(`${API}/suppliers`, { silent: true }),
    apiJson<{ items: PurchaseOrder[] }>(`${API}/purchases?page=1&page_size=100`, { silent: true }),
  ])
  suppliers.value = supData
  pendingOrders.value = (ordData.items || []).filter(o => o.status === '已入库')
  showForm.value = true
}

async function editInvoice(inv: Invoice) {
  editingInvoice.value = inv
  form.value = {
    invoice_no: inv.invoice_no,
    supplier_id: inv.supplier_id,
    invoice_date: inv.invoice_date?.substring(0, 10) || '',
    tax_amount: inv.tax_amount,
    total_with_tax: inv.total_with_tax,
    remark: inv.remark,
    purchase_order_ids: inv.purchase_orders.map(o => o.id),
  }
  const [supData, ordData] = await Promise.all([
    apiJson<Supplier[]>(`${API}/suppliers`, { silent: true }),
    apiJson<{ items: PurchaseOrder[] }>(`${API}/purchases?page=1&page_size=100`, { silent: true }),
  ])
  suppliers.value = supData
  pendingOrders.value = (ordData.items || []).filter(o => o.status === '已入库')
  showForm.value = true
}

function toggleOrder(id: number) {
  const idx = form.value.purchase_order_ids.indexOf(id)
  if (idx >= 0) {
    form.value.purchase_order_ids.splice(idx, 1)
  } else {
    form.value.purchase_order_ids.push(id)
  }
}

async function saveInvoice() {
  const url = editingInvoice.value
    ? `${API}/invoices/${editingInvoice.value.id}`
    : `${API}/invoices`
  const method = editingInvoice.value ? 'PUT' : 'POST'
  const data = await submitJson(url, {
    method,
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(form.value),
    successMessage: editingInvoice.value ? '发票修改成功' : '发票创建成功',
  })
  if (isQueuedResult(data) || !data) return
  showForm.value = false
  editingInvoice.value = null
  await fetchInvoices()
}

async function checkInvoice(inv: Invoice) {
  try {
    const data = await submitJson<Invoice>(`${API}/invoices/${inv.id}/check`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({}),
    })
    if (isQueuedResult(data) || !data) return
    showToast(data.status === '已核对' ? '核对一致，已标记已核对' : `差异 ${data.diff} 元`)
    await fetchInvoices()
  } catch (err) {
    if (err instanceof ApiError && err.status === 400) {
      currentCheckInvoiceId.value = inv.id
      diffReason.value = ''
      diffReasonPopup.value = true
    }
  }
}

async function submitDiffReason() {
  if (!diffReason.value.trim()) { showToast('请填写差异原因'); return }
  const id = currentCheckInvoiceId.value
  if (!id) return
  const data = await submitJson(`${API}/invoices/${id}/check`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ diff_reason: diffReason.value }),
    successMessage: '核对完成',
  })
  if (isQueuedResult(data) || !data) return
  diffReasonPopup.value = false
  await fetchInvoices()
}

function statusType(status: string): TagType {
  if (status === '已核对') return 'success'
  return 'warning'
}

function hasDiff(inv: Invoice): boolean {
  return Math.abs(inv.diff) > 0.01
}

const { isPC } = useLayout()
const router = useRouter()

function goSub(name: string) {
  router.push({ name })
}

onMounted(() => fetchInvoices())
</script>

<template>
  <div class="page">
    <van-nav-bar title="发票核对" fixed placeholder left-arrow @click-left="goSub('Inventory')" />
    <!-- 进销存子页面快捷导航 -->
    <div class="sub-nav">
      <van-button size="small" plain type="primary" icon="home-o" @click="goSub('Inventory')">进销存</van-button>
      <van-button size="small" plain type="primary" icon="orders-o" @click="goSub('Purchases')">采购管理</van-button>
      <van-button size="small" plain type="primary" icon="exchange" @click="goSub('InventoryLogs')">库存流水</van-button>
      <van-button size="small" plain type="primary" icon="chart-trending-o" @click="goSub('CostReport')">成本看板</van-button>
    </div>
    <van-button type="primary" block @click="openCreate" style="margin:8px 16px">新增发票</van-button>

    <AppState :state="pageState" :error="pageError" empty-text="暂无发票" @retry="fetchInvoices">
    <van-pull-refresh v-model="refreshing" @refresh="onRefresh" success-text="刷新成功">
      <van-list v-model:loading="loading" :finished="invoices.length >= total" finished-text="没有更多了" @load="onLoad">

        <!-- PC 表格视图 -->
        <div v-if="isPC" class="data-table-wrap">
          <table class="data-table">
            <thead>
              <tr>
                <th style="width:4%">#</th>
                <th style="width:12%">发票号</th>
                <th>供应商</th>
                <th style="width:10%">开票日期</th>
                <th style="width:8%">税额</th>
                <th style="width:10%">价税合计</th>
                <th style="width:10%">采购单合计</th>
                <th style="width:8%">差异</th>
                <th style="width:7%">状态</th>
                <th style="width:10%">差异原因</th>
                <th style="width:10%">操作</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="(inv, idx) in invoices" :key="inv.id">
                <td>{{ idx + 1 }}</td>
                <td><code class="cell-code">{{ inv.invoice_no }}</code></td>
                <td>{{ inv.supplier_name || '-' }}</td>
                <td>{{ inv.invoice_date?.substring(0, 10) || '-' }}</td>
                <td class="num-cell">{{ inv.tax_amount.toFixed(2) }}</td>
                <td class="num-cell">{{ inv.total_with_tax.toFixed(2) }}</td>
                <td class="num-cell">{{ (inv.total_with_tax - inv.diff).toFixed(2) }}</td>
                <td :class="{ 'diff-warn': hasDiff(inv) }">{{ inv.diff.toFixed(2) }}</td>
                <td><van-tag :type="statusType(inv.status)" size="medium">{{ inv.status }}</van-tag></td>
                <td class="cell-wrap">{{ inv.diff_reason || '-' }}</td>
                <td>
                  <van-button size="mini" type="primary" @click="checkInvoice(inv)">核对</van-button>
                  <van-button size="mini" type="default" @click="editInvoice(inv)">编辑</van-button>
                </td>
              </tr>
            </tbody>
          </table>
        </div>

        <!-- 移动端卡片视图 -->
        <template v-else>
        <van-card v-for="(inv, idx) in invoices" :key="inv.id" :title="`${idx + 1}. ${inv.invoice_no}`">
          <template #desc>
            <span style="color:#999;font-size:12px">{{ inv.supplier_name || '-' }} | {{ inv.invoice_date?.substring(0, 10) }}</span>
          </template>
          <template #tags>
            <van-tag :type="statusType(inv.status)">{{ inv.status }}</van-tag>
            <van-tag v-if="hasDiff(inv)" type="danger" style="margin-left:4px">差异{{ inv.diff.toFixed(2) }}</van-tag>
            <div v-if="inv.diff_reason" style="font-size:12px;color:#999;margin-top:4px">原因: {{ inv.diff_reason }}</div>
          </template>
          <template #price>
            <span style="font-weight:700;font-size:16px">{{ inv.total_with_tax.toFixed(2) }}</span>
          </template>
          <template #footer>
            <van-button size="mini" type="primary" @click="checkInvoice(inv)">核对</van-button>
            <van-button size="mini" type="default" @click="editInvoice(inv)">编辑</van-button>
          </template>
        </van-card>
        </template>
      </van-list>
    </van-pull-refresh>
    </AppState>

    <!-- 新建发票弹窗 -->
    <van-popup v-model:show="showForm" position="bottom" round class="popup-form">
      <van-nav-bar :title="editingInvoice ? '编辑发票' : '新增发票'" left-text="取消" @click-left="showForm = false" />
      <div class="popup-form-body">
        <van-form ref="formRef" @submit="saveInvoice" @failed="onFormFailed">
          <van-field v-model="form.invoice_no" label="发票号" placeholder="如 FP20260806001" :rules="rules.invoice_no" />
          <van-field label="供应商">
            <template #input>
              <select v-model="form.supplier_id" class="van-select">
                <option :value="null">未选</option>
                <option v-for="s in suppliers" :key="s.id" :value="s.id">{{ s.name }}</option>
              </select>
            </template>
          </van-field>
          <van-field v-model="form.invoice_date" label="开票日期" type="date" :rules="rules.invoice_date" />
          <van-field v-model="form.tax_amount" label="税额" type="number" />
          <van-field v-model="form.total_with_tax" label="价税合计" type="number" :rules="rules.total_with_tax" />
          <van-field v-model="form.remark" label="备注" placeholder="选填" />

          <div class="section-title">关联采购单（已入库）</div>
          <div v-if="pendingOrders.length === 0" style="color:var(--color-text-3);padding:8px 0">暂无可关联的采购单</div>
          <div v-for="o in pendingOrders" :key="o.id" class="order-check">
            <van-checkbox :model-value="form.purchase_order_ids.includes(o.id)" @update:model-value="toggleOrder(o.id)">
              {{ o.code }} | {{ o.total_amount.toFixed(2) }}元
            </van-checkbox>
          </div>
        </van-form>
      </div>
      <div class="popup-form-footer">
        <van-button plain @click="showForm = false">取消</van-button>
        <van-button type="primary" @click="formRef?.submit?.()">{{ editingInvoice ? '保存修改' : '创建发票' }}</van-button>
      </div>
    </van-popup>
    <!-- 差异原因输入弹窗 -->
    <van-dialog
      v-model:show="diffReasonPopup"
      title="填写差异原因"
      show-cancel-button
      @confirm="submitDiffReason"
    >
      <div style="padding:16px">
        <p style="font-size:13px;color:#999;margin-bottom:8px">发票核对差异超过阈值，请填写差异原因以完成核对</p>
        <van-field
          v-model="diffReason"
          type="textarea"
          rows="3"
          placeholder="请填写差异原因"
          autofocus
        />
      </div>
    </van-dialog>
  </div>
</template>

<style scoped>
/* 子导航 */
.sub-nav {
  display: flex; gap: 6px; padding: 8px 16px 0; flex-wrap: wrap;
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
.cell-code {
  display: inline-block; font-size: 12px; background: #f5f5f5;
  padding: 2px 6px; border-radius: 3px; letter-spacing: 0.5px;
}
.data-table tbody tr:nth-child(even) { background: #fafbfc; }
.data-table tbody tr:hover { background: #edf4ff; }
.num-cell { text-align: right; font-variant-numeric: tabular-nums; }
.diff-warn { color: #ee0a24; font-weight: 600; }
.cell-wrap { max-width: 120px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; font-size: 12px; }

.van-select {
  flex: 1; border: none; background: #f5f5f5; padding: 6px 10px; border-radius: 4px; font-size: 14px;
}
.section-title { font-weight: 600; font-size: 14px; padding: 12px 0 8px; }
.order-check { padding: 6px 0; }
</style>
