<script setup lang="ts">
import { apiJson, isQueuedResult, submitJson, toAbsoluteUrl } from '../../../utils/request'
import { usePageState } from '../../../composables/usePageState'
import { useLayout } from '../../../composables/useLayout'
import { onMounted, ref } from 'vue'
import { showToast } from 'vant'
import AppState from '../../../components/AppState.vue'

const { state: pageState, error: pageError, run: runPage } = usePageState()
const API = '/api/v1/procurement'
const { isPC } = useLayout()

type TagType = 'default' | 'primary' | 'success' | 'warning' | 'danger'

interface PlanItem {
  id: number; material_name: string; qty: number; unit_price: number; amount: number
}
interface Plan {
  id: number; code: string; status: string; supplier_name: string
  total_amount: number; purchase_order_id: number | null; source_request_ids: string
  promised_date: string | null; items: PlanItem[]
}
interface RequestItem { id: number; code: string; title: string; total_amount: number }
interface Supplier { id: number; name: string }

const plans = ref<Plan[]>([])
const approvedRequests = ref<RequestItem[]>([])
const suppliers = ref<Supplier[]>([])
const selectedRequests = ref<number[]>([])
const supplierId = ref(0)
const promisedDate = ref('')
const tokenUrl = ref('')
const showToken = ref(false)
const detail = ref<Plan | null>(null)
const showGenerate = ref(false)
const showDetail = ref(false)
const loading = ref(false)

function statusType(status: string): TagType {
  if (status === '已下发') return 'success'
  if (status === '待下发') return 'warning'
  return 'default'
}

async function fetchBase() {
  const [supplierData, requestData] = await Promise.all([
    apiJson<{ items: Supplier[] }>('/api/v1/inventory/suppliers?page=1&page_size=100', { silent: true }),
    apiJson<{ items: RequestItem[] }>(`${API}/requests?status=已通过&page=1&page_size=100`, { silent: true }),
  ])
  suppliers.value = supplierData.items || []
  if (suppliers.value.length) supplierId.value = suppliers.value[0].id
  approvedRequests.value = requestData.items || []
}

async function fetchPlans() {
  await runPage(async () => {
    const data = await apiJson<{ items: Plan[] }>(`${API}/plans?page=1&page_size=50`, { silent: true })
    plans.value = data.items || []
    return data
  }, { isEmpty: data => !data?.items?.length })
}

async function generatePlan() {
  if (!selectedRequests.value.length) {
    showToast('请选择已批准请购单')
    return
  }
  const payload: Record<string, unknown> = { request_ids: selectedRequests.value }
  if (supplierId.value) payload.supplier_id = Number(supplierId.value)
  if (promisedDate.value) payload.promised_date = new Date(promisedDate.value).toISOString()
  const data = await submitJson(`${API}/plans/generate-from-requests`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
    successMessage: '计划单已生成',
  })
  if (isQueuedResult(data) || !data) return
  showGenerate.value = false
  selectedRequests.value = []
  await fetchPlans()
  await fetchBase()
}

async function issuePlan(plan: Plan) {
  const data = await submitJson(`${API}/plans/${plan.id}/issue`, { method: 'POST', successMessage: '已下发采购单' })
  if (isQueuedResult(data) || !data) return
  await fetchPlans()
}

async function issueToken(orderId: number) {
  const data = await submitJson<{ url: string }>(`${API}/orders/${orderId}/token`, {
    method: 'POST', successMessage: '令牌链接已生成',
  })
  if (isQueuedResult(data) || !data) return
  tokenUrl.value = toAbsoluteUrl(data.url)
  showToken.value = true
}

function copyToken() {
  if (!tokenUrl.value) return
  navigator.clipboard.writeText(tokenUrl.value).then(() => showToast('链接已复制'))
}

async function openDetail(plan: Plan) {
  detail.value = await apiJson<Plan>(`${API}/plans/${plan.id}`, { silent: true })
  showDetail.value = true
}

onMounted(async () => {
  await fetchBase()
  await fetchPlans()
})
</script>

<template>
  <div class="page">
    <van-nav-bar title="采购计划" fixed placeholder />
    <div class="toolbar">
      <van-button size="small" @click="fetchPlans">刷新</van-button>
      <van-button size="small" type="primary" @click="showGenerate = true">生成计划单</van-button>
    </div>

    <AppState :state="pageState" :error="pageError" empty-text="暂无计划单" @retry="fetchPlans">
    <!-- PC 端计划单列表：固定列宽表格，操作列集中展示 -->
    <div v-if="isPC" class="pc-table-wrap">
      <table class="pc-table">
        <thead>
          <tr>
            <th style="width:14%">计划单号</th>
            <th>供应商</th>
            <th style="width:18%">来源请购单</th>
            <th style="width:12%" class="pc-num">金额</th>
            <th style="width:12%">计划交期</th>
            <th style="width:10%">状态</th>
            <th style="width:18%">操作</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="plan in plans" :key="plan.id">
            <td class="ellipsis">{{ plan.code }}</td>
            <td class="ellipsis">{{ plan.supplier_name || '未指定供应商' }}</td>
            <td class="ellipsis">{{ plan.source_request_ids }}</td>
            <td class="pc-num">{{ plan.total_amount }}</td>
            <td class="ellipsis">{{ plan.promised_date || '未设置' }}</td>
            <td><van-tag :type="statusType(plan.status)">{{ plan.status }}</van-tag></td>
            <td>
              <van-button size="mini" type="primary" plain @click="openDetail(plan)">详情</van-button>
              <van-button v-if="plan.status === '待下发'" size="mini" type="primary" @click="issuePlan(plan)">下发订单</van-button>
              <van-button v-if="plan.purchase_order_id" size="mini" @click="issueToken(plan.purchase_order_id)">生成令牌</van-button>
            </td>
          </tr>
          <tr v-if="plans.length === 0"><td colspan="7" class="pc-empty">暂无计划单</td></tr>
        </tbody>
      </table>
    </div>
    <div v-else>
      <van-list v-model:loading="loading" :finished="true">
        <van-cell
          v-for="plan in plans"
          :key="plan.id"
          :title="`${plan.code} · ${plan.supplier_name || '未指定供应商'}`"
          :label="`金额 ${plan.total_amount} · 来源 ${plan.source_request_ids}`"
          is-link
          @click="openDetail(plan)"
        >
          <template #value>
            <van-tag :type="statusType(plan.status)">{{ plan.status }}</van-tag>
          </template>
        </van-cell>
      </van-list>

      <div v-for="plan in plans" :key="`action-${plan.id}`" class="row-actions">
        <van-button v-if="plan.status === '待下发'" size="mini" type="primary" @click="issuePlan(plan)">下发订单</van-button>
        <van-button v-if="plan.purchase_order_id" size="mini" @click="issueToken(plan.purchase_order_id)">生成令牌</van-button>
      </div>
    </div>
    </AppState>

    <van-popup v-model:show="showGenerate" position="bottom" round style="height: 78%">
      <div class="form">
        <h3>从请购单生成计划单</h3>
        <p class="hint">同类物料自动合并，未审批通过的请购单不会显示。</p>
        <van-checkbox-group v-model="selectedRequests">
          <!-- PC 端请购单选择列表：固定列宽表格 -->
          <div v-if="isPC" class="pc-table-wrap">
            <table class="pc-table">
              <thead>
                <tr>
                  <th style="width:60px">选择</th>
                  <th style="width:18%">请购单号</th>
                  <th>标题</th>
                  <th style="width:120px" class="pc-num">金额</th>
                </tr>
              </thead>
              <tbody>
                <tr
                  v-for="item in approvedRequests"
                  :key="item.id"
                  @click="() => {
                    const index = selectedRequests.indexOf(item.id)
                    if (index >= 0) selectedRequests.splice(index, 1)
                    else selectedRequests.push(item.id)
                  }"
                >
                  <td><van-checkbox :name="item.id" @click.stop /></td>
                  <td class="ellipsis">{{ item.code }}</td>
                  <td class="ellipsis">{{ item.title }}</td>
                  <td class="pc-num">{{ item.total_amount }}</td>
                </tr>
              </tbody>
            </table>
          </div>
          <div v-else>
            <van-cell
              v-for="item in approvedRequests"
              :key="item.id"
              clickable
              @click="() => {
                const index = selectedRequests.indexOf(item.id)
                if (index >= 0) selectedRequests.splice(index, 1)
                else selectedRequests.push(item.id)
              }"
            >
              <template #title>{{ item.code }} · {{ item.title }}</template>
              <template #value>金额 {{ item.total_amount }}</template>
              <template #right-icon>
                <van-checkbox :name="item.id" @click.stop />
              </template>
            </van-cell>
          </div>
        </van-checkbox-group>
        <select v-model.number="supplierId" class="select">
          <option v-for="supplier in suppliers" :key="supplier.id" :value="supplier.id">{{ supplier.name }}</option>
        </select>
        <van-field v-model="promisedDate" label="计划交期" placeholder="YYYY-MM-DD" />
        <van-button type="primary" block @click="generatePlan">生成计划单</van-button>
      </div>
    </van-popup>

    <van-popup v-model:show="showDetail" position="bottom" round style="height: 70%">
      <div v-if="detail" class="form">
        <h3>{{ detail.code }} · {{ detail.status }}</h3>
        <!-- PC 端计划明细：固定列宽表格 -->
        <div v-if="isPC" class="pc-table-wrap">
          <table class="pc-table">
            <thead>
              <tr>
                <th>物料</th>
                <th style="width:110px" class="pc-num">数量</th>
                <th style="width:120px" class="pc-num">单价</th>
                <th style="width:120px" class="pc-num">金额</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="item in detail.items" :key="item.id">
                <td class="ellipsis">{{ item.material_name }}</td>
                <td class="pc-num">{{ item.qty }}</td>
                <td class="pc-num">{{ item.unit_price }}</td>
                <td class="pc-num">{{ item.amount }}</td>
              </tr>
            </tbody>
          </table>
        </div>
        <div v-else>
          <van-cell
            v-for="item in detail.items"
            :key="item.id"
            :title="`${item.material_name} x ${item.qty}`"
            :label="`单价 ${item.unit_price} · 金额 ${item.amount}`"
          />
        </div>
        <p class="hint">来源请购单：{{ detail.source_request_ids }}</p>
      </div>
    </van-popup>

    <van-dialog v-model:show="showToken" title="供应商令牌链接" :show-cancel-button="false" close-on-click-overlay>
      <div class="token-box">
        <p>{{ tokenUrl }}</p>
        <van-button size="small" type="primary" @click="copyToken">复制链接</van-button>
      </div>
    </van-dialog>
  </div>
</template>

<style scoped>
.page { padding: 12px; }
.toolbar { display: flex; gap: 8px; margin: 10px 0; }
.row-actions { display: flex; gap: 8px; margin: 6px 0; }
.form { padding: 16px; }
.select { width: 100%; padding: 8px; margin: 10px 0; border: 1px solid #dcdee0; border-radius: 4px; }
.hint { color: #969799; font-size: 12px; line-height: 1.6; }
.token-box { padding: 16px; word-break: break-all; }
.pc-empty { text-align: center; color: #969799; padding: 24px 0; }
</style>
