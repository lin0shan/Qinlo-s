<script setup lang="ts">
import { apiJson, isQueuedResult, submitJson, toAbsoluteUrl } from '../../../utils/request'
import { usePageState } from '../../../composables/usePageState'
import { confirmDanger } from '../../../composables/useDangerAction'
import { useLayout } from '../../../composables/useLayout'
import StatusBadge from '../../../components/StatusBadge.vue'
import StatusProgress from '../../../components/StatusProgress.vue'

import { ref, onMounted } from 'vue'
import { showToast } from 'vant'
import AppState from '../../../components/AppState.vue'

const { state: pageState, error: pageError, run: runPage } = usePageState()
const API = '/api/v1/settlement'
const { isPC } = useLayout()
const STATEMENT_STEPS = ['生成', '已发送', '已确认', '差异处理中', '已锁定', '已付款']

interface StatementItem {
  id: number; source_type: string; source_id: number | null
  description: string; amount: number; remark: string
}
interface Statement {
  id: number; code: string; supplier_id: number; supplier_name: string
  period: string; goods_amount: number; adjustment_amount: number
  final_amount: number; invoice_amount: number; diff: number
  status: string; confirmed_at: string | null; locked_at: string | null
  remark: string; items: StatementItem[]; created_at: string | null
}

const statements = ref<Statement[]>([])
const total = ref(0)
const page = ref(1)
const loading = ref(false)
const period = ref('')
const statusFilter = ref('')

const showGenerate = ref(false)
const genPeriod = ref('')
const genSupplier = ref('')

const detail = ref<Statement | null>(null)
const showDetail = ref(false)
const adjustment = ref({ source_type: '退货', amount: 0, description: '' })
const diffForm = ref({ invoice_amount: 0, diff_reason: '' })
const tokenUrl = ref('')

async function fetchStatements() {
  await runPage(async () => {
    const params = new URLSearchParams({ page: String(page.value), page_size: '20' })
    if (period.value) params.set('period', period.value)
    if (statusFilter.value) params.set('status', statusFilter.value)
    const data = await apiJson<{ items: Statement[]; total: number }>(`${API}/statements?${params}`, { silent: true })
    statements.value = data.items || []
    total.value = data.total || 0
    return data
  }, { isEmpty: data => !data?.items?.length })
}

async function generate() {
  if (!genPeriod.value) {
    showToast('请输入对账周期')
    return
  }
  const body: Record<string, unknown> = { period: genPeriod.value }
  if (genSupplier.value) body.supplier_id = Number(genSupplier.value)
  const data = await submitJson<Statement[]>(`${API}/statements/generate`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  })
  if (isQueuedResult(data) || !data) return
  showToast(`生成 ${data.length} 张对账单`)
  showGenerate.value = false
  await fetchStatements()
}

async function openDetail(s: Statement) {
  detail.value = await apiJson<Statement>(`${API}/statements/${s.id}`, { silent: true })
  diffForm.value = {
    invoice_amount: detail.value?.final_amount || 0,
    diff_reason: '',
  }
  tokenUrl.value = ''
  showDetail.value = true
}

async function addAdjustment() {
  if (!detail.value) return
  if (adjustment.value.amount >= 0) {
    showToast('调整金额须为负数')
    return
  }
  const data = await submitJson<Statement>(`${API}/statements/${detail.value.id}/adjustments`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(adjustment.value),
    successMessage: '调整项已添加',
  })
  if (isQueuedResult(data) || !data) return
  detail.value = data
}

async function handleDiff() {
  if (!detail.value) return
  const data = await submitJson<Statement>(`${API}/statements/${detail.value.id}/diff`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(diffForm.value),
    successMessage: '差异处理完成',
  })
  if (isQueuedResult(data) || !data) return
  detail.value = data
}

async function lockStatement() {
  if (!detail.value) return
  if (!await confirmDanger({
    level: 'high', title: '锁定对账单', message: '锁定后不可修改，确认继续？', confirmText: '锁定',
  })) return
  const data = await submitJson<Statement>(`${API}/statements/${detail.value.id}/lock`, {
    method: 'POST', successMessage: '已锁定',
  })
  if (isQueuedResult(data) || !data) return
  detail.value = data
}

async function sendStatement() {
  if (!detail.value) return
  const data = await submitJson<{ url: string }>(`${API}/statements/${detail.value.id}/send`, {
    method: 'POST', successMessage: '已生成令牌链接',
  })
  if (isQueuedResult(data) || !data) return
  tokenUrl.value = toAbsoluteUrl(data.url)
}

function copyToken() {
  if (!tokenUrl.value) return
  navigator.clipboard.writeText(tokenUrl.value).then(() => showToast('链接已复制'))
}

onMounted(fetchStatements)
</script>

<template>
  <div class="page">
    <van-nav-bar title="供应商对账" fixed placeholder />

    <AppState :state="pageState" :error="pageError" empty-text="暂无对账单" @retry="fetchStatements">
    <van-search v-model="period" placeholder="对账周期 YYYY-MM" @search="fetchStatements" />
    <div class="filters">
      <van-button size="small" @click="fetchStatements">查询</van-button>
      <van-button size="small" type="primary" @click="showGenerate = true">生成对账单</van-button>
    </div>

    <!-- PC 端对账单列表 -->
    <div v-if="isPC" class="pc-table-wrap">
      <table class="pc-table">
        <thead>
          <tr>
            <th style="width:14%">对账单号</th>
            <th>供应商</th>
            <th style="width:10%">周期</th>
            <th style="width:11%" class="pc-num">对账金额</th>
            <th style="width:11%" class="pc-num">发票金额</th>
            <th style="width:9%" class="pc-num">差异</th>
            <th style="width:9%">状态</th>
            <th style="width:8%">操作</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="s in statements" :key="s.id">
            <td class="ellipsis">{{ s.code }}</td>
            <td class="ellipsis">{{ s.supplier_name }}</td>
            <td class="ellipsis">{{ s.period }}</td>
            <td class="pc-num">{{ s.final_amount }}</td>
            <td class="pc-num">{{ s.invoice_amount }}</td>
            <td class="pc-num">{{ s.diff }}</td>
            <td>
              <StatusBadge :status="s.status" />
            </td>
            <td><van-button size="mini" type="primary" plain @click="openDetail(s)">详情</van-button></td>
          </tr>
          <tr v-if="statements.length === 0"><td colspan="8" class="pc-empty">暂无对账单</td></tr>
        </tbody>
      </table>
    </div>
    <div v-else>
      <van-list v-model:loading="loading" :finished="true">
        <van-cell
          v-for="s in statements"
          :key="s.id"
          :title="`${s.code} · ${s.supplier_name}`"
          :label="`周期 ${s.period} · 金额 ${s.final_amount} · 差异 ${s.diff}`"
          is-link
          @click="openDetail(s)"
        >
          <template #value>
            <van-tag :type="s.status === '已付款' ? 'success' : s.status === '已锁定' ? 'primary' : 'default'">
              {{ s.status }}
            </van-tag>
          </template>
        </van-cell>
      </van-list>
      <van-empty v-if="!loading && statements.length === 0" description="暂无对账单" />
    </div>

    </AppState>

    <!-- 生成弹窗 -->
    <van-popup v-model:show="showGenerate" position="bottom" round style="height: 40%">
      <div class="popup-body">
        <h3>按月生成对账单</h3>
        <van-field v-model="genPeriod" label="对账周期" placeholder="YYYY-MM" />
        <van-field v-model="genSupplier" label="供应商ID" placeholder="留空则全部" type="digit" />
        <van-button block type="primary" @click="generate">生成</van-button>
      </div>
    </van-popup>

    <!-- 详情弹窗 -->
    <van-popup v-model:show="showDetail" position="bottom" round style="height: 85%">
      <div class="popup-body" v-if="detail">
        <h3>{{ detail.code }} · {{ detail.supplier_name }} · <StatusBadge :status="detail.status" /></h3>
        <StatusProgress :steps="STATEMENT_STEPS" :current="detail.status" />
        <p class="summary">
          入库 {{ detail.goods_amount }} / 调整 {{ detail.adjustment_amount }} /
          对账 {{ detail.final_amount }} / 发票 {{ detail.invoice_amount }} / 差异 {{ detail.diff }}
        </p>

        <!-- PC 端对账明细表格 -->
        <div v-if="isPC" class="detail-title">明细（{{ detail.items.length }} 项）</div>
        <div v-if="isPC" class="pc-table-wrap">
          <table class="pc-table">
            <thead>
              <tr>
                <th style="width:100px">来源</th>
                <th>摘要</th>
                <th style="width:22%">备注</th>
                <th style="width:120px" class="pc-num">金额</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="item in detail.items" :key="item.id">
                <td class="ellipsis">{{ item.source_type }}</td>
                <td class="ellipsis">{{ item.description }}</td>
                <td class="ellipsis">{{ item.remark }}</td>
                <td class="pc-num">{{ item.amount }}</td>
              </tr>
            </tbody>
          </table>
        </div>
        <van-cell-group v-else title="明细">
          <van-cell
            v-for="item in detail.items"
            :key="item.id"
            :title="`${item.source_type} · ${item.description}`"
            :value="item.amount"
          />
        </van-cell-group>

        <div v-if="detail.status !== '已锁定' && detail.status !== '已付款'" class="actions">
          <van-cell-group title="添加退货/扣款">
            <van-field v-model="adjustment.source_type" label="类型" placeholder="退货/扣款" />
            <van-field v-model.number="adjustment.amount" label="金额" type="number" placeholder="负数" />
            <van-field v-model="adjustment.description" label="摘要" placeholder="摘要" />
            <van-button size="small" @click="addAdjustment">添加调整项</van-button>
          </van-cell-group>

          <van-cell-group title="差异处理">
            <van-field v-model.number="diffForm.invoice_amount" label="发票金额" type="number" />
            <van-field v-model="diffForm.diff_reason" label="差异原因" placeholder="差异>0.01时必填" />
            <van-button size="small" @click="handleDiff">处理差异</van-button>
          </van-cell-group>

          <van-button block size="small" @click="sendStatement">生成令牌链接</van-button>
          <div v-if="tokenUrl" class="token-row">
            <span class="token-text">{{ tokenUrl }}</span>
            <van-button size="mini" @click="copyToken">复制</van-button>
          </div>
          <van-button block type="primary" size="small" @click="lockStatement">锁定对账单</van-button>
        </div>
        <StatusBadge v-else :status="detail.status" />
      </div>
    </van-popup>
  </div>
</template>

<style scoped>
.page { padding-bottom: 20px; }
.filters { display: flex; gap: 8px; padding: 8px 16px; }
.popup-body { padding: 16px; }
.summary { font-size: 13px; color: #646566; line-height: 1.6; }
.actions { margin-top: 12px; display: flex; flex-direction: column; gap: 10px; }
.token-row { display: flex; align-items: center; gap: 8px; }
.token-text { flex: 1; font-size: 12px; word-break: break-all; color: #1989fa; }
.detail-title { font-weight: 600; font-size: 14px; margin: 14px 0 4px; }
.pc-empty { text-align: center; color: #969799; padding: 24px 0; }
</style>
