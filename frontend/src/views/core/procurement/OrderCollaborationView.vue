<script setup lang="ts">
import { apiJson, isQueuedResult, submitJson, toAbsoluteUrl } from '../../../utils/request'
import { usePageState } from '../../../composables/usePageState'
import { confirmDanger } from '../../../composables/useDangerAction'
import { useLayout } from '../../../composables/useLayout'
import StatusBadge from '../../../components/StatusBadge.vue'
import StatusProgress from '../../../components/StatusProgress.vue'
import { onMounted, ref } from 'vue'
import { showToast } from 'vant'
import AppState from '../../../components/AppState.vue'

const { state: pageState, error: pageError, run: runPage } = usePageState()
const API = '/api/v1/procurement'
const { isPC } = useLayout()

const ORDER_STEPS = ['已下发', '已接单', '生产中', '已发货', '部分到货', '已到货']

interface OrderSummary {
  id: number; code: string; supplier_name: string; collab_status: string
  version: number; total_amount: number; promised_date: string | null; warning_level: string
}
interface OrderDetail extends OrderSummary {
  remark: string; supplier_confirmed_at: string | null; supplier_shipped_at: string | null
  label_printed_at: string | null
  items: Array<{ id: number; material_name: string; qty: number; amount: number }>
  deliveries: Array<{ id: number; delivery_no: string; qty: number; delivered_at: string | null }>
  change_requests: Array<{ id: number; request_type: string; requested_qty: number | null; status: string; reason: string }>
  logs: Array<{ id: number; change_type: string; new_value: string; operator: string; created_at: string | null }>
}
interface ChangeRequest {
  id: number; order_code: string; supplier_name: string; request_type: string
  requested_qty: number | null; requested_date: string | null; reason: string; status: string
}
interface Reminder {
  id: number; order_code: string; supplier_name: string; method: string; content: string; created_at: string | null
}

const orders = ref<OrderSummary[]>([])
const warnings = ref<Array<{ order_code: string; level: string; days_left: number }>>([])
const reminders = ref<Reminder[]>([])
const changeRequests = ref<ChangeRequest[]>([])
const detail = ref<OrderDetail | null>(null)
const showDetail = ref(false)
const showToken = ref(false)
const tokenUrl = ref('')
const targetStatus = ref('生产中')
const delivery = ref({ qty: 1, delivery_no: '' })
const reminder = ref({ method: '电话', contact: '', content: '' })
const statusOptions = ['已下发', '已接单', '生产中', '已发货', '部分到货', '已到货', '已取消']

async function fetchAll() {
  await runPage(async () => {
    const [orderData, warningData, reminderData, changeData] = await Promise.all([
      apiJson<{ items: OrderSummary[] }>(`${API}/orders?page=1&page_size=50`, { silent: true }),
      apiJson<{ items: typeof warnings.value }>(`${API}/orders/warnings`, { silent: true }),
      apiJson<{ items: Reminder[] }>(`${API}/orders/reminders?page=1&page_size=50`, { silent: true }),
      apiJson<{ items: ChangeRequest[] }>(`${API}/orders/change-requests`, { silent: true }),
    ])
    orders.value = orderData.items || []
    warnings.value = warningData.items || []
    reminders.value = reminderData.items || []
    changeRequests.value = changeData.items || []
    return orderData
  }, { isEmpty: data => !data?.items?.length })
}

async function openDetail(order: OrderSummary) {
  detail.value = await apiJson<OrderDetail>(`${API}/orders/${order.id}`, { silent: true })
  showDetail.value = true
}

async function changeStatus() {
  if (!detail.value) return
  const data = await submitJson(`${API}/orders/${detail.value.id}/status`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ status: targetStatus.value, reason: '采购方状态调整' }),
    successMessage: '状态已更新',
  })
  if (isQueuedResult(data) || !data) return
  await openDetail(detail.value)
  await fetchAll()
}

async function createDelivery() {
  if (!detail.value || delivery.value.qty <= 0) return
  const data = await submitJson(`${API}/orders/${detail.value.id}/deliveries`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(delivery.value),
    successMessage: '到货已登记',
  })
  if (isQueuedResult(data) || !data) return
  await openDetail(detail.value)
  await fetchAll()
}

async function createReminder() {
  if (!detail.value) return
  const data = await submitJson(`${API}/orders/${detail.value.id}/reminders`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(reminder.value),
    successMessage: '催货已登记',
  })
  if (isQueuedResult(data) || !data) return
  await fetchAll()
}

async function handleChange(item: ChangeRequest, approved: boolean) {
  if (!approved && !await confirmDanger({ level: 'medium', title: '拒绝变更', message: `拒绝「${item.order_code}」的变更请求？` })) return
  const data = await submitJson(`${API}/orders/change-requests/${item.id}/handle`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ approved, comment: approved ? '同意变更' : '不同意变更' }),
    successMessage: approved ? '变更已接受' : '变更已拒绝',
  })
  if (isQueuedResult(data) || !data) return
  await fetchAll()
}

async function issueToken(order: OrderSummary) {
  const data = await submitJson<{ url: string }>(`${API}/orders/${order.id}/token`, {
    method: 'POST', successMessage: '令牌链接已生成',
  })
  if (isQueuedResult(data) || !data) return
  tokenUrl.value = toAbsoluteUrl(data.url)
  showToken.value = true
}

function copyToken() {
  navigator.clipboard.writeText(tokenUrl.value).then(() => showToast('链接已复制'))
}

onMounted(fetchAll)
</script>

<template>
  <div class="page">
    <van-nav-bar title="订单协同" fixed placeholder />
    <div class="toolbar">
      <van-button size="small" @click="fetchAll">刷新</van-button>
    </div>

    <AppState :state="pageState" :error="pageError" empty-text="暂无采购订单" @retry="fetchAll">
    <h4>订单列表</h4>
    <!-- PC 端订单列表：固定列宽表格 -->
    <div v-if="isPC" class="pc-table-wrap">
      <table class="pc-table">
        <thead>
          <tr>
            <th style="width:16%">订单号</th>
            <th>供应商</th>
            <th style="width:8%">版本</th>
            <th style="width:12%" class="pc-num">金额</th>
            <th style="width:12%">交期</th>
            <th style="width:12%">状态</th>
            <th style="width:10%">预警</th>
            <th style="width:12%">操作</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="order in orders" :key="order.id">
            <td class="ellipsis">{{ order.code }}</td>
            <td class="ellipsis">{{ order.supplier_name }}</td>
            <td class="pc-num">v{{ order.version }}</td>
            <td class="pc-num">{{ order.total_amount }}</td>
            <td class="ellipsis">{{ order.promised_date || '未设置' }}</td>
            <td><StatusBadge :status="order.collab_status" /></td>
            <td><van-tag v-if="order.warning_level" type="danger">{{ order.warning_level }}</van-tag></td>
            <td>
              <van-button size="mini" type="primary" plain @click="openDetail(order)">详情</van-button>
              <van-button size="mini" @click="issueToken(order)">令牌</van-button>
            </td>
          </tr>
          <tr v-if="orders.length === 0"><td colspan="8" class="pc-empty">暂无订单</td></tr>
        </tbody>
      </table>
    </div>
    <div v-else>
      <van-cell
        v-for="order in orders"
        :key="order.id"
        :title="`${order.code} · ${order.supplier_name}`"
        :label="`版本 v${order.version} · 金额 ${order.total_amount} · 交期 ${order.promised_date || '未设置'}`"
        is-link
        @click="openDetail(order)"
      >
        <template #value>
          <div class="cell-values">
            <StatusBadge :status="order.collab_status" />
            <van-tag v-if="order.warning_level" type="danger">{{ order.warning_level }}</van-tag>
            <van-button size="mini" @click.stop="issueToken(order)">令牌</van-button>
          </div>
        </template>
      </van-cell>
    </div>

    <h4>交期预警</h4>
    <!-- PC 端交期预警表格 -->
    <div v-if="isPC" class="pc-table-wrap">
      <table class="pc-table">
        <thead>
          <tr>
            <th style="width:30%">订单号</th>
            <th>预警级别</th>
            <th style="width:20%" class="pc-num">剩余天数</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="(item, index) in warnings" :key="`warning-${index}`">
            <td class="ellipsis">{{ item.order_code }}</td>
            <td>{{ item.level }}</td>
            <td class="pc-num">{{ item.days_left }}</td>
          </tr>
        </tbody>
      </table>
    </div>
    <div v-else>
      <van-cell
        v-for="(item, index) in warnings"
        :key="`warning-${index}`"
        :title="`${item.order_code} · ${item.level}`"
        :value="`剩余 ${item.days_left} 天`"
      />
    </div>

    <h4>变更请求</h4>
    <!-- PC 端变更请求表格 -->
    <div v-if="isPC" class="pc-table-wrap">
      <table class="pc-table">
        <thead>
          <tr>
            <th style="width:16%">订单号</th>
            <th style="width:12%">变更类型</th>
            <th style="width:10%">状态</th>
            <th style="width:12%" class="pc-num">申请数量</th>
            <th>原因</th>
            <th style="width:130px">操作</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="item in changeRequests" :key="item.id">
            <td class="ellipsis">{{ item.order_code }}</td>
            <td>{{ item.request_type }}</td>
            <td>{{ item.status }}</td>
            <td class="pc-num">{{ item.requested_qty || '-' }}</td>
            <td class="ellipsis">{{ item.reason }}</td>
            <td>
              <div v-if="item.status === '待处理'" class="actions">
                <van-button size="mini" type="primary" @click="handleChange(item, true)">接受</van-button>
                <van-button size="mini" @click="handleChange(item, false)">拒绝</van-button>
              </div>
            </td>
          </tr>
        </tbody>
      </table>
    </div>
    <div v-else>
      <div v-for="item in changeRequests" :key="item.id" class="list-card">
        <p>{{ item.order_code }} · {{ item.request_type }} · {{ item.status }}</p>
        <p class="muted">{{ item.reason }} · 申请数量 {{ item.requested_qty || '-' }}</p>
        <div v-if="item.status === '待处理'" class="actions">
          <van-button size="mini" type="primary" @click="handleChange(item, true)">接受</van-button>
          <van-button size="mini" @click="handleChange(item, false)">拒绝</van-button>
        </div>
      </div>
    </div>

    <h4>催货台账</h4>
    <!-- PC 端催货台账表格 -->
    <div v-if="isPC" class="pc-table-wrap">
      <table class="pc-table">
        <thead>
          <tr>
            <th style="width:18%">订单号</th>
            <th style="width:10%">方式</th>
            <th>催货内容</th>
            <th style="width:22%">登记时间</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="item in reminders" :key="item.id">
            <td class="ellipsis">{{ item.order_code }}</td>
            <td>{{ item.method }}</td>
            <td class="ellipsis">{{ item.content }}</td>
            <td class="ellipsis">{{ item.created_at || '' }}</td>
          </tr>
        </tbody>
      </table>
    </div>
    <div v-else>
      <van-cell
        v-for="item in reminders"
        :key="item.id"
        :title="`${item.order_code} · ${item.method}`"
        :label="item.content"
        :value="item.created_at || ''"
      />
    </div>

    <van-popup v-model:show="showDetail" position="bottom" round style="height: 88%">
      <div v-if="detail" class="form">
        <h3>{{ detail.code }} · <StatusBadge :status="detail.collab_status" /> · v{{ detail.version }}</h3>
        <StatusProgress :steps="ORDER_STEPS" :current="detail.collab_status" />
        <!-- PC 端订单明细：固定列宽表格 -->
        <div v-if="isPC" class="pc-table-wrap">
          <table class="pc-table">
            <thead>
              <tr>
                <th>物料</th>
                <th style="width:110px" class="pc-num">数量</th>
                <th style="width:120px" class="pc-num">金额</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="item in detail.items" :key="item.id">
                <td class="ellipsis">{{ item.material_name }}</td>
                <td class="pc-num">{{ item.qty }}</td>
                <td class="pc-num">{{ item.amount }}</td>
              </tr>
            </tbody>
          </table>
        </div>
        <div v-else>
          <van-cell
            v-for="item in detail.items"
            :key="item.id"
            :title="item.material_name"
            :value="`${item.qty} 件 / ${item.amount} 元`"
          />
        </div>

        <h4>状态流转</h4>
        <!-- PC 端状态流转：表格内选择目标状态 -->
        <div v-if="isPC" class="pc-table-wrap">
          <table class="pc-table">
            <thead>
              <tr>
                <th>目标状态</th>
                <th style="width:110px">操作</th>
              </tr>
            </thead>
            <tbody>
              <tr>
                <td>
                  <select v-model="targetStatus" class="pc-input">
                    <option v-for="status in statusOptions" :key="status" :value="status">{{ status }}</option>
                  </select>
                </td>
                <td><van-button size="mini" type="primary" @click="changeStatus">变更状态</van-button></td>
              </tr>
            </tbody>
          </table>
        </div>
        <div v-else>
          <select v-model="targetStatus" class="select">
            <option v-for="status in statusOptions" :key="status" :value="status">{{ status }}</option>
          </select>
          <van-button size="small" type="primary" @click="changeStatus">变更状态</van-button>
        </div>

        <h4>分批到货</h4>
        <!-- PC 端到货登记：表格内输入 -->
        <div v-if="isPC" class="pc-table-wrap">
          <table class="pc-table">
            <thead>
              <tr>
                <th style="width:110px">数量</th>
                <th>批次号</th>
                <th style="width:70px">操作</th>
              </tr>
            </thead>
            <tbody>
              <tr>
                <td><input v-model.number="delivery.qty" class="pc-input" type="number" min="1" placeholder="数量" /></td>
                <td><input v-model="delivery.delivery_no" class="pc-input" placeholder="批次号" /></td>
                <td><van-button size="mini" @click="createDelivery">登记</van-button></td>
              </tr>
            </tbody>
          </table>
        </div>
        <div v-else class="inline">
          <input v-model.number="delivery.qty" class="input" type="number" min="1" placeholder="数量" />
          <input v-model="delivery.delivery_no" class="input" placeholder="批次号" />
          <van-button size="mini" @click="createDelivery">登记</van-button>
        </div>

        <h4>催货登记</h4>
        <!-- PC 端催货登记：表格内输入 -->
        <div v-if="isPC" class="pc-table-wrap">
          <table class="pc-table">
            <thead>
              <tr>
                <th style="width:110px">方式</th>
                <th style="width:110px">对接人</th>
                <th>催货内容</th>
              </tr>
            </thead>
            <tbody>
              <tr>
                <td><input v-model="reminder.method" class="pc-input" placeholder="方式" /></td>
                <td><input v-model="reminder.contact" class="pc-input" placeholder="对接人" /></td>
                <td><input v-model="reminder.content" class="pc-input" placeholder="催货内容" /></td>
              </tr>
            </tbody>
          </table>
        </div>
        <div v-else>
          <div class="inline">
            <input v-model="reminder.method" class="input" placeholder="方式" />
            <input v-model="reminder.contact" class="input" placeholder="对接人" />
          </div>
          <input v-model="reminder.content" class="wide-input" placeholder="催货内容" />
        </div>
        <div :class="isPC ? 'pc-table-actions' : ''">
          <van-button size="mini" @click="createReminder">保存催货</van-button>
        </div>

        <h4>变更日志</h4>
        <!-- PC 端变更日志：固定列宽表格 -->
        <div v-if="isPC" class="pc-table-wrap">
          <table class="pc-table">
            <thead>
              <tr>
                <th style="width:20%">变更类型</th>
                <th>新值</th>
                <th style="width:18%">操作人</th>
                <th style="width:22%">时间</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="item in detail.logs" :key="item.id">
                <td class="ellipsis">{{ item.change_type }}</td>
                <td class="ellipsis">{{ item.new_value }}</td>
                <td class="ellipsis">{{ item.operator }}</td>
                <td class="ellipsis">{{ item.created_at }}</td>
              </tr>
            </tbody>
          </table>
        </div>
        <div v-else>
          <van-cell
            v-for="item in detail.logs"
            :key="item.id"
            :title="`${item.change_type}：${item.new_value}`"
            :label="`${item.operator} · ${item.created_at}`"
          />
        </div>
      </div>
    </van-popup>
    </AppState>

    <van-dialog v-model:show="showToken" title="供应商令牌链接" :show-cancel-button="false" close-on-click-overlay>
      <div class="token-box">
        <p>{{ tokenUrl }}</p>
        <van-button size="small" type="primary" @click="copyToken">复制链接</van-button>
      </div>
    </van-dialog>
  </div>
</template>

<style scoped>
.page { padding: 12px 12px 40px; }
.toolbar { display: flex; gap: 8px; margin: 10px 0; }
.cell-values { display: flex; gap: 4px; }
.list-card { padding: 10px; margin: 8px 0; background: #fff; border-radius: 6px; }
.actions { display: flex; gap: 8px; }
.form { padding: 16px; }
.inline { display: flex; gap: 6px; margin: 8px 0; }
.select, .input, .wide-input { padding: 6px; border: 1px solid #dcdee0; border-radius: 4px; }
.select { width: 100%; margin: 6px 0; }
.input { flex: 1; min-width: 0; }
.wide-input { width: 100%; margin: 6px 0; }
.muted { color: #969799; font-size: 12px; }
.token-box { padding: 16px; word-break: break-all; }
.pc-empty { text-align: center; color: #969799; padding: 24px 0; }
</style>
