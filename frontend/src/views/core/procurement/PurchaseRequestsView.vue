<script setup lang="ts">
import { apiJson, apiRequest, isQueuedResult, submitJson } from '../../../utils/request'
import { usePageState } from '../../../composables/usePageState'
import { confirmDanger } from '../../../composables/useDangerAction'
import { useLayout } from '../../../composables/useLayout'
import { computed, onMounted, ref } from 'vue'
import { showToast } from 'vant'

const { state: pageState, error: pageError, run: runPage } = usePageState()
const API = '/api/v1/procurement'
const { isPC } = useLayout()

type TagType = 'default' | 'primary' | 'success' | 'warning' | 'danger'

interface Material { id: number; code: string; name: string; spec: string }
interface RequestItem {
  id: number; material_id: number; material_code: string; material_name: string; spec: string
  qty: number; unit_price: number; amount: number; remark: string
}
interface PurchaseRequest {
  id: number; code: string; title: string; status: string
  approval_status: string; total_amount: number; remark: string
  reject_reason: string; items: RequestItem[]; created_at: string | null
}
interface ImportItem {
  row_no: number; input_code: string; material_id: number
  material_code: string; material_name: string; spec: string
  qty: number; unit_price: number; needed_date: string | null; remark: string; error: string
}

const requests = ref<PurchaseRequest[]>([])
const materials = ref<Material[]>([])
const total = ref(0)
const loading = ref(false)
const showCreate = ref(false)
const showDetail = ref(false)
const detail = ref<PurchaseRequest | null>(null)
const showImport = ref(false)
const importLoading = ref(false)
const importInput = ref<HTMLInputElement | null>(null)
const importTitle = ref('')
const importNeededDate = ref('')
const importItems = ref<ImportItem[]>([])
const pickerTarget = ref<'form' | 'import'>('form')
const activeImportIndex = ref(0)

// 物料选择弹窗：搜索 + 分类筛选 + 手动加载更多（不自动加载，避免弹窗内触底反复触发）
const showMaterialPicker = ref(false)
const materialKeyword = ref('')
const materialCategory = ref('')
const materialCategories = ['', '半成品', '标准件', '原材料', '辅料']
const materialPage = ref(1)
const materialTotal = ref(0)
const materialLoading = ref(false)
const activeItemIndex = ref(0)
const selectedNames = ref<string[]>([])
const hasMoreMaterials = computed(() => materials.value.length < materialTotal.value)
let materialReqId = 0
let searchTimer: ReturnType<typeof setTimeout> | null = null

const form = ref({
  title: '',
  needed_date: '',
  remark: '',
  items: [{ material_id: 0, spec: '', qty: 1, unit_price: 0 }] as Array<{
    material_id: number; spec: string; qty: number; unit_price: number
  }>,
})

function statusType(status: string): TagType {
  if (status === '已通过') return 'success'
  if (status === '已驳回') return 'danger'
  if (status === '审批中') return 'warning'
  return 'default'
}

/** 新建明细：即时小计、合计与行级校验 */
function itemSubtotal(item: { qty: number; unit_price: number }): number {
  return Number(item.qty || 0) * Number(item.unit_price || 0)
}
function itemInvalid(item: { material_id: number; qty: number; unit_price: number }): boolean {
  return !item.material_id || Number(item.qty) <= 0 || Number(item.unit_price || 0) < 0
}
const formTotal = computed(() => form.value.items.reduce((sum, item) => sum + itemSubtotal(item), 0))
const formInvalidCount = computed(() => form.value.items.filter(itemInvalid).length)

/** 导入预览：实时有效/异常行统计与合计 */
const importErrorRows = computed(() => importItems.value.filter(i => !!i.error || !i.material_id || Number(i.qty) <= 0))
const importValidCount = computed(() => importItems.value.length - importErrorRows.value.length)
const importTotalAmount = computed(() => importItems.value
  .filter(i => !i.error && i.material_id)
  .reduce((sum, i) => sum + itemSubtotal(i), 0))

// 物料选择器：搜索 + 分类筛选 + 手动加载更多（只取 id/code/name，不携带价格）
function materialParams(page: number): string {
  const params = new URLSearchParams({ page: String(page), page_size: '20' })
  if (materialKeyword.value) params.set('keyword', materialKeyword.value)
  if (materialCategory.value) params.set('category', materialCategory.value)
  return params.toString()
}

async function fetchMaterials(reset = false) {
  if (reset) {
    materialPage.value = 1
    materials.value = []
    materialTotal.value = 0
  }
  // 请求序号保证只接受最后一次请求的结果，避免搜索与翻页竞态
  const reqId = ++materialReqId
  materialLoading.value = true
  try {
    const data = await apiJson<{ items: Material[]; total: number }>(
      `/api/v1/inventory/materials?${materialParams(materialPage.value)}`, { silent: true },
    )
    if (reqId !== materialReqId) return
    materials.value = reset ? (data.items || []) : [...materials.value, ...(data.items || [])]
    materialTotal.value = data.total || 0
  } finally {
    if (reqId === materialReqId) materialLoading.value = false
  }
}

function loadMoreMaterials() {
  if (!hasMoreMaterials.value || materialLoading.value) return
  materialPage.value++
  void fetchMaterials()
}

function onMaterialSearch() {
  if (searchTimer) clearTimeout(searchTimer)
  searchTimer = setTimeout(() => void fetchMaterials(true), 300)
}

function onCategoryChange(category: string) {
  materialCategory.value = category
  void fetchMaterials(true)
}

function openMaterialPicker(index: number, target: 'form' | 'import' = 'form') {
  pickerTarget.value = target
  if (target === 'import') activeImportIndex.value = index
  else activeItemIndex.value = index
  materialKeyword.value = ''
  materialCategory.value = ''
  void fetchMaterials(true)
  showMaterialPicker.value = true
}

function pickMaterial(material: Material) {
  if (pickerTarget.value === 'import') {
    const item = importItems.value[activeImportIndex.value]
    if (item) {
      item.material_id = material.id
      item.material_code = material.code
      item.material_name = material.name
      if (!item.spec) item.spec = material.spec || ''
      item.error = ''
    }
  } else {
    const index = activeItemIndex.value
    form.value.items[index].material_id = material.id
    selectedNames.value[index] = `${material.code} ${material.name}`
    if (!form.value.items[index].spec) form.value.items[index].spec = material.spec || ''
  }
  showMaterialPicker.value = false
}

async function fetchRequests() {
  await runPage(async () => {
    const data = await apiJson<{ items: PurchaseRequest[]; total: number }>(`${API}/requests?page=1&page_size=50`, { silent: true })
    requests.value = data.items || []
    total.value = data.total || 0
    return data
  }, { isEmpty: data => !data?.items?.length })
}

function addItem() {
  form.value.items.push({ material_id: 0, spec: '', qty: 1, unit_price: 0 })
  selectedNames.value.push('')
}

function removeItem(index: number) {
  if (form.value.items.length === 1) return
  form.value.items.splice(index, 1)
  selectedNames.value.splice(index, 1)
}

function duplicateItem(index: number) {
  const source = form.value.items[index]
  if (!source) return
  form.value.items.splice(index + 1, 0, { ...source })
  selectedNames.value.splice(index + 1, 0, selectedNames.value[index] || '')
}

function clearItems() {
  form.value.items = [{ material_id: 0, spec: '', qty: 1, unit_price: 0 }]
  selectedNames.value = ['']
}

async function createRequest() {
  if (!form.value.title) {
    showToast('请输入请购标题')
    return
  }
  for (const item of form.value.items) {
    if (!item.material_id || item.qty <= 0) {
      showToast('请完善物料与数量')
      return
    }
  }
  const payload: Record<string, unknown> = {
    title: form.value.title,
    items: form.value.items.map(item => ({
      material_id: Number(item.material_id),
      spec: item.spec || '',
      qty: Number(item.qty),
      unit_price: Number(item.unit_price),
    })),
    remark: form.value.remark,
  }
  if (form.value.needed_date) payload.needed_date = new Date(form.value.needed_date).toISOString()
  const data = await submitJson(`${API}/requests`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
    successMessage: '请购单已提交审批',
  })
  if (isQueuedResult(data) || !data) return
  showCreate.value = false
  form.value = { title: '', needed_date: '', remark: '', items: [{ material_id: 0, spec: '', qty: 1, unit_price: 0 }] }
  selectedNames.value = ['']
  await fetchRequests()
}

async function downloadTemplate() {
  const res = await apiRequest(`${API}/requests/import/template`, { offlineQueue: false })
  if (!res.ok || !navigator.onLine) { showToast('模板下载失败，请检查网络'); return }
  const blob = await res.blob()
  const url = URL.createObjectURL(blob)
  const a = document.createElement('a')
  a.href = url
  a.download = '请购单导入模板.xlsx'
  a.click()
  URL.revokeObjectURL(url)
}

async function onImportFile(event: Event) {
  const input = event.target as HTMLInputElement
  const file = input.files?.[0]
  if (!file) return
  importLoading.value = true
  try {
    const fd = new FormData()
    fd.append('file', file)
    const data = await submitJson<{ title?: string; needed_date?: string; items?: ImportItem[] }>(
      `${API}/requests/import/preview`, { method: 'POST', body: fd, offlineQueue: false },
    )
    if (isQueuedResult(data) || !data) return
    importTitle.value = data.title || ''
    importNeededDate.value = data.needed_date || ''
    importItems.value = data.items || []
    showImport.value = true
  } finally {
    importLoading.value = false
    input.value = ''
  }
}

function removeImportItem(index: number) {
  importItems.value.splice(index, 1)
}

function removeInvalidImportItems() {
  importItems.value = importItems.value.filter(i => !i.error && i.material_id && Number(i.qty) > 0)
  showToast('已剔除异常行')
}

async function submitImport() {
  if (!importTitle.value) {
    showToast('请输入请购标题')
    return
  }
  if (importItems.value.length === 0) {
    showToast('请至少保留一条明细')
    return
  }
  for (const item of importItems.value) {
    if (!item.material_id || Number(item.qty) <= 0) {
      showToast(`第 ${item.row_no} 行物料或数量无效，请修正`)
      return
    }
  }
  const payload: Record<string, unknown> = {
    title: importTitle.value,
    items: importItems.value.map(item => ({
      material_id: Number(item.material_id),
      spec: item.spec || '',
      qty: Number(item.qty),
      unit_price: Number(item.unit_price),
      remark: item.remark || '',
    })),
  }
  if (importNeededDate.value) payload.needed_date = new Date(importNeededDate.value).toISOString()
  const data = await submitJson(`${API}/requests`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
    successMessage: '导入并已提交审批',
  })
  if (isQueuedResult(data) || !data) return
  showImport.value = false
  await fetchRequests()
}

async function openDetail(item: PurchaseRequest) {
  detail.value = await apiJson<PurchaseRequest>(`${API}/requests/${item.id}`, { silent: true })
  showDetail.value = true
}

async function withdrawRequest() {
  if (!detail.value) return
  if (!await confirmDanger({ level: 'medium', title: '撤回归档', message: `撤回请购单「${detail.value.code}」？撤回后需重新发起审批。` })) return
  const data = await submitJson(`${API}/requests/${detail.value.id}/withdraw`, {
    method: 'POST', successMessage: '请购单已撤回',
  })
  if (isQueuedResult(data) || !data) return
  await openDetail(detail.value)
  await fetchRequests()
}

onMounted(async () => {
  await fetchRequests()
})
</script>

<template>
  <div class="page">
    <van-nav-bar title="采购请购" fixed placeholder />
    <div class="toolbar">
      <van-button size="small" @click="fetchRequests">刷新</van-button>
      <van-button size="small" type="primary" @click="showCreate = true">新建请购</van-button>
      <van-button size="small" @click="downloadTemplate">下载模板</van-button>
      <van-button size="small" type="primary" plain :loading="importLoading" @click="importInput?.click()">导入请购单</van-button>
      <input ref="importInput" type="file" accept=".xlsx" class="hidden-file" @change="onImportFile" />
    </div>

    <AppState :state="pageState" :error="pageError" empty-text="暂无请购单" @retry="fetchRequests">
    <div v-if="isPC" class="pc-table-wrap">
      <table class="pc-table">
        <thead>
          <tr>
            <th style="width:16%">请购单号</th>
            <th>标题</th>
            <th style="width:12%" class="pc-num">金额</th>
            <th style="width:11%">审批</th>
            <th style="width:11%">状态</th>
            <th style="width:8%">操作</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="item in requests" :key="item.id">
            <td class="ellipsis">{{ item.code }}</td>
            <td class="ellipsis">{{ item.title }}</td>
            <td class="pc-num">{{ item.total_amount }}</td>
            <td>{{ item.approval_status || item.status }}</td>
            <td><van-tag :type="statusType(item.status)">{{ item.status }}</van-tag></td>
            <td><van-button size="mini" type="primary" plain @click="openDetail(item)">详情</van-button></td>
          </tr>
          <tr v-if="requests.length === 0"><td colspan="6" class="pc-empty">暂无请购单</td></tr>
        </tbody>
      </table>
    </div>
    <van-list v-else v-model:loading="loading" :finished="true">
      <van-cell
        v-for="item in requests"
        :key="item.id"
        :title="`${item.code} · ${item.title}`"
        :label="`金额 ${item.total_amount} · 审批 ${item.approval_status || item.status}`"
        is-link
        @click="openDetail(item)"
      >
        <template #value>
          <van-tag :type="statusType(item.status)">{{ item.status }}</van-tag>
        </template>
      </van-cell>
    </van-list>
    <div class="total">共 {{ total }} 张请购单</div>
    </AppState>

    <van-popup v-model:show="showCreate" position="bottom" round style="height: 78%">
      <div class="form">
        <h3>新建请购单</h3>
        <van-field v-model="form.title" label="标题" placeholder="请输入请购标题" />
        <van-field v-model="form.needed_date" label="需求日期" placeholder="YYYY-MM-DD" />
        <div class="section-title">请购明细（{{ form.items.length }} 项）</div>
        <p class="item-hint">单价由经办人手工填写，不自动带出物料价格；标红行表示物料或数量未完善。</p>
        <div v-if="isPC" class="pc-table-wrap">
          <table class="pc-table">
            <thead>
              <tr>
                <th style="width:50px">行号</th>
                <th>物料</th>
                <th style="width:150px">规格</th>
                <th style="width:90px">数量</th>
                <th style="width:110px">单价</th>
                <th style="width:100px" class="pc-num">小计</th>
                <th style="width:110px">操作</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="(item, index) in form.items" :key="index" :class="{ 'row-error': itemInvalid(item) }">
                <td>{{ index + 1 }}</td>
                <td>
                  <van-button size="mini" class="material-btn" :class="{ 'btn-invalid': !item.material_id }" @click="openMaterialPicker(index)">
                    {{ selectedNames[index] || '选择物料' }}
                  </van-button>
                </td>
                <td><input v-model="item.spec" class="pc-input" placeholder="默认物料规格" /></td>
                <td><input v-model.number="item.qty" class="pc-input" :class="{ invalid: Number(item.qty) <= 0 }" type="number" min="1" placeholder="数量" /></td>
                <td><input v-model.number="item.unit_price" class="pc-input" :class="{ invalid: Number(item.unit_price || 0) < 0 }" type="number" min="0" placeholder="手工填写" /></td>
                <td class="pc-num">{{ itemSubtotal(item).toFixed(2) }}</td>
                <td>
                  <van-button size="mini" plain @click="duplicateItem(index)">复制</van-button>
                  <van-button v-if="form.items.length > 1" size="mini" type="danger" plain style="margin-left:4px" @click="removeItem(index)">删除</van-button>
                </td>
              </tr>
              <tr class="total-row">
                <td colspan="5" class="pc-num">合计</td>
                <td class="pc-num">{{ formTotal.toFixed(2) }}</td>
                <td></td>
              </tr>
            </tbody>
          </table>
        </div>
        <div v-else>
          <div v-for="(item, index) in form.items" :key="index" class="item-card">
            <div class="item-card-header">
              <span>明细 {{ index + 1 }}</span>
              <div>
                <van-button size="mini" plain @click="duplicateItem(index)">复制</van-button>
                <van-button v-if="form.items.length > 1" size="mini" type="danger" plain style="margin-left:4px" @click="removeItem(index)">删除</van-button>
              </div>
            </div>
            <van-field label="物料">
              <template #input>
                <van-button size="small" class="material-btn" :class="{ 'btn-invalid': !item.material_id }" @click="openMaterialPicker(index)">
                  {{ selectedNames[index] || '选择物料' }}
                </van-button>
              </template>
            </van-field>
            <van-field v-model="item.spec" label="规格" placeholder="选填，默认物料规格" />
            <van-field v-model.number="item.qty" label="数量" type="digit" :class="{ 'field-invalid': Number(item.qty) <= 0 }" placeholder="请输入数量" />
            <van-field v-model.number="item.unit_price" label="单价" type="number" :class="{ 'field-invalid': Number(item.unit_price || 0) < 0 }" placeholder="手工填写单价" />
            <div class="item-subtotal">小计：{{ itemSubtotal(item).toFixed(2) }}</div>
          </div>
        </div>
        <div class="total-summary">合计：¥{{ formTotal.toFixed(2) }}<span v-if="formInvalidCount > 0" class="invalid-hint">（{{ formInvalidCount }} 行待完善）</span></div>
        <div :class="isPC ? 'pc-table-actions' : 'form-actions'">
          <van-button size="small" @click="addItem">添加明细</van-button>
          <van-button size="small" plain style="margin-left:8px" @click="clearItems">一键清空</van-button>
        </div>
        <van-field v-model="form.remark" label="备注" placeholder="选填" />
        <van-button type="primary" block @click="createRequest">提交审批</van-button>
      </div>
    </van-popup>

    <!-- 导入请购单：解析后展示可编辑明细，确认后提交审批 -->
    <van-popup v-model:show="showImport" position="bottom" round class="popup-import" style="height: 86%">
      <div class="form">
        <h3>导入请购单 · 明细预览</h3>
        <p class="item-hint">可修改规格、数量、单价与备注；未匹配或需替换物料时点击物料列搜索选择。确认后生成请购单并提交审批。</p>
        <van-field v-model="importTitle" label="请购标题" placeholder="请输入请购标题" />
        <van-field v-model="importNeededDate" label="需求日期" placeholder="YYYY-MM-DD" />
        <div class="import-summary">
          <span>共 {{ importItems.length }} 行 · 有效 {{ importValidCount }} 行 · 异常 {{ importErrorRows.length }} 行 · 合计 ¥{{ importTotalAmount.toFixed(2) }}</span>
          <van-button v-if="importErrorRows.length > 0" size="mini" type="danger" plain @click="removeInvalidImportItems">
            一键剔除异常行
          </van-button>
        </div>
        <div v-if="isPC" class="pc-table-wrap">
          <table class="pc-table">
            <thead>
              <tr>
                <th style="width:50px">行号</th>
                <th>物料（点击重选）</th>
                <th style="width:150px">规格</th>
                <th style="width:85px">数量</th>
                <th style="width:105px">单价</th>
                <th>备注</th>
                <th style="width:60px">操作</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="(item, index) in importItems" :key="index" :class="{ 'row-error': item.error }">
                <td>{{ item.row_no }}</td>
                <td>
                  <van-button size="mini" class="material-btn" @click="openMaterialPicker(index, 'import')">
                    {{ item.material_name || item.input_code || '点击选择物料' }}
                  </van-button>
                  <div v-if="item.error" class="row-error-text">第 {{ item.row_no }} 行：{{ item.error }}</div>
                </td>
                <td><input v-model="item.spec" class="pc-input" placeholder="规格" /></td>
                <td><input v-model.number="item.qty" class="pc-input" :class="{ invalid: Number(item.qty) <= 0 }" type="number" min="1" /></td>
                <td><input v-model.number="item.unit_price" class="pc-input" type="number" min="0" /></td>
                <td><input v-model="item.remark" class="pc-input" placeholder="选填" /></td>
                <td><van-button size="mini" type="danger" plain @click="removeImportItem(index)">删除</van-button></td>
              </tr>
            </tbody>
          </table>
        </div>
        <div v-else>
          <div v-for="(item, index) in importItems" :key="index" class="item-card">
            <div class="item-card-header">
              <span>第 {{ item.row_no }} 行 · {{ item.material_code || item.input_code }}</span>
              <van-button size="mini" type="danger" plain @click="removeImportItem(index)">删除</van-button>
            </div>
            <div v-if="item.error" class="row-error-text">{{ item.error }}</div>
            <van-field label="物料">
              <template #input>
                <van-button size="small" class="material-btn" @click="openMaterialPicker(index, 'import')">
                  {{ item.material_name || item.input_code || '点击选择物料' }}
                </van-button>
              </template>
            </van-field>
            <van-field v-model="item.spec" label="规格" placeholder="规格" />
            <van-field v-model.number="item.qty" label="数量" type="digit" />
            <van-field v-model.number="item.unit_price" label="单价" type="number" />
            <van-field v-model="item.remark" label="备注" placeholder="选填" />
          </div>
        </div>
        <div class="pc-table-actions">
          <van-button size="small" type="primary" :loading="importLoading" @click="submitImport">确认提交审批</van-button>
        </div>
      </div>
    </van-popup>

    <!-- 物料选择：搜索 + 分类筛选 + 手动加载更多（不展示价格） -->
    <van-popup v-model:show="showMaterialPicker" position="bottom" round class="popup-picker" style="height: 82%">
      <div class="picker">
        <van-search
          v-model="materialKeyword"
          placeholder="搜索物料编码/名称"
          @update:model-value="onMaterialSearch"
          @search="onMaterialSearch"
        />
        <div class="category-tabs">
          <button
            v-for="cat in materialCategories"
            :key="cat"
            class="cat-chip"
            :class="{ active: materialCategory === cat }"
            @click="onCategoryChange(cat)"
          >{{ cat || '全部' }}</button>
        </div>
        <div class="picker-list">
          <div v-if="isPC" class="picker-head">
            <span class="code">物料编码</span>
            <span class="name">物料名称</span>
          </div>
          <div
            v-for="material in materials"
            :key="material.id"
            class="picker-item"
            @click="pickMaterial(material)"
          >
            <span class="code">{{ material.code }}</span>
            <span class="name">{{ material.name }}</span>
          </div>
          <div v-if="!materialLoading && materials.length === 0" class="picker-empty">无匹配物料</div>
        </div>
        <div class="picker-footer">
          <span class="picker-count">已显示 {{ materials.length }} / 共 {{ materialTotal }}</span>
          <van-button size="small" type="primary" :loading="materialLoading" :disabled="!hasMoreMaterials" @click="loadMoreMaterials">
            {{ hasMoreMaterials ? '加载更多' : '已全部' }}
          </van-button>
        </div>
      </div>
    </van-popup>

    <van-popup v-model:show="showDetail" position="bottom" round style="height: 70%">
      <div v-if="detail" class="form">
        <h3>{{ detail.code }} · {{ detail.status }}</h3>
        <p v-if="detail.reject_reason">驳回原因：{{ detail.reject_reason }}</p>
        <div v-if="isPC" class="pc-table-wrap">
          <table class="pc-table">
            <thead>
              <tr>
                <th>物料</th>
                <th style="width:180px">规格</th>
                <th style="width:100px" class="pc-num">数量</th>
                <th style="width:110px" class="pc-num">单价</th>
                <th style="width:110px" class="pc-num">金额</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="item in detail.items" :key="item.id">
                <td class="ellipsis">{{ item.material_name }}</td>
                <td class="ellipsis">{{ item.spec }}</td>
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
            :label="`规格 ${item.spec || '-'} · 单价 ${item.unit_price} · 金额 ${item.amount}`"
          />
        </div>
        <van-button v-if="detail.status === '审批中'" size="small" @click="withdrawRequest">撤回请购</van-button>
        <p class="note">请购审批在“审批工作台”处理，部门负责人与总经理两级通过后自动变为已通过。</p>
      </div>
    </van-popup>
  </div>
</template>

<style scoped>
.page { padding: 12px; }
.toolbar { display: flex; gap: 8px; margin: 10px 0; }
.total { text-align: center; color: #969799; font-size: 12px; margin-top: 12px; }
.form { padding: 16px; }
.section-title { font-weight: 600; font-size: 14px; margin: 14px 0 4px; }
.item-hint { color: #969799; font-size: 12px; line-height: 1.5; margin: 0 0 8px; }
.item-card { border: 1px solid #ebedf0; border-radius: 8px; padding: 6px 12px; margin-bottom: 10px; }
.item-card-header { display: flex; align-items: center; justify-content: space-between; font-size: 13px; font-weight: 600; color: #323233; padding: 4px 0; border-bottom: 1px solid #f2f3f5; }
.material-btn { width: 100%; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.item-subtotal { text-align: right; font-size: 12px; color: #646566; padding: 2px 0 4px; }
.note { color: #969799; font-size: 12px; line-height: 1.6; }
.picker { display: flex; flex-direction: column; height: 100%; }
.category-tabs { display: flex; gap: 6px; padding: 8px 12px; overflow-x: auto; }
.cat-chip { flex: none; padding: 4px 12px; border: none; border-radius: 14px; background: #f2f3f5; color: #646566; font-size: 12px; }
.cat-chip.active { background: #1989fa; color: #fff; }
.picker-list { flex: 1; overflow-y: auto; }
.picker-item { display: flex; gap: 10px; padding: 10px 16px; border-bottom: 1px solid #ebedf0; font-size: 13px; cursor: pointer; }
.picker-item .code { color: #1989fa; min-width: 74px; }
.picker-item .name { flex: 1; min-width: 0; }
.picker-empty { text-align: center; color: #969799; font-size: 12px; padding: 24px; }
.picker-footer { display: flex; align-items: center; justify-content: space-between; padding: 10px 16px; border-top: 1px solid #ebedf0; }
.picker-count { color: #969799; font-size: 12px; }
.pc-empty { text-align: center; color: #969799; padding: 24px 0; }
.picker-head { display: flex; gap: 10px; padding: 8px 16px; background: #f7f8fa; color: #646566; font-size: 12px; font-weight: 600; border-bottom: 1px solid #ebedf0; }
.picker-head .code { min-width: 74px; }
.picker-head .name { flex: 1; min-width: 0; }
.hidden-file { display: none; }
.import-summary {
  display: flex; align-items: center; justify-content: space-between; gap: 8px;
  background: #f7f8fa; border-radius: 6px; padding: 8px 12px; font-size: 12px; color: #646566; margin-bottom: 8px;
}
.row-error-text { color: #ee0a24; font-size: 11px; margin-top: 4px; }
.row-error td { background: #fff7f7; }
.pc-input.invalid { border-color: #ee0a24; background: #fff7f7; }
.btn-invalid { border-color: #ee0a24; color: #ee0a24; }
.field-invalid :deep(.van-field__control) { color: #ee0a24; }
.total-row td { font-weight: 600; background: #f7f8fa; }
.total-summary { text-align: right; font-size: 13px; font-weight: 600; padding: 8px 0; }
.invalid-hint { font-weight: 400; color: #ee0a24; font-size: 12px; margin-left: 6px; }
.form-actions { display: flex; gap: 8px; margin: 8px 0; }
</style>
