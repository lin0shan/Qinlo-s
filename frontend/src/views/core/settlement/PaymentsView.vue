<script setup lang="ts">
import { apiJson, apiRequest, isQueuedResult, submitJson } from '../../../utils/request'
import { usePageState } from '../../../composables/usePageState'
import { confirmDanger } from '../../../composables/useDangerAction'

import { ref, onMounted } from 'vue'
import { showToast } from 'vant'
import { useLayout } from '../../../composables/useLayout'
import AppState from '../../../components/AppState.vue'

type TagType = 'default' | 'primary' | 'success' | 'warning' | 'danger'

const { state: pageState, error: pageError, run: runPage } = usePageState()
const API = '/api/v1/settlement'
const { isPC } = useLayout()

interface ApprovalStep {
  step_no: number; approver_id: number | null; approver_source: string
  status: string; comment: string; acted_at: string | null
}
interface ApprovalInstance {
  id: number; status: string; current_step: number; steps: ApprovalStep[]
}
interface Payment {
  id: number; code: string; statement_id: number; supplier_id: number
  supplier_name: string; amount: number; due_date: string | null
  status: string; payment_no: string; reject_reason: string; remark: string
  created_at: string | null; approval: ApprovalInstance | null
}
interface LedgerItem {
  code: string; supplier_name: string; amount: number; status: string
  due_date: string | null; overdue: boolean; payment_no: string
}
interface DiffItem {
  code: string; period: string; supplier_name: string; final_amount: number
  invoice_amount: number; diff: number; status: string; remark: string
}

const payments = ref<Payment[]>([])
const ledger = ref<LedgerItem[]>([])
const differences = ref<DiffItem[]>([])
const activeTab = ref('payments')
const loading = ref(false)

const showCreate = ref(false)
const createForm = ref({ statement_id: 0, remark: '' })
const executeForm = ref({ payment_id: 0, payment_no: '' })
const showExecute = ref(false)

function statusType(status: string): TagType {
  const map: Record<string, TagType> = {
    '待审批': 'warning', '已批准': 'primary', '已执行': 'success', '已驳回': 'danger',
  }
  return map[status] || 'default'
}

async function fetchData() {
  await runPage(async () => {
    const [pd, ld, dd] = await Promise.all([
      apiJson<{ items: Payment[] }>(`${API}/payments`, { silent: true }),
      apiJson<{ items: LedgerItem[] }>(`${API}/reports/payable-ledger`, { silent: true }),
      apiJson<{ items: DiffItem[] }>(`${API}/reports/difference-analysis`, { silent: true }),
    ])
    const base = pd.items || []
    // 并行拉取每笔付款的审批实例
    const approvals = await Promise.all(base.map(pay =>
      apiJson<ApprovalInstance | null>(`/api/v1/approval/instances/doc/payment_request/${pay.id}`, { silent: true })
        .catch(() => null),
    ))
    payments.value = base.map((pay, i) => ({ ...pay, approval: approvals[i] }))
    ledger.value = ld.items || []
    differences.value = dd.items || []
    return pd
  }, { isEmpty: data => !data?.items?.length })
}

async function createPayment() {
  if (!createForm.value.statement_id) {
    showToast('请输入对账单ID')
    return
  }
  const data = await submitJson(`${API}/payments?statement_id=${createForm.value.statement_id}`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ remark: createForm.value.remark }),
    successMessage: '付款申请已创建',
  })
  if (isQueuedResult(data) || !data) return
  showCreate.value = false
  await fetchData()
}

async function approve(p: Payment, approved: boolean) {
  let reason = ''
  if (!approved) {
    if (!await confirmDanger({ level: 'medium', title: '驳回申请', message: '确认驳回该付款申请？' })) return
    // 后端要求驳回原因非空，使用默认原因
    reason = '审批人驳回'
  }
  const data = await submitJson(`${API}/payments/${p.id}/approve`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ approved, reject_reason: reason }),
    successMessage: approved ? '已批准' : '已驳回',
  })
  if (isQueuedResult(data) || !data) return
  await fetchData()
}

async function execute() {
  const data = await submitJson(`${API}/payments/${executeForm.value.payment_id}/execute`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ payment_no: executeForm.value.payment_no }),
    successMessage: '付款已登记',
  })
  if (isQueuedResult(data) || !data) return
  showExecute.value = false
  await fetchData()
}

async function exportReport() {
  const res = await apiRequest(`${API}/reports/export`, { offlineQueue: false })
  if (!res.ok || !navigator.onLine) { showToast('导出失败，请检查网络'); return }
  const blob = await res.blob()
  const url = URL.createObjectURL(blob)
  const a = document.createElement('a')
  a.href = url
  a.download = 'settlement_report.xlsx'
  a.click()
  URL.revokeObjectURL(url)
}

onMounted(fetchData)
</script>

<template>
  <div class="page" :class="{ pc: isPC }">
    <van-nav-bar title="对账结算工作台" fixed placeholder>
      <template #right>
        <van-button size="mini" @click="exportReport">导出报表</van-button>
      </template>
    </van-nav-bar>

    <AppState :state="pageState" :error="pageError" empty-text="暂无付款申请" @retry="fetchData">
    <van-tabs v-model:active="activeTab">
      <van-tab title="付款申请" name="payments">
        <van-button size="small" type="primary" class="new-btn" @click="showCreate = true">新建付款申请</van-button>
        <!-- PC 端付款申请列表 -->
        <div v-if="isPC" class="pc-table-wrap">
          <table class="pc-table">
            <thead>
              <tr>
                <th style="width:13%">申请单号</th>
                <th>供应商</th>
                <th style="width:11%" class="pc-num">金额</th>
                <th style="width:11%">到期日</th>
                <th style="width:12%">审批进度</th>
                <th style="width:9%">状态</th>
                <th style="width:18%">操作</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="p in payments" :key="p.id">
                <td class="ellipsis">{{ p.code }}</td>
                <td class="ellipsis">{{ p.supplier_name }}</td>
                <td class="pc-num">{{ p.amount }}</td>
                <td class="ellipsis">{{ p.due_date || '—' }}</td>
                <td class="ellipsis">{{ p.approval ? '第' + p.approval.current_step + '级(' + (p.approval.steps.find(s => s.step_no === p.approval!.current_step)?.approver_source || '—') + ')' : '—' }}</td>
                <td><van-tag :type="statusType(p.status)">{{ p.status }}</van-tag></td>
                <td>
                  <template v-if="p.status === '待审批'">
                    <van-button size="mini" type="primary" @click="approve(p, true)">批准</van-button>
                    <van-button size="mini" @click="approve(p, false)" style="margin-left:6px">驳回</van-button>
                  </template>
                  <van-button v-else-if="p.status === '已批准'" size="mini" type="success" @click="executeForm = { payment_id: p.id, payment_no: '' }; showExecute = true">执行付款</van-button>
                </td>
              </tr>
              <tr v-if="payments.length === 0"><td colspan="7" class="pc-empty">暂无付款申请</td></tr>
            </tbody>
          </table>
        </div>
        <div v-else>
          <van-cell
            v-for="p in payments"
            :key="p.id"
            :title="`${p.code} · ${p.supplier_name}`"
            :label="`金额 ${p.amount} · 到期 ${p.due_date || '—'}${p.approval ? ' · 审批第' + p.approval.current_step + '级(' + (p.approval.steps.find(s => s.step_no === p.approval!.current_step)?.approver_source || '—') + ')' : ''}`"
          >
            <template #value>
              <van-tag :type="statusType(p.status)">{{ p.status }}</van-tag>
            </template>
          </van-cell>
          <div class="action-row" v-for="p in payments.filter(x => x.status === '待审批')" :key="'a' + p.id">
            <span>{{ p.code }}</span>
            <van-button size="mini" type="primary" @click="approve(p, true)">批准</van-button>
            <van-button size="mini" @click="approve(p, false)">驳回</van-button>
          </div>
          <div class="action-row" v-for="p in payments.filter(x => x.status === '已批准')" :key="'e' + p.id">
            <span>{{ p.code }}</span>
            <van-button size="mini" type="success" @click="executeForm = { payment_id: p.id, payment_no: '' }; showExecute = true">执行付款</van-button>
          </div>
          <van-empty v-if="!loading && payments.length === 0" description="暂无付款申请" />
        </div>
      </van-tab>

      <van-tab title="应付台账" name="ledger">
        <!-- PC 端应付台账表格 -->
        <div v-if="isPC" class="pc-table-wrap">
          <table class="pc-table">
            <thead>
              <tr>
                <th style="width:18%">单号</th>
                <th>供应商</th>
                <th style="width:14%" class="pc-num">金额</th>
                <th style="width:13%">到期日</th>
                <th style="width:16%">付款流水号</th>
                <th style="width:10%">状态</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="l in ledger" :key="l.code">
                <td class="ellipsis">{{ l.code }}</td>
                <td class="ellipsis">{{ l.supplier_name }}</td>
                <td class="pc-num">{{ l.amount }}</td>
                <td class="ellipsis">{{ l.due_date || '—' }}</td>
                <td class="ellipsis">{{ l.payment_no }}</td>
                <td>
                  <van-tag :type="l.overdue ? 'danger' : l.status === '已执行' ? 'success' : 'default'">
                    {{ l.overdue ? '逾期' : l.status }}
                  </van-tag>
                </td>
              </tr>
              <tr v-if="ledger.length === 0"><td colspan="6" class="pc-empty">暂无台账</td></tr>
            </tbody>
          </table>
        </div>
        <div v-else>
          <van-cell
            v-for="l in ledger"
            :key="l.code"
            :title="`${l.code} · ${l.supplier_name}`"
            :label="`金额 ${l.amount} · 到期 ${l.due_date || '—'}`"
          >
            <template #value>
              <van-tag :type="l.overdue ? 'danger' : l.status === '已执行' ? 'success' : 'default'">
                {{ l.overdue ? '逾期' : l.status }}
              </van-tag>
            </template>
          </van-cell>
          <van-empty v-if="!loading && ledger.length === 0" description="暂无台账" />
        </div>
      </van-tab>

      <van-tab title="差异分析" name="diff">
        <!-- PC 端差异分析表格 -->
        <div v-if="isPC" class="pc-table-wrap">
          <table class="pc-table">
            <thead>
              <tr>
                <th style="width:14%">单号</th>
                <th>供应商</th>
                <th style="width:10%">周期</th>
                <th style="width:12%" class="pc-num">对账金额</th>
                <th style="width:12%" class="pc-num">发票金额</th>
                <th style="width:10%" class="pc-num">差异</th>
                <th style="width:9%">状态</th>
                <th style="width:13%">备注</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="d in differences" :key="d.code">
                <td class="ellipsis">{{ d.code }}</td>
                <td class="ellipsis">{{ d.supplier_name }}</td>
                <td class="ellipsis">{{ d.period }}</td>
                <td class="pc-num">{{ d.final_amount }}</td>
                <td class="pc-num">{{ d.invoice_amount }}</td>
                <td class="pc-num">{{ d.diff }}</td>
                <td>
                  <van-tag :type="Math.abs(d.diff) > 0.01 ? 'warning' : 'success'">
                    {{ Math.abs(d.diff) > 0.01 ? '有差异' : '一致' }}
                  </van-tag>
                </td>
                <td class="ellipsis">{{ d.remark }}</td>
              </tr>
              <tr v-if="differences.length === 0"><td colspan="8" class="pc-empty">暂无差异数据</td></tr>
            </tbody>
          </table>
        </div>
        <div v-else>
          <van-cell
            v-for="d in differences"
            :key="d.code"
            :title="`${d.code} · ${d.supplier_name}`"
            :label="`对账 ${d.final_amount} · 发票 ${d.invoice_amount} · 差异 ${d.diff}`"
          >
            <template #value>
              <van-tag :type="Math.abs(d.diff) > 0.01 ? 'warning' : 'success'">
                {{ Math.abs(d.diff) > 0.01 ? '有差异' : '一致' }}
              </van-tag>
            </template>
          </van-cell>
          <van-empty v-if="!loading && differences.length === 0" description="暂无差异数据" />
        </div>
      </van-tab>
    </van-tabs>
    </AppState>

    <van-popup v-model:show="showCreate" position="bottom" round style="height: 35%">
      <div class="popup-body">
        <h3>新建付款申请</h3>
        <van-field v-model.number="createForm.statement_id" label="对账单ID" type="digit" placeholder="已锁定对账单ID" />
        <van-field v-model="createForm.remark" label="备注" placeholder="备注" />
        <van-button block type="primary" @click="createPayment">提交申请</van-button>
      </div>
    </van-popup>

    <van-popup v-model:show="showExecute" position="bottom" round style="height: 30%">
      <div class="popup-body">
        <h3>执行付款</h3>
        <van-field v-model="executeForm.payment_no" label="付款流水号" placeholder="流水号" />
        <van-button block type="primary" @click="execute">确认执行</van-button>
      </div>
    </van-popup>
  </div>
</template>

<style scoped>
.page { padding-bottom: 20px; }
.new-btn { margin: 8px 16px; }
.popup-body { padding: 16px; }
.action-row { display: flex; align-items: center; gap: 8px; padding: 6px 16px; font-size: 13px; }
.action-row span { flex: 1; }
.pc-empty { text-align: center; color: #969799; padding: 24px 0; }
</style>
