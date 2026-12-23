<script setup lang="ts">
import { apiJson, isQueuedResult, submitJson } from '../../../utils/request'
import { focusFirstError, requiredRule, type FormFailedInfo, type FormRuleMap } from '../../../utils/formRules'
import { usePageState } from '../../../composables/usePageState'
import { confirmDanger } from '../../../composables/useDangerAction'
import { ref, onMounted } from 'vue'
import { showToast } from 'vant'
import { useLayout } from '../../../composables/useLayout'
import AppState from '../../../components/AppState.vue'

const { state: pageState, error: pageError, run: runPage } = usePageState()
const API = '/api/v1/quote'

interface QuoteItem {
  id: number; code: string; customer: string; total_amount: number
  item_count: number; status: string; work_order_id: number | null
  created_at: string | null
}

interface TemplateItem {
  filename: string; industry: string; name: string; items: any[]; item_count: number
}

const quotes = ref<QuoteItem[]>([])
const total = ref(0)
const keyword = ref('')
const filterStatus = ref('')
const page = ref(1)
const loading = ref(false)
const refreshing = ref(false)
const showForm = ref(false)
const editingId = ref<number | null>(null)
const showTemplates = ref(false)
const templates = ref<TemplateItem[]>([])
const formRef = ref<{ scrollToField?: (name: string) => void; submit?: () => void } | null>(null)

const statusOptions = ['', '草稿', '已发送', '已确认', '已拒绝', '已转化']

const form = ref({
  customer: '', requirement: '', total_amount: 0, bom_template_id: null as number | null,
  items: [] as { name: string; spec: string; qty: number; unit_price: number; amount: number }[],
})

const formItem = ref({ name: '', spec: '', qty: 1, unit_price: 0 })

const rules: FormRuleMap = {
  customer: [requiredRule('请填写客户名称')],
}

function onFormFailed(info: FormFailedInfo) {
  focusFirstError(formRef, info)
}

async function fetchQuotes(showRefresh = false) {
  if (showRefresh) refreshing.value = true
  await runPage(async () => {
    const params = new URLSearchParams({ page: String(page.value), page_size: '20' })
    if (keyword.value) params.set('keyword', keyword.value)
    if (filterStatus.value) params.set('status', filterStatus.value)
    const data = await apiJson<{ items: QuoteItem[]; total: number }>(`${API}/quotes?${params}`, { silent: true })
    quotes.value = data.items || []
    total.value = data.total || 0
    return data
  }, { isEmpty: data => !data?.items?.length })
  refreshing.value = false
}

async function onLoad() {
  if (loading.value || quotes.value.length >= total.value) return
  page.value++
  loading.value = true
  const params = new URLSearchParams({ page: String(page.value), page_size: '20' })
  if (keyword.value) params.set('keyword', keyword.value)
  if (filterStatus.value) params.set('status', filterStatus.value)
  const data = await apiJson<{ items: QuoteItem[]; total: number }>(`${API}/quotes?${params}`, { silent: true })
  quotes.value = [...quotes.value, ...(data.items || [])]
  total.value = data.total || 0
  loading.value = false
}

function onRefresh() { page.value = 1; fetchQuotes(true) }
function onSearch() { page.value = 1; fetchQuotes() }

async function fetchTemplates() {
  const data = await apiJson<{ items: TemplateItem[] }>(`${API}/templates`, { silent: true })
  templates.value = data.items || []
}

function openCreate() {
  editingId.value = null
  form.value = { customer: '', requirement: '', total_amount: 0, bom_template_id: null, items: [] }
  showForm.value = true
}

function addFormItem() {
  if (!formItem.value.name.trim()) return
  form.value.items.push({
    name: formItem.value.name, spec: formItem.value.spec,
    qty: formItem.value.qty, unit_price: formItem.value.unit_price,
    amount: formItem.value.qty * formItem.value.unit_price,
  })
  recomputeTotal()
  formItem.value = { name: '', spec: '', qty: 1, unit_price: 0 }
}

function removeFormItem(index: number) {
  form.value.items.splice(index, 1)
  recomputeTotal()
}

function recomputeTotal() {
  form.value.total_amount = form.value.items.reduce((sum, i) => sum + i.qty * i.unit_price, 0)
}

function applyTemplate(tpl: TemplateItem) {
  form.value.items = tpl.items.map((i: any) => ({ ...i, amount: i.qty * i.unit_price }))
  recomputeTotal()
  showTemplates.value = false
}

async function saveQuote() {
  if (!form.value.items.length) { showToast('请添加报价明细'); return }
  const url = editingId.value ? `${API}/quotes/${editingId.value}` : `${API}/quotes`
  const method = editingId.value ? 'PUT' : 'POST'
  const data = await submitJson(url, {
    method, headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(form.value),
    successMessage: editingId.value ? '更新成功' : '创建成功',
  })
  if (isQueuedResult(data) || !data) return
  showForm.value = false
  await fetchQuotes()
}

async function updateStatus(id: number, status: string) {
  const data = await submitJson(`${API}/quotes/${id}/status`, {
    method: 'POST', headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ status }), successMessage: '状态更新成功',
  })
  if (isQueuedResult(data) || !data) return
  await fetchQuotes()
}

async function convertToWorkOrder(id: number) {
  if (!await confirmDanger({ level: 'high', title: '确认转化', message: '将报价转为工单？转化后不可撤销。', confirmText: '转化' })) return
  const data = await submitJson(`${API}/quotes/${id}/convert`, {
    method: 'POST', successMessage: '报价已转化为工单',
  })
  if (isQueuedResult(data) || !data) return
  await fetchQuotes()
}

async function deleteQuote(id: number) {
  if (!await confirmDanger({ level: 'medium', title: '确认删除', message: '删除此报价单？' })) return
  const data = await submitJson(`${API}/quotes/${id}`, { method: 'DELETE', successMessage: '删除成功' })
  if (isQueuedResult(data) || !data) return
  await fetchQuotes()
}

function statusColor(status: string): string {
  const map: Record<string, string> = { '草稿': '#999', '已发送': '#1989fa', '已确认': '#07c160', '已拒绝': '#ee0a24', '已转化': '#ff976a' }
  return map[status] || '#999'
}

const { isPC } = useLayout()

onMounted(() => {
  fetchQuotes()
  fetchTemplates()
})
</script>

<template>
  <div class="page">
    <van-nav-bar title="报价管理" fixed placeholder />
    <van-search v-model="keyword" placeholder="搜索编号/客户" @search="onSearch" />
    <div class="filter-row">
      <van-dropdown-menu>
        <van-dropdown-item v-model="filterStatus" :options="statusOptions.map(s => ({ text: s || '全部状态', value: s }))" @change="onSearch" />
      </van-dropdown-menu>
    </div>
    <van-button type="primary" block @click="openCreate" style="margin:0 16px 8px">新建报价单</van-button>

    <AppState :state="pageState" :error="pageError" @retry="fetchQuotes">
    <van-pull-refresh v-model="refreshing" @refresh="onRefresh" success-text="刷新成功">
      <van-list v-model:loading="loading" :finished="quotes.length >= total" finished-text="没有更多了" @load="onLoad">

        <!-- PC 表格 -->
        <div v-if="isPC" class="data-table-wrap">
          <table class="data-table">
            <thead>
              <tr>
                <th style="width:4%">#</th>
                <th style="width:14%">编号</th>
                <th>客户</th>
                <th style="width:5%">明细</th>
                <th style="width:8%">总金额</th>
                <th style="width:7%">状态</th>
                <th style="width:20%">操作</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="(q, idx) in quotes" :key="q.id">
                <td>{{ idx + 1 }}</td>
                <td><code class="cell-code">{{ q.code }}</code></td>
                <td>{{ q.customer || '-' }}</td>
                <td class="num-cell">{{ q.item_count }}项</td>
                <td class="num-cell">{{ q.total_amount }}</td>
                <td><van-tag :color="statusColor(q.status)" text-color="#fff">{{ q.status }}</van-tag></td>
                <td>
                  <van-button v-if="q.status === '已确认'" size="mini" type="warning" @click="convertToWorkOrder(q.id)">转工单</van-button>
                  <van-button v-if="q.status === '草稿'" size="mini" type="primary" @click="updateStatus(q.id, '已发送')">发送</van-button>
                  <van-button size="mini" type="danger" @click="deleteQuote(q.id)">删除</van-button>
                </td>
              </tr>
            </tbody>
          </table>
        </div>

        <!-- 移动端卡片 -->
        <template v-else>
          <van-card v-for="(q, idx) in quotes" :key="q.id" :title="`${idx + 1}. ${q.customer || q.code}`">
            <template #desc>
              <span style="font-size:12px">{{ q.item_count }}项明细</span>
            </template>
            <template #tags>
              <van-tag :color="statusColor(q.status)" text-color="#fff">{{ q.status }}</van-tag>
            </template>
            <template #price>
              <span style="font-weight:700;font-size:16px">{{ q.total_amount }}</span>
            </template>
            <template #footer>
              <van-button v-if="q.status === '已确认'" size="mini" type="warning" @click="convertToWorkOrder(q.id)">转工单</van-button>
              <van-button v-if="q.status === '草稿'" size="mini" type="primary" @click="updateStatus(q.id, '已发送')">发送</van-button>
              <van-button size="mini" type="danger" @click="deleteQuote(q.id)">删除</van-button>
            </template>
          </van-card>
        </template>
      </van-list>
    </van-pull-refresh>
    </AppState>

    <!-- 新建/编辑报价弹窗 -->
    <van-popup v-model:show="showForm" position="bottom" round class="popup-form">
      <van-nav-bar :title="editingId ? '编辑报价单' : '新建报价单'" left-text="取消" @click-left="showForm = false" />
      <div class="popup-form-body">
        <van-form ref="formRef" @submit="saveQuote" @failed="onFormFailed">
          <van-field v-model="form.customer" label="客户" placeholder="客户名称" :rules="rules.customer" />
          <van-field v-model="form.requirement" label="需求" placeholder="需求描述" />

          <div class="section-title">
            <span>报价明细（{{ form.items.length }}项）</span>
            <van-button size="mini" type="primary" plain @click="fetchTemplates(); showTemplates = true">选模板</van-button>
          </div>

          <div v-for="(item, i) in form.items" :key="i" class="item-row">
            <span class="item-name">{{ item.name }}</span>
            <span class="item-detail">{{ item.spec || '-' }} x {{ item.qty }} x {{ item.unit_price }} = {{ item.amount }}</span>
            <van-icon name="cross" color="#ee0a24" role="button" tabindex="0" aria-label="移除明细" @click="removeFormItem(i)" @keydown.enter.prevent="removeFormItem(i)" />
          </div>

          <div class="add-item-row">
            <van-field v-model="formItem.name" label="名称" placeholder="项目名称" style="flex:2" />
            <van-field v-model="formItem.spec" label="规格" placeholder="选填" style="flex:1" />
            <van-field v-model="formItem.qty" label="数量" type="digit" style="flex:1" />
            <van-field v-model="formItem.unit_price" label="单价" type="number" style="flex:1" />
          </div>
          <van-button size="small" type="primary" @click="addFormItem" style="margin:4px 0">添加明细项</van-button>

          <van-field v-model="form.total_amount" label="总金额" type="number" readonly />
        </van-form>
      </div>
      <div class="popup-form-footer">
        <van-button plain @click="showForm = false">取消</van-button>
        <van-button type="primary" @click="formRef?.submit?.()">保存</van-button>
      </div>
    </van-popup>

    <!-- 模板选择弹窗 -->
    <van-popup v-model:show="showTemplates" position="bottom" round class="popup-form">
      <van-nav-bar title="选择模板" left-text="关闭" @click-left="showTemplates = false" />
      <div class="popup-form-body">
        <div v-if="!templates.length" class="empty-tip">暂无可选模板</div>
        <div v-for="tpl in templates" :key="tpl.filename" class="template-card"
          role="button" tabindex="0" :aria-label="`选择模板 ${tpl.name}`"
          @click="applyTemplate(tpl)" @keydown.enter.prevent="applyTemplate(tpl)">
          <div class="tpl-header">
            <span class="tpl-name">{{ tpl.name }}</span>
            <van-tag size="medium">{{ tpl.industry }}</van-tag>
          </div>
          <div class="tpl-detail">{{ tpl.item_count }}项明细</div>
          <div v-for="(item, i) in tpl.items" :key="i" class="tpl-item">
            {{ item.name }} x {{ item.qty }} x {{ item.unit_price || 0 }}
          </div>
        </div>
      </div>
    </van-popup>
  </div>
</template>

<style scoped>
.filter-row { margin: 0 16px 8px; }
.data-table-wrap { overflow-x: auto; }
.data-table { width: 100%; table-layout: fixed; border-collapse: collapse; font-size: 13px; background: #fff; border: 1px solid #d8d8d8; border-radius: 8px; overflow: hidden; }
.data-table th { background: #f5f7fa; color: #555; font-weight: 600; padding: 10px 8px; text-align: left; white-space: nowrap; border: 1px solid #e0e0e0; }
.data-table td { padding: 10px 8px; border: 1px solid #e9e9e9; vertical-align: middle; }
.data-table tbody tr:nth-child(even) { background: #fafbfc; }
.data-table tbody tr:hover { background: #edf4ff; }
.num-cell { text-align: right; font-variant-numeric: tabular-nums; }
.cell-code { display: inline-block; font-size: 12px; background: #f5f5f5; padding: 2px 6px; border-radius: 3px; }

.section-title { display: flex; justify-content: space-between; align-items: center; font-weight: 600; margin: 12px 0 6px; padding: 0 16px; }
.item-row { display: flex; align-items: center; justify-content: space-between; background: #f5f7fa; padding: 8px 16px; margin: 4px 0; border-radius: 6px; font-size: 13px; }
.item-name { font-weight: 500; }
.item-detail { color: #999; font-size: 12px; }
.add-item-row { display: flex; gap: 4px; padding: 0 16px; }
.template-card { background: #f5f7fa; padding: 12px; margin-bottom: 8px; border-radius: 8px; cursor: pointer; }
.template-card:hover { background: #ebedf0; }
.tpl-header { display: flex; align-items: center; gap: 8px; margin-bottom: 4px; }
.tpl-name { font-weight: 600; }
.tpl-detail { font-size: 12px; color: #999; margin-bottom: 4px; }
.tpl-item { font-size: 12px; color: #666; padding-left: 8px; }
.empty-tip { text-align: center; color: #999; padding: 32px 0; }
</style>