<script setup lang="ts">
import { apiJson, isQueuedResult, submitJson } from '../../../utils/request'
import { usePageState } from '../../../composables/usePageState'
import { useLayout } from '../../../composables/useLayout'
import { onMounted, ref } from 'vue'
import { useRoute } from 'vue-router'
import AppState from '../../../components/AppState.vue'

const { state: pageState, error: pageError, run: runPage } = usePageState()
const API = '/api/v1/procurement'
const { isPC } = useLayout()
const route = useRoute()
const token = String(route.params.token || '')

type TagType = 'default' | 'primary' | 'success' | 'warning' | 'danger'

interface OrderDetail {
  code: string; collab_status: string; supplier_name: string
  total_amount: number; promised_date: string | null
  items: Array<{ id: number; material_id: number; material_name: string; qty: number; amount: number }>
  deliveries: Array<{ id: number; delivery_no: string; qty: number }>
}
const order = ref<OrderDetail | null>(null)
const changeForm = ref({ request_type: '数量', material_id: 0, requested_qty: 1, requested_date: '', reason: '' })

function statusType(status: string): TagType {
  if (status === '已到货') return 'success'
  if (status === '已取消') return 'danger'
  if (status === '已发货' || status === '部分到货') return 'primary'
  return 'warning'
}

async function load() {
  await runPage(async () => {
    const data = await apiJson<OrderDetail>(`${API}/supplier/token/${token}`, { silent: true, errorMessage: '令牌无效或已过期' })
    order.value = data
    if (data.items?.length) changeForm.value.material_id = data.items[0].material_id
    return data
  })
}

async function act(action: string) {
  const data = await submitJson(`${API}/supplier/token/${token}/${action}`, {
    method: 'POST', successMessage: '操作成功',
  })
  if (isQueuedResult(data) || !data) return
  await load()
}

async function submitChange() {
  const payload: Record<string, unknown> = {
    request_type: changeForm.value.request_type,
    reason: changeForm.value.reason,
  }
  if (changeForm.value.request_type === '数量') {
    payload.material_id = Number(changeForm.value.material_id)
    payload.requested_qty = Number(changeForm.value.requested_qty)
  } else if (changeForm.value.requested_date) {
    payload.requested_date = new Date(changeForm.value.requested_date).toISOString()
  }
  const data = await submitJson(`${API}/supplier/token/${token}/change-requests`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
    successMessage: '变更请求已提交',
  })
  if (isQueuedResult(data) || !data) return
  changeForm.value.reason = ''
}

onMounted(load)
</script>

<template>
  <div class="page">
    <van-nav-bar title="供应商订单协同" />
    <AppState :state="pageState" :error="pageError" empty-text="令牌无效或已过期" @retry="load">
    <div v-if="order" class="card">
      <h3>{{ order.code }}</h3>
      <p>供应商：{{ order.supplier_name }}</p>
      <p>状态：<van-tag :type="statusType(order.collab_status)">{{ order.collab_status }}</van-tag></p>
      <p>金额：{{ order.total_amount }} · 交期：{{ order.promised_date || '未设置' }}</p>

      <h4>订单明细（只读）</h4>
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
            <tr v-for="item in order.items" :key="item.id">
              <td class="ellipsis">{{ item.material_name }}</td>
              <td class="pc-num">{{ item.qty }}</td>
              <td class="pc-num">{{ item.amount }}</td>
            </tr>
          </tbody>
        </table>
      </div>
      <div v-else>
        <van-cell
          v-for="item in order.items"
          :key="item.id"
          :title="item.material_name"
          :value="`${item.qty} 件 / ${item.amount} 元`"
        />
      </div>

      <h4>协同操作</h4>
      <div class="actions">
        <van-button size="small" type="primary" @click="act('accept')">接单回执</van-button>
        <van-button size="small" @click="act('print')">打印标签</van-button>
        <van-button size="small" @click="act('ship')">发货登记</van-button>
      </div>

      <h4>变更请求</h4>
      <p class="hint">供应商不能直接修改订单内容，只能提交变更请求，由采购方处理后生效。</p>
      <!-- PC 端变更请求表单：固定列宽表格 -->
      <div v-if="isPC" class="pc-table-wrap">
        <table class="pc-table">
          <thead>
            <tr>
              <th style="width:120px">变更类型</th>
              <th>物料</th>
              <th style="width:180px">申请数量 / 交期</th>
              <th>变更原因</th>
              <th style="width:110px">操作</th>
            </tr>
          </thead>
          <tbody>
            <tr>
              <td>
                <select v-model="changeForm.request_type" class="pc-input">
                  <option value="数量">数量变更</option>
                  <option value="交期">交期变更</option>
                </select>
              </td>
              <td>
                <select v-if="changeForm.request_type === '数量'" v-model.number="changeForm.material_id" class="pc-input">
                  <option v-for="item in order.items" :key="item.id" :value="item.material_id">{{ item.material_name }}</option>
                </select>
              </td>
              <td>
                <input v-if="changeForm.request_type === '数量'" v-model.number="changeForm.requested_qty" class="pc-input" type="number" min="1" placeholder="申请数量" />
                <input v-if="changeForm.request_type === '交期'" v-model="changeForm.requested_date" class="pc-input" type="date" />
              </td>
              <td><input v-model="changeForm.reason" class="pc-input" placeholder="变更原因" /></td>
              <td><van-button size="mini" type="primary" @click="submitChange">提交变更请求</van-button></td>
            </tr>
          </tbody>
        </table>
      </div>
      <div v-else>
        <select v-model="changeForm.request_type" class="select">
          <option value="数量">数量变更</option>
          <option value="交期">交期变更</option>
        </select>
        <select v-if="changeForm.request_type === '数量'" v-model.number="changeForm.material_id" class="select">
          <option v-for="item in order.items" :key="item.id" :value="item.material_id">{{ item.material_name }}</option>
        </select>
        <input v-if="changeForm.request_type === '数量'" v-model.number="changeForm.requested_qty" class="input" type="number" min="1" placeholder="申请数量" />
        <input v-if="changeForm.request_type === '交期'" v-model="changeForm.requested_date" class="input" type="date" />
        <input v-model="changeForm.reason" class="wide-input" placeholder="变更原因" />
        <van-button size="small" type="primary" @click="submitChange">提交变更请求</van-button>
      </div>
    </div>
    </AppState>
  </div>
</template>

<style scoped>
.page { padding: 12px; }
.card { background: #fff; padding: 16px; border-radius: 8px; }
.actions { display: flex; flex-wrap: wrap; gap: 8px; margin: 10px 0; }
.select, .input, .wide-input { width: 100%; padding: 8px; margin: 6px 0; border: 1px solid #dcdee0; border-radius: 4px; }
.hint { color: #969799; font-size: 12px; }
.empty { text-align: center; color: #969799; margin-top: 80px; }
/* PC 端限制卡片宽度，避免宽屏表单拉伸 */
@media (min-width: 1280px) {
  .card { max-width: 880px; margin: 0 auto; }
}
</style>
