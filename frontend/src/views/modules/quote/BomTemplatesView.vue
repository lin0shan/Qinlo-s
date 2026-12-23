<script setup lang="ts">
import { apiJson, isQueuedResult, submitJson } from '../../../utils/request'
import { focusFirstError, requiredRule, type FormFailedInfo, type FormRuleMap } from '../../../utils/formRules'
import { usePageState } from '../../../composables/usePageState'
import { confirmDanger } from '../../../composables/useDangerAction'
import { ref, onMounted } from 'vue'
import { useLayout } from '../../../composables/useLayout'
import AppState from '../../../components/AppState.vue'

const { state: pageState, error: pageError, run: runPage } = usePageState()
const API = '/api/v1/quote'

interface BomTemplate {
  id: number; code: string; name: string; items: { material_id: number | null; name: string; qty: number; spec: string }[]
  item_count: number; industry: string; created_at: string | null
}

const templates = ref<BomTemplate[]>([])
const total = ref(0)
const page = ref(1)
const loading = ref(false)
const refreshing = ref(false)
const showForm = ref(false)
const editingId = ref<number | null>(null)
const formRef = ref<{ scrollToField?: (name: string) => void; submit?: () => void } | null>(null)

const form = ref({
  code: '', name: '', industry: '',
  items: [] as { material_id: number | null; name: string; qty: number; spec: string }[],
})

const formItem = ref({ material_id: null as number | null, name: '', qty: 1, spec: '' })

const rules: FormRuleMap = {
  code: [requiredRule('请填写模板编号')],
  name: [requiredRule('请填写模板名称')],
}

function onFormFailed(info: FormFailedInfo) {
  focusFirstError(formRef, info)
}

async function fetchTemplates(showRefresh = false) {
  if (showRefresh) refreshing.value = true
  await runPage(async () => {
    const params = new URLSearchParams({ page: String(page.value), page_size: '20' })
    const data = await apiJson<{ items: BomTemplate[]; total: number }>(`${API}/bom-templates?${params}`, { silent: true })
    templates.value = data.items || []
    total.value = data.total || 0
    return data
  }, { isEmpty: data => !data?.items?.length })
  refreshing.value = false
}

async function onLoad() {
  if (loading.value || templates.value.length >= total.value) return
  page.value++
  loading.value = true
  const params = new URLSearchParams({ page: String(page.value), page_size: '20' })
  const data = await apiJson<{ items: BomTemplate[]; total: number }>(`${API}/bom-templates?${params}`, { silent: true })
  templates.value = [...templates.value, ...(data.items || [])]
  total.value = data.total || 0
  loading.value = false
}

function onRefresh() { page.value = 1; fetchTemplates(true) }

function openCreate() {
  editingId.value = null
  form.value = { code: '', name: '', industry: '', items: [] }
  showForm.value = true
}

function openEdit(tpl: BomTemplate) {
  editingId.value = tpl.id
  form.value = {
    code: tpl.code, name: tpl.name, industry: tpl.industry,
    items: tpl.items.map(i => ({ ...i })),
  }
  showForm.value = true
}

function addFormItem() {
  if (!formItem.value.name.trim()) return
  form.value.items.push({ ...formItem.value })
  formItem.value = { material_id: null, name: '', qty: 1, spec: '' }
}

function removeFormItem(index: number) {
  form.value.items.splice(index, 1)
}

async function saveTemplate() {
  const url = editingId.value ? `${API}/bom-templates/${editingId.value}` : `${API}/bom-templates`
  const method = editingId.value ? 'PUT' : 'POST'
  const body = editingId.value
    ? { name: form.value.name, items: form.value.items, industry: form.value.industry }
    : form.value
  const data = await submitJson(url, {
    method, headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
    successMessage: editingId.value ? '更新成功' : '创建成功',
  })
  if (isQueuedResult(data) || !data) return
  showForm.value = false
  await fetchTemplates()
}

async function deleteTemplate(id: number, name: string) {
  if (!await confirmDanger({ level: 'medium', title: '确认删除', message: `删除BOM模板「${name}」？` })) return
  const data = await submitJson(`${API}/bom-templates/${id}`, { method: 'DELETE', successMessage: '删除成功' })
  if (isQueuedResult(data) || !data) return
  await fetchTemplates()
}

const { isPC } = useLayout()

onMounted(() => fetchTemplates())
</script>

<template>
  <div class="page">
    <van-nav-bar title="BOM模板管理" fixed placeholder />
    <van-button type="primary" block @click="openCreate" style="margin:8px 16px">新建BOM模板</van-button>

    <AppState :state="pageState" :error="pageError" @retry="fetchTemplates">
    <van-pull-refresh v-model="refreshing" @refresh="onRefresh" success-text="刷新成功">
      <van-list v-model:loading="loading" :finished="templates.length >= total" finished-text="没有更多了" @load="onLoad">

        <!-- PC 表格 -->
        <div v-if="isPC" class="data-table-wrap">
          <table class="data-table">
            <thead>
              <tr>
                <th style="width:4%">#</th>
                <th style="width:10%">编号</th>
                <th>名称</th>
                <th style="width:8%">行业</th>
                <th style="width:5%">材料数</th>
                <th style="width:14%">操作</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="(tpl, idx) in templates" :key="tpl.id">
                <td>{{ idx + 1 }}</td>
                <td><code class="cell-code">{{ tpl.code }}</code></td>
                <td>{{ tpl.name }}</td>
                <td>{{ tpl.industry || '-' }}</td>
                <td class="num-cell">{{ tpl.item_count }}项</td>
                <td>
                  <van-button size="mini" type="primary" @click="openEdit(tpl)">编辑</van-button>
                  <van-button size="mini" type="danger" @click="deleteTemplate(tpl.id, tpl.name)">删除</van-button>
                </td>
              </tr>
            </tbody>
          </table>
        </div>

        <!-- 移动端卡片 -->
        <template v-else>
          <van-card v-for="(tpl, idx) in templates" :key="tpl.id" :title="`${idx + 1}. ${tpl.name}`">
            <template #desc>
              <span style="font-size:12px;color:#999">{{ tpl.code }} | {{ tpl.industry || '-' }}</span>
            </template>
            <template #tags>
              <van-tag color="#1989fa">{{ tpl.item_count }}项材料</van-tag>
            </template>
            <template #footer>
              <van-button size="mini" type="primary" @click="openEdit(tpl)">编辑</van-button>
              <van-button size="mini" type="danger" @click="deleteTemplate(tpl.id, tpl.name)">删除</van-button>
            </template>
          </van-card>
        </template>
      </van-list>
    </van-pull-refresh>
    </AppState>

    <!-- 新建/编辑弹窗 -->
    <van-popup v-model:show="showForm" position="bottom" round class="popup-form">
      <van-nav-bar :title="editingId ? '编辑BOM模板' : '新建BOM模板'" left-text="取消" @click-left="showForm = false" />
      <div class="popup-form-body">
        <van-form ref="formRef" @submit="saveTemplate" @failed="onFormFailed">
          <van-field v-model="form.code" label="编号" :readonly="!!editingId" placeholder="模板编号" :rules="rules.code" />
          <van-field v-model="form.name" label="名称" placeholder="模板名称" :rules="rules.name" />
          <van-field v-model="form.industry" label="行业" placeholder="如 machining" />

          <div class="section-title">材料明细（{{ form.items.length }}项）</div>
          <div v-for="(item, i) in form.items" :key="i" class="item-row">
            <span class="item-name">{{ item.name }}</span>
            <span class="item-detail">{{ item.spec || '-' }} x {{ item.qty }}</span>
            <van-icon name="cross" color="#ee0a24" role="button" tabindex="0" aria-label="移除材料" @click="removeFormItem(i)" @keydown.enter.prevent="removeFormItem(i)" />
          </div>

          <div class="add-item-row">
            <van-field v-model="formItem.name" label="名称" placeholder="材料名称" style="flex:2" />
            <van-field v-model="formItem.spec" label="规格" placeholder="选填" style="flex:1" />
            <van-field v-model="formItem.qty" label="数量" type="digit" style="flex:1" />
          </div>
          <van-button size="small" type="primary" @click="addFormItem" style="margin:4px 0">添加材料</van-button>
        </van-form>
      </div>
      <div class="popup-form-footer">
        <van-button plain @click="showForm = false">取消</van-button>
        <van-button type="primary" @click="formRef?.submit?.()">保存</van-button>
      </div>
    </van-popup>
  </div>
</template>

<style scoped>
.data-table-wrap { overflow-x: auto; }
.data-table { width: 100%; table-layout: fixed; border-collapse: collapse; font-size: 13px; background: #fff; border: 1px solid #d8d8d8; border-radius: 8px; overflow: hidden; }
.data-table th { background: #f5f7fa; color: #555; font-weight: 600; padding: 10px 8px; text-align: left; white-space: nowrap; border: 1px solid #e0e0e0; }
.data-table td { padding: 10px 8px; border: 1px solid #e9e9e9; vertical-align: middle; }
.data-table tbody tr:nth-child(even) { background: #fafbfc; }
.data-table tbody tr:hover { background: #edf4ff; }
.num-cell { text-align: right; font-variant-numeric: tabular-nums; }
.cell-code { display: inline-block; font-size: 12px; background: #f5f5f5; padding: 2px 6px; border-radius: 3px; }

.section-title { font-weight: 600; margin: 12px 0 6px; padding: 0 16px; }
.item-row { display: flex; align-items: center; justify-content: space-between; background: #f5f7fa; padding: 8px 16px; margin: 4px 0; border-radius: 6px; font-size: 13px; }
.item-name { font-weight: 500; }
.item-detail { color: #999; font-size: 12px; }
.add-item-row { display: flex; gap: 4px; padding: 0 16px; }
</style>