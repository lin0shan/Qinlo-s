<script setup lang="ts">
import { apiJson, isQueuedResult, submitJson } from '../../../utils/request'
import { focusFirstError, requiredRule, numberRule, type FormFailedInfo, type FormRuleMap } from '../../../utils/formRules'
import { usePageState } from '../../../composables/usePageState'
import { confirmDanger } from '../../../composables/useDangerAction'

type TagType = 'default' | 'primary' | 'success' | 'warning' | 'danger'
import { ref, onMounted } from 'vue'
import { useLayout } from '../../../composables/useLayout'
import AppState from '../../../components/AppState.vue'

const { state: pageState, error: pageError, run: runPage } = usePageState()
const API = '/api/v1/contract'

interface Contract {
  id: number; code: string; party_a: string; party_b: string
  amount: number; start_date: string | null; end_date: string | null
  work_order_id: number | null; work_order_code: string
  status: string; file_path: string; remark: string
  days_until_expiry: number | null; created_at: string | null
}

interface WorkOrderOption { id: number; code: string; title: string; status: string }

const contracts = ref<Contract[]>([])
const total = ref(0)
const page = ref(1)
const loading = ref(false)
const refreshing = ref(false)
const showForm = ref(false)
const editingId = ref<number | null>(null)
const formRef = ref<{ scrollToField?: (name: string) => void; submit?: () => void } | null>(null)
const keyword = ref('')
const statusFilter = ref('')

const workOrders = ref<WorkOrderOption[]>([])

const form = ref({
  code: '', party_a: '', party_b: '',
  amount: 0, start_date: '', end_date: '',
  work_order_id: null as number | null, remark: '',
})
const formFile = ref<File | null>(null)

const statusOptions = ['草稿', '生效中', '已完成', '已终止']

const rules: FormRuleMap = {
  code: [requiredRule('请填写合同编号')],
  party_a: [requiredRule('请填写甲方')],
  party_b: [requiredRule('请填写乙方')],
  amount: [numberRule('合同金额必须为非负数字', { min: 0 })],
  start_date: [requiredRule('请选择开始日期')],
  end_date: [requiredRule('请选择结束日期')],
}

function onFormFailed(info: FormFailedInfo) {
  focusFirstError(formRef, info)
}

async function fetchContracts(showRefresh = false) {
  if (showRefresh) refreshing.value = true
  await runPage(async () => {
    const params = new URLSearchParams({ page: String(page.value), page_size: '20' })
    if (keyword.value) params.set('keyword', keyword.value)
    if (statusFilter.value) params.set('status', statusFilter.value)
    const data = await apiJson<{ items: Contract[]; total: number }>(`${API}/contracts?${params}`, { silent: true })
    contracts.value = data.items || []
    total.value = data.total || 0
    return data
  }, { isEmpty: data => !data?.items?.length })
  refreshing.value = false
}

function onRefresh() { page.value = 1; fetchContracts(true) }

async function onLoad() {
  if (loading.value || contracts.value.length >= total.value) return
  page.value++
  loading.value = true
  await fetchContracts()
  loading.value = false
}

async function openCreate() {
  editingId.value = null
  formFile.value = null
  form.value = {
    code: '', party_a: '', party_b: '',
    amount: 0, start_date: new Date().toISOString().substring(0, 10), end_date: '',
    work_order_id: null, remark: '',
  }
  await loadWorkOrders()
  showForm.value = true
}

async function openEdit(row: Contract) {
  editingId.value = row.id
  form.value = {
    code: row.code, party_a: row.party_a, party_b: row.party_b,
    amount: row.amount,
    start_date: row.start_date?.substring(0, 10) || '',
    end_date: row.end_date?.substring(0, 10) || '',
    work_order_id: row.work_order_id,
    remark: row.remark,
  }
  await loadWorkOrders()
  showForm.value = true
}

async function loadWorkOrders() {
  const data = await apiJson<{ items: WorkOrderOption[] }>(`${API}/work-orders`, { silent: true })
  workOrders.value = data.items || []
}

async function saveContract() {
  const url = editingId.value ? `${API}/contracts/${editingId.value}` : `${API}/contracts`
  const method = editingId.value ? 'PUT' : 'POST'
  const data = await submitJson<Contract>(url, {
    method, headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(form.value),
    successMessage: editingId.value ? '合同更新成功' : '合同创建成功',
  })
  if (isQueuedResult(data) || !data) return
  /* 保存成功后如有附件则上传（文件禁止离线入队） */
  const targetId = editingId.value || data.id
  if (formFile.value && targetId) {
    const fd = new FormData()
    fd.append('file', formFile.value)
    await submitJson(`${API}/contracts/${targetId}/upload`, {
      method: 'POST', body: fd, offlineQueue: false,
    })
  }
  showForm.value = false
  await fetchContracts()
}

function onFormFileChange(e: Event) {
  const input = e.target as HTMLInputElement
  formFile.value = input.files?.[0] || null
}

async function deleteContract(id: number, code: string) {
  if (!await confirmDanger({ level: 'high', title: '删除合同', message: `确定删除合同「${code}」？`, confirmText: '删除' })) return
  const data = await submitJson(`${API}/contracts/${id}`, { method: 'DELETE', successMessage: '删除成功' })
  if (isQueuedResult(data) || !data) return
  await fetchContracts()
}

async function changeStatus(row: Contract, newStatus: string) {
  const data = await submitJson(`${API}/contracts/${row.id}`, {
    method: 'PUT', headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ status: newStatus }), successMessage: `状态已变更为${newStatus}`,
  })
  if (isQueuedResult(data) || !data) return
  await fetchContracts()
}

async function uploadFile(contractId: number) {
  const input = document.createElement('input')
  input.type = 'file'
  input.accept = '.pdf,.doc,.docx,.xls,.xlsx,.txt'
  input.onchange = async (e) => {
    const file = (e.target as HTMLInputElement).files?.[0]
    if (!file) return
    const formData = new FormData()
    formData.append('file', file)
    const data = await submitJson(`${API}/contracts/${contractId}/upload`, {
      method: 'POST', body: formData, offlineQueue: false, successMessage: '附件上传成功',
    })
    if (!data) return
    await fetchContracts()
  }
  input.click()
}

function openFile(path: string) {
  if (path) window.open(path, '_blank')
}

function statusType(status: string): TagType {
  if (status === '生效中') return 'success'
  if (status === '已完成') return 'primary'
  if (status === '已终止') return 'danger'
  return 'default'
}

function expiryStyle(row: Contract): string {
  if (!row.days_until_expiry) return ''
  if (row.days_until_expiry < 0) return 'color:#ee0a24'
  if (row.days_until_expiry <= 30) return 'color:#ff976a'
  return ''
}

function daysLabel(row: Contract): string {
  if (row.days_until_expiry === null || row.days_until_expiry === undefined) return '-'
  if (row.days_until_expiry < 0) return `已过期${Math.abs(row.days_until_expiry)}天`
  return `${row.days_until_expiry}天`
}

const { isPC } = useLayout()

onMounted(() => fetchContracts())
</script>

<template>
  <div class="page">
    <van-nav-bar title="合同管理" fixed placeholder />
    <van-button type="primary" block @click="openCreate" style="margin:8px 16px">新建合同</van-button>

    <!-- 筛选栏 -->
    <div class="filter-bar">
      <van-search v-model="keyword" placeholder="搜索编号/甲方/乙方" @search="onRefresh" />
      <div class="status-filters">
        <van-button size="small" :type="!statusFilter ? 'primary' : 'default'" @click="statusFilter='';onRefresh()">全部</van-button>
        <van-button v-for="s in statusOptions" :key="s" size="small" :type="statusFilter===s?'primary':'default'" @click="statusFilter=s;onRefresh()">{{ s }}</van-button>
      </div>
    </div>

    <AppState :state="pageState" :error="pageError" empty-text="暂无合同" @retry="fetchContracts">
    <van-pull-refresh v-model="refreshing" @refresh="onRefresh" success-text="刷新成功">
      <van-list v-model:loading="loading" :finished="contracts.length >= total" finished-text="没有更多了" @load="onLoad">

        <!-- PC 表格视图 -->
        <div v-if="isPC" class="data-table-wrap">
          <table class="data-table">
            <thead>
              <tr>
                <th style="width:4%">#</th>
                <th style="width:10%">合同编号</th>
                <th>甲方</th>
                <th>乙方</th>
                <th style="width:8%">金额</th>
                <th style="width:8%">开始</th>
                <th style="width:8%">结束</th>
                <th style="width:6%">到期</th>
                <th style="width:6%">状态</th>
                <th style="width:12%">操作</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="(row, idx) in contracts" :key="row.id">
                <td>{{ idx + 1 }}</td>
                <td><code class="cell-code">{{ row.code }}</code></td>
                <td>{{ row.party_a }}</td>
                <td>{{ row.party_b }}</td>
                <td class="num-cell">{{ row.amount.toFixed(2) }}</td>
                <td>{{ row.start_date?.substring(0, 10) || '-' }}</td>
                <td>{{ row.end_date?.substring(0, 10) || '-' }}</td>
                <td :style="expiryStyle(row)">{{ daysLabel(row) }}</td>
                <td><van-tag :type="statusType(row.status)" size="medium">{{ row.status }}</van-tag></td>
                <td class="action-cell">
                  <van-button size="mini" type="primary" @click="openEdit(row)">编辑</van-button>
                  <van-button size="mini" @click="openFile(row.file_path)" :disabled="!row.file_path">附件</van-button>
                  <van-button size="mini" @click="uploadFile(row.id)">上传</van-button>
                  <van-dropdown-menu v-if="row.status!=='已完成'&&row.status!=='已终止'">
                    <van-dropdown-item title="流转" :options="statusOptions.filter(s=>s!==row.status).map(s=>({text:s,value:s}))" @change="(v:any)=>changeStatus(row,v.value)" />
                  </van-dropdown-menu>
                  <van-button size="mini" type="danger" @click="deleteContract(row.id, row.code)">删除</van-button>
                </td>
              </tr>
            </tbody>
          </table>
        </div>

        <!-- 移动端卡片视图 -->
        <template v-else>
        <van-card v-for="(row, idx) in contracts" :key="row.id" :title="`${idx + 1}. ${row.code}`">
          <template #desc>
            <span>{{ row.party_a }} | {{ row.party_b }}</span>
          </template>
          <template #tags>
            <van-tag :type="statusType(row.status)">{{ row.status }}</van-tag>
            <span :style="expiryStyle(row)" style="margin-left:8px;font-size:12px">{{ daysLabel(row) }}</span>
          </template>
          <template #price>
            <span style="font-weight:700;font-size:16px">{{ row.amount.toFixed(2) }}</span>
          </template>
          <template #footer>
            <van-button size="mini" type="primary" @click="openEdit(row)">编辑</van-button>
            <van-button size="mini" @click="uploadFile(row.id)">上传</van-button>
            <van-button v-if="row.file_path" size="mini" @click="openFile(row.file_path)">附件</van-button>
            <van-dropdown-menu v-if="row.status!=='已完成'&&row.status!=='已终止'">
              <van-dropdown-item title="流转" :options="statusOptions.filter(s=>s!==row.status).map(s=>({text:s,value:s}))" @change="(v:any)=>changeStatus(row,v.value)" />
            </van-dropdown-menu>
            <van-button size="mini" type="danger" @click="deleteContract(row.id, row.code)">删除</van-button>
          </template>
        </van-card>
        </template>
      </van-list>
    </van-pull-refresh>
    </AppState>

    <!-- 新建/编辑合同弹窗 -->
    <van-popup v-model:show="showForm" position="bottom" round class="popup-form">
      <van-nav-bar :title="editingId ? '编辑合同' : '新建合同'" left-text="取消" @click-left="showForm = false" />
      <div class="popup-form-body">
        <van-form ref="formRef" @submit="saveContract" @failed="onFormFailed">
          <van-field v-model="form.code" label="合同编号" placeholder="如 HT20260809001" :rules="rules.code" />
          <van-field v-model="form.party_a" label="甲方" placeholder="甲方名称" :rules="rules.party_a" />
          <van-field v-model="form.party_b" label="乙方" placeholder="乙方名称" :rules="rules.party_b" />
          <van-field v-model="form.amount" label="合同金额" type="number" :rules="rules.amount" />
          <van-field v-model="form.start_date" label="开始日期" type="date" :rules="rules.start_date" />
          <van-field v-model="form.end_date" label="结束日期" type="date" :rules="rules.end_date" />
          <van-field v-model="form.remark" label="备注" placeholder="选填" />

          <div class="section-title">关联工单</div>
          <van-field label="工单">
            <template #input>
              <select v-model="form.work_order_id" class="van-select">
                <option :value="null">不关联</option>
                <option v-for="wo in workOrders" :key="wo.id" :value="wo.id">{{ wo.code }} | {{ wo.title }}</option>
              </select>
            </template>
          </van-field>

          <div class="section-title">合同附件</div>
          <input type="file" accept=".pdf,.doc,.docx,.xls,.xlsx,.txt" @change="onFormFileChange" class="file-input" aria-label="选择合同附件" />
          <div v-if="formFile" style="font-size:12px;color:var(--color-primary);padding:4px 0">{{ formFile.name }}</div>
        </van-form>
      </div>
      <div class="popup-form-footer">
        <van-button plain @click="showForm = false">取消</van-button>
        <van-button type="primary" @click="formRef?.submit?.()">{{ editingId ? '保存修改' : '创建合同' }}</van-button>
      </div>
    </van-popup>
  </div>
</template>

<style scoped>
.filter-bar { padding: 0 8px; background: #fff; }
.status-filters { display: flex; gap: 6px; padding: 0 12px 8px; flex-wrap: wrap; }

.data-table-wrap { overflow-x: auto; }
.data-table {
  width: 100%; table-layout: auto; border-collapse: collapse;
  font-size: 13px; background: #fff; border: 1px solid #d8d8d8; border-radius: 8px; overflow: hidden;
}
.data-table th {
  background: #f5f7fa; color: #555; font-weight: 600; padding: 10px 8px;
  text-align: left; white-space: nowrap; border: 1px solid #e0e0e0;
}
.data-table td { padding: 8px; border: 1px solid #e9e9e9; vertical-align: middle; }
.cell-code {
  display: inline-block; font-size: 12px; background: #f5f5f5;
  padding: 2px 6px; border-radius: 3px; letter-spacing: 0.5px;
}
.data-table tbody tr:nth-child(even) { background: #fafbfc; }
.data-table tbody tr:hover { background: #edf4ff; }
.num-cell { text-align: right; font-variant-numeric: tabular-nums; }
.action-cell { display: flex; gap: 4px; flex-wrap: wrap; white-space: nowrap; }

.van-select {
  flex: 1; border: none; background: #f5f5f5; padding: 6px 10px; border-radius: 4px; font-size: 14px;
}
.section-title { font-weight: 600; font-size: 14px; padding: 12px 0 8px; }
.file-input { padding: 8px 0; font-size: 13px; }
</style>