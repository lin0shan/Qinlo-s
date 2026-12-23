<script setup lang="ts">
import { apiJson, isQueuedResult, submitJson } from '../../../utils/request'
import { focusFirstError, requiredRule, numberRule, type FormFailedInfo, type FormRuleMap } from '../../../utils/formRules'
import { usePageState } from '../../../composables/usePageState'
import { confirmDanger } from '../../../composables/useDangerAction'

type TagType = 'default' | 'primary' | 'success' | 'warning' | 'danger'
import { ref, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import { useLayout } from '../../../composables/useLayout'
import AppState from '../../../components/AppState.vue'
import PcDataTable from '../../../components/PcDataTable.vue'
import type { TableColumn } from '../../../components/PcDataTable.vue'

const API = '/api/v1/inventory'
const { state: pageState, error: pageError, run: runPage } = usePageState()

interface Material {
  id: number; code: string; name: string; spec: string
  industry_attr1: string; industry_attr2: string; category: string
  unit: string; sale_price: number; safety_stock: number
  remark: string; stock_qty: number
}

interface Batch {
  id: number; lot_no: string; qty: number; cost_price: number
  manufacturer: string; expiry_date: string | null; created_at: string | null
}

const materials = ref<Material[]>([])
const total = ref(0)
const keyword = ref('')
const category = ref('')
const sortBy = ref('created_at')
const sortOrder = ref<'asc' | 'desc'>('desc')
const page = ref(1)
const pageSize = ref(20)
const loading = ref(false)
const refreshing = ref(false)
const showForm = ref(false)
const editingId = ref<number | null>(null)
const formRef = ref<{ scrollToField?: (name: string) => void; submit?: () => void } | null>(null)

const form = ref({
  code: '', name: '', spec: '', industry_attr1: '', industry_attr2: '',
  category: '', unit: '个', sale_price: 0, safety_stock: 0, remark: '',
})

const rules: FormRuleMap = {
  code: [requiredRule('请填写材料序号')],
  name: [requiredRule('请填写材料名称')],
  sale_price: [numberRule('售价必须为非负数字', { min: 0 })],
  safety_stock: [numberRule('安全库存必须为非负整数', { min: 0, integer: true })],
}

function onFormFailed(info: FormFailedInfo) {
  focusFirstError(formRef, info)
}

const units = ['个', '件', 'kg', 'm', 'm2', 'm3', 'L', '盒', '包', '卷']
const materialCategories = ['原材料', '标准件', '半成品', '辅料']

function materialParams(p: number, size: number): string {
  const params = new URLSearchParams({
    page: String(p), page_size: String(size),
    sort_by: sortBy.value, order: sortOrder.value,
  })
  if (keyword.value) params.set('keyword', keyword.value)
  if (category.value) params.set('category', category.value)
  return params.toString()
}

async function fetchMaterials(showRefresh = false) {
  if (showRefresh) refreshing.value = true
  await runPage(async () => {
    const data = await apiJson<{ items: Material[]; total: number }>(
      `${API}/materials?${materialParams(page.value, pageSize.value)}`, { silent: true },
    )
    materials.value = data.items || []
    total.value = data.total || 0
    return data
  }, { isEmpty: data => !data?.items?.length })
  refreshing.value = false
}

async function onLoad() {
  if (loading.value || materials.value.length >= total.value) return
  page.value++
  loading.value = true
  const data = await apiJson<{ items: Material[]; total: number }>(
    `${API}/materials?${materialParams(page.value, 20)}`, { silent: true },
  )
  materials.value = [...materials.value, ...(data.items || [])]
  total.value = data.total || 0
  loading.value = false
}

function onRefresh() { page.value = 1; fetchMaterials(true) }
function onSearch() { page.value = 1; fetchMaterials() }
function onCategoryChange() { page.value = 1; fetchMaterials() }
function onSortChange(payload: { key: string; order: 'asc' | 'desc' }) {
  sortBy.value = payload.key
  sortOrder.value = payload.order
  page.value = 1
  fetchMaterials()
}
function onPageSizeChange(size: number) {
  pageSize.value = size
  page.value = 1
  fetchMaterials()
}

const columns: TableColumn[] = [
  { key: 'idx', title: '#', width: '46px' },
  { key: 'code', title: '序号', width: '9%', sortable: true },
  { key: 'name', title: '名称', width: '22%', sortable: true },
  { key: 'category', title: '分类', width: '8%' },
  { key: 'spec', title: '规格', width: '11%' },
  { key: 'unit', title: '单位', width: '5%' },
  { key: 'sale_price', title: '售价', width: '8%', align: 'right' },
  { key: 'stock_qty', title: '库存', width: '6%', align: 'right' },
  { key: 'status', title: '状态', width: '7%' },
  { key: 'actions', title: '操作', width: '16%' },
]

function openCreate() {
  editingId.value = null
  form.value = {
    code: '', name: '', spec: '', industry_attr1: '', industry_attr2: '',
    category: '', unit: '个', sale_price: 0, safety_stock: 0, remark: '',
  }
  showForm.value = true
}

function openEdit(m: Material) {
  editingId.value = m.id
  form.value = {
    code: m.code, name: m.name, spec: m.spec || '',
    industry_attr1: m.industry_attr1 || '', industry_attr2: m.industry_attr2 || '',
    category: m.category || '', unit: m.unit, sale_price: m.sale_price,
    safety_stock: m.safety_stock, remark: m.remark || '',
  }
  showForm.value = true
}

async function saveMaterial() {
  const url = editingId.value ? `${API}/materials/${editingId.value}` : `${API}/materials`
  const method = editingId.value ? 'PUT' : 'POST'
  const body = editingId.value
    ? { ...form.value, code: undefined }
    : form.value
  const data = await submitJson(url, {
    method, headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
    successMessage: editingId.value ? '更新成功' : '创建成功',
  })
  if (isQueuedResult(data) || !data) return
  showForm.value = false
  await fetchMaterials()
}

async function deleteMaterial(id: number, name: string) {
  if (!await confirmDanger({ level: 'medium', title: '确认删除', message: `删除材料「${name}」？` })) return
  const data = await submitJson(`${API}/materials/${id}`, { method: 'DELETE', successMessage: '删除成功' })
  if (isQueuedResult(data) || !data) return
  await fetchMaterials()
}

/* 库存查看（批次列表） */
const showStock = ref(false)
const stockTarget = ref<Material | null>(null)
const batches = ref<Batch[]>([])

async function openStock(m: Material) {
  stockTarget.value = m
  showStock.value = true
  const data = await apiJson<{ batches: Batch[] }>(`${API}/materials/${m.id}`, { silent: true })
  batches.value = data.batches || []
}

function stockStatus(m: Material): { label: string; type: TagType } {
  if (m.stock_qty <= 0) return { label: '缺货', type: 'danger' }
  if (m.stock_qty <= m.safety_stock) return { label: '低库存', type: 'warning' }
  return { label: '正常', type: 'success' }
}

const { isPC } = useLayout()
const router = useRouter()
/** 通用表格插槽行转换为物料类型 */
function asMaterial(row: Record<string, any>): Material {
  return row as Material
}

function goSub(name: string) {
  router.push({ name })
}

onMounted(() => fetchMaterials())
</script>

<template>
  <div class="page">
    <van-nav-bar title="材料管理" fixed placeholder />
    <!-- 进销存子页面快捷导航 -->
    <div class="sub-nav">
      <van-button size="small" plain type="primary" icon="orders-o" @click="goSub('Purchases')">采购管理</van-button>
      <van-button size="small" plain type="primary" icon="balance-o" @click="goSub('Invoices')">发票核对</van-button>
      <van-button size="small" plain type="primary" icon="exchange" @click="goSub('InventoryLogs')">库存流水</van-button>
      <van-button size="small" plain type="primary" icon="chart-trending-o" @click="goSub('CostReport')">成本看板</van-button>
    </div>
    <div class="filter-bar">
      <van-search v-model="keyword" placeholder="搜索名称/序号/规格" @search="onSearch" />
      <select v-model="category" class="category-select" aria-label="分类筛选" @change="onCategoryChange">
        <option value="">全部分类</option>
        <option v-for="c in materialCategories" :key="c" :value="c">{{ c }}</option>
      </select>
    </div>
    <van-button type="primary" block @click="openCreate" style="margin:0 16px 8px">新增材料</van-button>

    <AppState :state="pageState" :error="pageError" @retry="fetchMaterials">
    <!-- PC 端：服务端分页表格（排序 / 密度 / 导出 CSV） -->
    <div v-if="isPC" class="pc-view">
      <PcDataTable
        v-model:page="page"
        v-model:page-size="pageSize"
        :columns="columns"
        :rows="materials"
        :total="total"
        :loading="loading"
        :sort-by="sortBy"
        :sort-order="sortOrder"
        export-name="物料主数据"
        @sort-change="onSortChange"
        @update:page-size="onPageSizeChange"
      >
        <template #cell-idx="{ index }">{{ (page - 1) * pageSize + index + 1 }}</template>
        <template #cell-code="{ row }"><code class="cell-code">{{ row.code }}</code></template>
        <template #cell-name="{ row }"><span class="cell-name" :title="row.name">{{ row.name }}</span></template>
        <template #cell-spec="{ row }"><span class="cell-name" :title="row.spec || ''">{{ row.spec || '-' }}</span></template>
        <template #cell-sale_price="{ row }">{{ row.sale_price }}</template>
        <template #cell-stock_qty="{ row }">
          <span :class="{ 'stock-warn': row.stock_qty <= row.safety_stock }">{{ row.stock_qty }}</span>
        </template>
        <template #cell-status="{ row }">
          <van-tag :type="stockStatus(asMaterial(row)).type" size="medium">{{ stockStatus(asMaterial(row)).label }}</van-tag>
        </template>
        <template #cell-actions="{ row }">
          <van-button size="mini" @click="openStock(asMaterial(row))">详情</van-button>
          <van-button size="mini" type="primary" @click="openEdit(asMaterial(row))">编辑</van-button>
          <van-button size="mini" type="danger" @click="deleteMaterial(row.id, row.name)">删除</van-button>
        </template>
      </PcDataTable>
    </div>

    <!-- 移动端：下拉刷新 + 无限加载卡片 -->
    <van-pull-refresh v-else v-model="refreshing" @refresh="onRefresh" success-text="刷新成功">
      <van-list v-model:loading="loading" :finished="materials.length >= total" finished-text="没有更多了" @load="onLoad">
        <van-card v-for="(m, idx) in materials" :key="m.id" :title="`${idx + 1}. ${m.name}`">
          <template #desc>
            <span style="color:#999;font-size:12px">{{ m.code }} | {{ m.spec || '-' }} | {{ m.unit }}</span>
          </template>
          <template #tags>
            <van-tag :type="stockStatus(m).type">{{ stockStatus(m).label }}</van-tag>
            <van-tag v-if="m.category" color="#1989fa" style="margin-left:4px">{{ m.category }}</van-tag>
          </template>
          <template #price>
            <span style="font-weight:700;font-size:16px">{{ m.sale_price }}</span>
            <span style="font-size:11px;color:#999;margin-left:4px">库存{{ m.stock_qty }}</span>
          </template>
          <template #footer>
            <van-button size="mini" @click="openStock(m)">库存</van-button>
            <van-button size="mini" type="primary" @click="openEdit(m)">编辑</van-button>
            <van-button size="mini" type="danger" @click="deleteMaterial(m.id, m.name)">删除</van-button>
          </template>
        </van-card>
      </van-list>
    </van-pull-refresh>
    </AppState>

    <!-- 新增/编辑弹窗 -->
    <van-popup v-model:show="showForm" position="bottom" round class="popup-form">
      <van-nav-bar :title="editingId ? '编辑材料' : '新增材料'" left-text="取消" @click-left="showForm = false" />
      <div class="popup-form-body">
        <van-form ref="formRef" @submit="saveMaterial" @failed="onFormFailed">
          <van-field v-model="form.code" label="序号" :readonly="!!editingId" placeholder="材料序号" :rules="rules.code" />
          <van-field v-model="form.name" label="名称" placeholder="材料名称" :rules="rules.name" />
          <van-field v-model="form.spec" label="规格" placeholder="如 1.2m / M8" />
          <van-field v-model="form.category" label="分类" placeholder="如 型材 / 标准件 / 辅料" />
          <van-field v-model="form.industry_attr1" label="行业属性1" placeholder="选填" />
          <van-field v-model="form.industry_attr2" label="行业属性2" placeholder="选填" />
          <van-field name="unit" label="单位">
            <template #input>
              <van-radio-group v-model="form.unit" direction="horizontal">
                <van-radio v-for="u in units" :key="u" :name="u">{{ u }}</van-radio>
              </van-radio-group>
            </template>
          </van-field>
          <van-field v-model="form.sale_price" label="售价" type="number" :rules="rules.sale_price" />
          <van-field v-model="form.safety_stock" label="安全库存" type="digit" :rules="rules.safety_stock" />
          <van-field v-model="form.remark" label="备注" placeholder="选填" />
        </van-form>
      </div>
      <div class="popup-form-footer">
        <van-button plain @click="showForm = false">取消</van-button>
        <van-button type="primary" @click="formRef?.submit?.()">保存</van-button>
      </div>
    </van-popup>

    <!-- 物料详情抽屉（PC 右侧 / 移动端底部）：基本信息 + 批次库存 -->
    <van-popup
      v-model:show="showStock"
      :position="isPC ? 'right' : 'bottom'"
      :style="isPC ? { width: '540px', height: '100vh' } : { height: '70%' }"
      round
    >
      <van-nav-bar :title="`${stockTarget?.name || '物料'} - 详情`" left-text="关闭" @click-left="showStock = false" />
      <div class="stock-detail">
        <div v-if="stockTarget" class="detail-grid">
          <div><span>序号</span><strong>{{ stockTarget.code }}</strong></div>
          <div><span>名称</span><strong>{{ stockTarget.name }}</strong></div>
          <div><span>规格</span><strong>{{ stockTarget.spec || '-' }}</strong></div>
          <div><span>分类</span><strong>{{ stockTarget.category || '-' }}</strong></div>
          <div><span>单位</span><strong>{{ stockTarget.unit }}</strong></div>
          <div><span>售价</span><strong>{{ stockTarget.sale_price }}</strong></div>
          <div><span>现存量</span><strong>{{ stockTarget.stock_qty }}</strong></div>
          <div><span>安全库存</span><strong>{{ stockTarget.safety_stock }}</strong></div>
          <div v-if="stockTarget.remark"><span>备注</span><strong>{{ stockTarget.remark }}</strong></div>
        </div>
        <div class="section-title">批次库存</div>
        <div v-if="batches.length === 0" style="text-align:center;color:#999;padding:32px 0">暂无批次库存</div>
        <table v-else class="batch-table">
          <thead>
            <tr>
              <th>批次号</th>
              <th style="width:20%">数量</th>
              <th style="width:20%">成本单价</th>
              <th style="width:25%">入库时间</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="b in batches" :key="b.id">
              <td>{{ b.lot_no }}</td>
              <td class="num-cell">{{ b.qty }}</td>
              <td class="num-cell">{{ b.cost_price }}</td>
              <td>{{ b.created_at?.substring(0, 10) || '-' }}</td>
            </tr>
          </tbody>
        </table>
      </div>
    </van-popup>
  </div>
</template>

<style scoped>
.filter-bar { display: flex; align-items: center; gap: 8px; padding-right: 16px; }
.filter-bar :deep(.van-search) { flex: 1; padding: 10px 0 10px 16px; }
.category-select {
  flex: none; border: 1px solid var(--color-border-strong); border-radius: var(--radius-sm);
  padding: 6px 8px; font-size: var(--font-sm); color: var(--color-text-1); background: #fff;
}
.pc-view { margin: 0 16px; }
.stock-detail { padding: 16px; }
.detail-grid {
  display: grid; grid-template-columns: repeat(2, 1fr); gap: 10px;
  background: var(--color-bg-subtle); border-radius: var(--radius-sm); padding: 12px; margin-bottom: 16px;
}
.detail-grid > div { display: flex; flex-direction: column; gap: 2px; font-size: var(--font-sm); }
.detail-grid span { color: var(--color-text-3); }
.detail-grid strong { color: var(--color-text-1); font-weight: 600; word-break: break-all; }
.section-title { font-size: var(--font-md); font-weight: 600; margin-bottom: 8px; }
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
.cell-name {
  display: block;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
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
.stock-warn {
  color: #ee0a24;
  font-weight: 600;
}

/* 批次表 */
.batch-table {
  width: 100%;
  border-collapse: collapse;
  font-size: 13px;
}
.batch-table th {
  background: #f5f7fa;
  color: #555;
  font-weight: 600;
  padding: 8px;
  text-align: left;
  border-bottom: 1px solid #e0e0e0;
}
.batch-table td {
  padding: 8px;
  border-bottom: 1px solid #f0f0f0;
}
</style>
