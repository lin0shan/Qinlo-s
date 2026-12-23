<script setup lang="ts">
import { apiJson, isQueuedResult, submitJson } from '../../../utils/request'
import { focusFirstError, requiredRule, numberRule, type FormFailedInfo, type FormRuleMap } from '../../../utils/formRules'
import { usePageState } from '../../../composables/usePageState'
import { confirmDanger } from '../../../composables/useDangerAction'
import { useLayout } from '../../../composables/useLayout'
import { ref, onMounted } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { showToast } from 'vant'
import AppState from '../../../components/AppState.vue'
import StatusBadge from '../../../components/StatusBadge.vue'

type TagType = 'default' | 'primary' | 'success' | 'warning' | 'danger'

const route = useRoute()
const router = useRouter()
const { isPC } = useLayout()
const { state: pageState, error: pageError, run: runPage } = usePageState()
const API = '/api/v1/kanban'
const orderId = Number(route.params.id)

interface TaskStep {
  id: number; seq: number; type: string; name: string; status: string
  assignee: string; start_time: string | null; end_time: string | null
  labor_minutes: number; photo_count: number
}

interface WorkOrder {
  id: number; code: string; title: string; customer: string; customer_phone: string
  attachment_urls: string; requirement: string; quote: number
  deadline: string | null; status: string; created_at: string | null
  steps: TaskStep[]
}

const order = ref<WorkOrder | null>(null)
const showEdit = ref(false)
const showStepForm = ref(false)
const editingStepId = ref<number | null>(null)
const editFormRef = ref<{ scrollToField?: (name: string) => void; submit?: () => void } | null>(null)
const stepFormRef = ref<{ scrollToField?: (name: string) => void; submit?: () => void } | null>(null)

const editForm = ref({
  title: '', customer: '', customer_phone: '', requirement: '', quote: 0, deadline: '', status: '',
})

const stepForm = ref({ seq: 1, type: '', name: '', assignee: '' })

const editRules: FormRuleMap = {
  title: [requiredRule('请填写工单标题')],
  customer_phone: [{ pattern: /^1[3-9]\d{9}$/, message: '请输入正确的 11 位手机号', trigger: 'onBlur' }],
  quote: [numberRule('报价必须为非负数字', { min: 0 })],
}
const stepRules: FormRuleMap = {
  seq: [requiredRule('请填写顺序'), numberRule('顺序必须为正整数', { min: 1, integer: true })],
  name: [requiredRule('请填写步骤名称')],
}

function onEditFailed(info: FormFailedInfo) { focusFirstError(editFormRef, info) }
function onStepFailed(info: FormFailedInfo) { focusFirstError(stepFormRef, info) }

/* 照片弹窗 */
const showPhotos = ref(false)
const currentStep = ref<TaskStep | null>(null)
const photos = ref<{ id: number; file_path: string; remark: string; uploaded_at: string }[]>([])
const photoRemark = ref('')
const photoFile = ref<File | null>(null)
const photoLoading = ref(false)

async function fetchOrder() {
  await runPage(async () => {
    const data = await apiJson<WorkOrder>(`${API}/work-orders/${orderId}`, { silent: true })
    order.value = data as WorkOrder
    return data
  })
}

function openEdit() {
  if (!order.value) return
  editForm.value = {
    title: order.value.title, customer: order.value.customer,
    customer_phone: order.value.customer_phone, requirement: order.value.requirement,
    quote: order.value.quote, deadline: order.value.deadline?.substring(0, 10) || '',
    status: order.value.status,
  }
  showEdit.value = true
}

async function saveEdit() {
  const body = { ...editForm.value }
  if (!body.deadline) delete (body as Record<string, unknown>).deadline
  const data = await submitJson(`${API}/work-orders/${orderId}`, {
    method: 'PUT', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body),
    successMessage: '更新成功',
  })
  if (isQueuedResult(data) || !data) return
  showEdit.value = false
  await fetchOrder()
}

function openCreateStep() {
  editingStepId.value = null
  const nextSeq = (order.value?.steps.length || 0) + 1
  stepForm.value = { seq: nextSeq, type: '', name: '', assignee: '' }
  showStepForm.value = true
}

function openEditStep(step: TaskStep) {
  editingStepId.value = step.id
  stepForm.value = { seq: step.seq, type: step.type, name: step.name, assignee: step.assignee }
  showStepForm.value = true
}

async function saveStep() {
  const isEdit = !!editingStepId.value
  const data = await submitJson(
    isEdit ? `${API}/steps/${editingStepId.value}` : `${API}/work-orders/${orderId}/steps`,
    {
      method: isEdit ? 'PUT' : 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(stepForm.value),
      successMessage: isEdit ? '更新成功' : '步骤创建成功',
    },
  )
  if (isQueuedResult(data) || !data) return
  showStepForm.value = false
  await fetchOrder()
}

async function deleteStep(step: TaskStep) {
  if (!await confirmDanger({ level: 'medium', title: '确认删除', message: `删除步骤「${step.name}」？` })) return
  const data = await submitJson(`${API}/steps/${step.id}`, { method: 'DELETE', successMessage: '删除成功' })
  if (isQueuedResult(data) || !data) return
  await fetchOrder()
}

async function startStep(step: TaskStep) {
  const data = await submitJson(`${API}/steps/${step.id}/start`, { method: 'POST', successMessage: '已开工' })
  if (isQueuedResult(data) || !data) return
  await fetchOrder()
}

async function completeStep(step: TaskStep) {
  const data = await submitJson<{ labor_minutes: number }>(`${API}/steps/${step.id}/complete`, { method: 'POST' })
  if (isQueuedResult(data) || !data) return
  showToast(`已完工，工时${data.labor_minutes}分钟`)
  await fetchOrder()
}

/* 照片管理 */
async function openPhotos(step: TaskStep) {
  currentStep.value = step
  showPhotos.value = true
  photoRemark.value = ''
  photoFile.value = null
  await fetchPhotos(step.id)
}

async function fetchPhotos(stepId: number) {
  const data = await apiJson<typeof photos.value>(`${API}/steps/${stepId}/photos`, { silent: true })
  photos.value = data as typeof photos.value
}

function onFileChange(e: Event) {
  const target = e.target as HTMLInputElement
  if (target.files && target.files[0]) photoFile.value = target.files[0]
}

async function uploadPhoto() {
  if (!photoFile.value || !currentStep.value) { showToast('请选择照片'); return }
  const formData = new FormData()
  formData.append('file', photoFile.value)
  formData.append('remark', photoRemark.value)
  // 文件上传不可离线入队，避免暂存空文件体
  const data = await submitJson(`${API}/steps/${currentStep.value.id}/photos`, {
    method: 'POST', body: formData, offlineQueue: false, successMessage: '上传成功',
  })
  if (!data) return
  photoFile.value = null
  photoRemark.value = ''
  await fetchPhotos(currentStep.value.id)
  await fetchOrder()
}

async function deletePhoto(photoId: number) {
  if (!await confirmDanger({ level: 'low', title: '确认删除', message: '删除此照片？' })) return
  const data = await submitJson(`${API}/photos/${photoId}`, { method: 'DELETE', successMessage: '删除成功' })
  if (isQueuedResult(data) || !data || !currentStep.value) return
  await fetchPhotos(currentStep.value.id)
  await fetchOrder()
}

function exportSingle() {
  window.open(`${API}/work-orders/${orderId}/export`, '_blank')
}

function stepStatusType(status: string): TagType {
  if (status === '完工') return 'success'
  if (status === '进行中') return 'warning'
  return 'default'
}

onMounted(fetchOrder)
</script>

<template>
  <div class="page">
    <van-nav-bar title="工单详情" left-arrow @click-left="router.back()" fixed placeholder />

    <AppState :state="pageState" :error="pageError" @retry="fetchOrder">
      <div v-if="order" class="order-content">
        <!-- 工单信息 -->
        <div class="info-card">
          <div class="info-header">
            <span class="info-code">{{ order.code }}</span>
            <StatusBadge :status="order.status" />
          </div>
          <div class="info-title">{{ order.title }}</div>
          <div class="info-grid">
            <div class="info-row"><span>客户：</span>{{ order.customer || '-' }}</div>
            <div class="info-row"><span>电话：</span>{{ order.customer_phone || '-' }}</div>
            <div class="info-row"><span>报价：</span>{{ order.quote }}</div>
            <div class="info-row"><span>交付：</span>{{ order.deadline?.substring(0, 10) || '-' }}</div>
            <div class="info-row full"><span>要求：</span>{{ order.requirement || '-' }}</div>
          </div>
          <div class="info-actions">
            <van-button size="small" type="primary" @click="openEdit">编辑</van-button>
            <van-button size="small" type="warning" @click="exportSingle">导出</van-button>
          </div>
        </div>

        <!-- 步骤列表：移动端卡片 / PC 端固定列宽表格 -->
        <div class="section-head">
          <div class="section-title">工序步骤</div>
          <van-button size="small" type="primary" plain @click="openCreateStep">添加步骤</van-button>
        </div>

        <div v-if="isPC" class="pc-table-wrap">
          <table class="pc-table step-table">
            <thead>
              <tr>
                <th style="width:60px">顺序</th>
                <th style="width:20%">步骤名称</th>
                <th style="width:12%">类型</th>
                <th style="width:12%">状态</th>
                <th style="width:12%">负责人</th>
                <th style="width:10%">工时</th>
                <th style="width:10%">照片</th>
                <th style="width:14%">操作</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="step in order.steps" :key="step.id">
                <td>{{ step.seq }}</td>
                <td class="ellipsis">{{ step.name }}</td>
                <td class="ellipsis">{{ step.type || '-' }}</td>
                <td><StatusBadge :status="step.status" /></td>
                <td class="ellipsis">{{ step.assignee || '-' }}</td>
                <td>{{ step.labor_minutes || 0 }}min</td>
                <td>{{ step.photo_count || 0 }}</td>
                <td>
                  <div class="step-actions">
                    <van-button v-if="step.status === '待开工'" size="mini" type="success" @click="startStep(step)">开工</van-button>
                    <van-button v-if="step.status === '进行中'" size="mini" type="success" @click="completeStep(step)">完工</van-button>
                    <van-button size="mini" @click="openPhotos(step)">照片</van-button>
                    <van-button v-if="step.status !== '完工'" size="mini" type="primary" @click="openEditStep(step)">编辑</van-button>
                    <van-button v-if="step.status !== '完工'" size="mini" type="danger" @click="deleteStep(step)">删除</van-button>
                  </div>
                </td>
              </tr>
              <tr v-if="!order.steps.length"><td colspan="8" class="pc-empty">暂无步骤</td></tr>
            </tbody>
          </table>
        </div>

        <div v-else>
          <div v-for="step in order.steps" :key="step.id" class="step-card">
            <div class="step-header">
              <span class="step-seq">{{ step.seq }}</span>
              <span class="step-name">{{ step.name }}</span>
              <van-tag :type="stepStatusType(step.status)" size="medium">{{ step.status }}</van-tag>
            </div>
            <div class="step-meta">
              <span v-if="step.type">{{ step.type }}</span>
              <span v-if="step.assignee"> | {{ step.assignee }}</span>
              <span v-if="step.labor_minutes"> | {{ step.labor_minutes }}min</span>
              <span v-if="step.photo_count"> | {{ step.photo_count }}张照片</span>
            </div>
            <div class="step-actions">
              <van-button v-if="step.status === '待开工'" size="mini" type="success" @click="startStep(step)">开工</van-button>
              <van-button v-if="step.status === '进行中'" size="mini" type="success" @click="completeStep(step)">完工</van-button>
              <van-button size="mini" @click="openPhotos(step)">照片({{ step.photo_count }})</van-button>
              <van-button v-if="step.status !== '完工'" size="mini" type="primary" @click="openEditStep(step)">编辑</van-button>
              <van-button v-if="step.status !== '完工'" size="mini" type="danger" @click="deleteStep(step)">删除</van-button>
            </div>
          </div>
          <div v-if="!order.steps.length" class="empty-tip">暂无步骤</div>
        </div>
      </div>
    </AppState>

    <!-- 编辑工单弹窗 -->
    <van-popup v-model:show="showEdit" position="bottom" round class="popup-form">
      <van-nav-bar title="编辑工单" left-text="取消" @click-left="showEdit = false" />
      <div class="popup-form-body">
        <van-form ref="editFormRef" @submit="saveEdit" @failed="onEditFailed">
          <van-field v-model="editForm.title" label="标题" :rules="editRules.title" />
          <van-field v-model="editForm.customer" label="客户" />
          <van-field v-model="editForm.customer_phone" label="客户电话" :rules="editRules.customer_phone" />
          <van-field v-model="editForm.quote" label="报价" type="number" :rules="editRules.quote" />
          <van-field v-model="editForm.deadline" label="交付日期" type="date" />
          <van-field v-model="editForm.status" label="状态" />
          <van-field v-model="editForm.requirement" label="要求" type="textarea" rows="2" />
        </van-form>
      </div>
      <div class="popup-form-footer">
        <van-button plain @click="showEdit = false">取消</van-button>
        <van-button type="primary" @click="editFormRef?.submit?.()">保存</van-button>
      </div>
    </van-popup>

    <!-- 步骤弹窗 -->
    <van-popup v-model:show="showStepForm" position="bottom" round class="popup-form">
      <van-nav-bar :title="editingStepId ? '编辑步骤' : '新增步骤'" left-text="取消" @click-left="showStepForm = false" />
      <div class="popup-form-body">
        <van-form ref="stepFormRef" @submit="saveStep" @failed="onStepFailed">
          <van-field v-model="stepForm.seq" label="顺序" type="digit" :rules="stepRules.seq" />
          <van-field v-model="stepForm.type" label="工序类型" placeholder="如 车/铣/刨/磨" />
          <van-field v-model="stepForm.name" label="步骤名称" :rules="stepRules.name" />
          <van-field v-model="stepForm.assignee" label="负责人" />
        </van-form>
      </div>
      <div class="popup-form-footer">
        <van-button plain @click="showStepForm = false">取消</van-button>
        <van-button type="primary" @click="stepFormRef?.submit?.()">保存</van-button>
      </div>
    </van-popup>

    <!-- 照片弹窗 -->
    <van-popup v-model:show="showPhotos" position="bottom" round class="popup-form popup-detail">
      <van-nav-bar :title="`${currentStep?.name} - 完工照片`" left-text="关闭" @click-left="showPhotos = false" />
      <div class="popup-form-body">
        <div class="upload-row">
          <input type="file" accept="image/*" @change="onFileChange" class="file-input" aria-label="选择照片" />
          <van-field v-model="photoRemark" label="备注" placeholder="选填" style="flex:1" />
          <van-button size="small" type="primary" :loading="photoLoading" @click="uploadPhoto">上传</van-button>
        </div>
        <div class="photo-grid">
          <div v-for="p in photos" :key="p.id" class="photo-item">
            <img :src="p.file_path" :alt="p.remark || '完工照片'" class="photo-img" />
            <div class="photo-meta">{{ p.remark || '' }}</div>
            <van-button size="mini" type="danger" @click="deletePhoto(p.id)">删除</van-button>
          </div>
        </div>
        <div v-if="!photos.length" class="empty-tip">暂无照片</div>
      </div>
    </van-popup>
  </div>
</template>

<style scoped>
.info-card { background: #fff; border-radius: 8px; padding: 16px; margin-bottom: 16px; }
.info-header { display: flex; justify-content: space-between; align-items: center; margin-bottom: 8px; }
.info-code { font-size: 14px; color: var(--color-primary); font-weight: 600; }
.info-title { font-size: 18px; font-weight: 600; margin-bottom: 8px; }
.info-row { font-size: 13px; color: var(--color-text-2); padding: 2px 0; }
.info-row span { color: var(--color-text-3); }
.info-actions { margin-top: 12px; display: flex; gap: 8px; }

.section-head { display: flex; align-items: center; justify-content: space-between; margin: 16px 0 8px; }
.section-title { font-weight: 600; font-size: 15px; }
.step-table .step-actions { justify-content: flex-start; flex-wrap: wrap; }

.step-card { background: #fff; border-radius: 8px; padding: 12px; margin-bottom: 8px; }
.step-header { display: flex; align-items: center; gap: 8px; margin-bottom: 4px; }
.step-seq { background: var(--color-primary); color: #fff; border-radius: 50%; width: 24px; height: 24px; display: flex; align-items: center; justify-content: center; font-size: 12px; font-weight: 600; }
.step-name { flex: 1; font-weight: 500; }
.step-meta { font-size: 12px; color: var(--color-text-3); margin-bottom: 8px; }
.step-actions { display: flex; gap: 6px; flex-wrap: wrap; }

.empty-tip { text-align: center; color: var(--color-text-3); padding: 16px 0; }
.upload-row { display: flex; align-items: center; gap: 8px; margin-bottom: 16px; }
.file-input { font-size: 13px; }
.photo-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(140px, 1fr)); gap: 12px; }
.photo-item { text-align: center; }
.photo-img { width: 100%; border-radius: 6px; }
.photo-meta { font-size: 12px; color: var(--color-text-3); margin: 4px 0; }

.pc-layout .order-content { padding: 0; }
.pc-layout .info-grid { display: grid; grid-template-columns: repeat(2, 1fr); gap: 4px 24px; }
.pc-layout .info-row.full { grid-column: 1 / -1; }
</style>
