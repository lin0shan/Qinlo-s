<script setup lang="ts">
import { apiJson, ApiError, isQueuedResult, submitJson } from '../../../utils/request'
import { confirmDanger } from '../../../composables/useDangerAction'
import { computed, ref, watch, onMounted, onUnmounted } from 'vue'
import { useLayout } from '../../../composables/useLayout'
import StatusProgress from '../../../components/StatusProgress.vue'

type TagType = 'default' | 'primary' | 'success' | 'warning' | 'danger'

interface ApprovalStep {
  id: number; step_no: number; approver_id: number | null; approver_source: string
  status: string; comment: string; acted_at: string | null
}
interface ApprovalDoc {
  id: number; doc_type: string; doc_id: number; status: string; current_step: number
  applicant_id: number; org_id: number | null; amount: number
  created_at: string | null; finished_at: string | null; steps: ApprovalStep[]
}
interface User { id: number; username: string; display_name: string; role: string }
interface RequestItem {
  id: number; material_code: string; material_name: string; spec: string
  qty: number; unit_price: number; amount: number; remark: string
}
interface DocumentDetail {
  code?: string; title?: string; total_amount?: number; amount?: number
  needed_date?: string | null; remark?: string; reject_reason?: string
  supplier_name?: string; due_date?: string | null; payment_no?: string
  statement_id?: number; status?: string; created_at?: string | null
  items?: RequestItem[]
}

const props = defineProps<{
  show: boolean
  instance: ApprovalDoc | null
  users: User[]
  currentUserId: number | null
}>()
const emit = defineEmits<{
  (e: 'update:show', value: boolean): void
  (e: 'acted'): void
}>()

const { isPC } = useLayout()
const API = '/api/v1/approval'
const docLoading = ref(false)
const docError = ref('')
const doc = ref<DocumentDetail | null>(null)
const acting = ref(false)
const comment = ref('')

/** Esc 关闭详情弹窗 */
function onEsc(e: KeyboardEvent) {
  if (e.key === 'Escape' && props.show) popupShow.value = false
}
onMounted(() => window.addEventListener('keydown', onEsc))
onUnmounted(() => window.removeEventListener('keydown', onEsc))

const popupShow = computed({
  get: () => props.show,
  set: (v: boolean) => emit('update:show', v),
})

const docTypeLabel = computed(() => ({
  purchase_request: '采购请购单',
  payment_request: '付款申请单',
}[props.instance?.doc_type || ''] || props.instance?.doc_type || '业务单据'))

const title = computed(() => {
  const inst = props.instance
  if (!inst) return '单据详情'
  return `${docTypeLabel.value} #${inst.doc_id}`
})

/** 当前步骤是否由当前登录用户审批 */
const canAct = computed(() => {
  const inst = props.instance
  if (!inst) return false
  const step = inst.steps.find(s => s.step_no === inst.current_step && s.status === '待审批')
  return !!step && step.approver_id === props.currentUserId
})

const currentApprover = computed(() => {
  const inst = props.instance
  if (!inst) return '—'
  const approverId = inst.steps.find(s => s.step_no === inst.current_step && s.status === '待审批')?.approver_id ?? null
  return userName(approverId)
})

function userName(id: number | null) {
  return props.users.find(u => u.id === id)?.display_name || (id ? `ID${id}` : '—')
}
function stepType(status: string): TagType {
  const map: Record<string, TagType> = { '待审批': 'warning', '通过': 'success', '驳回': 'danger', '跳过': 'default' }
  return map[status] || 'default'
}
function formatMoney(value: number | undefined) {
  return `¥${Number(value ?? 0).toFixed(2)}`
}
function formatDate(value: string | null | undefined) {
  return value ? value.replace('T', ' ').slice(0, 16) : '—'
}

/** 打开弹窗时按单据类型拉取业务单据明细 */
watch(
  () => [props.show, props.instance?.doc_type, props.instance?.doc_id] as const,
  async ([visible, docType, docId]) => {
    doc.value = null
    docError.value = ''
    comment.value = ''
    if (!visible || !docType || !docId) return
    const url = docType === 'purchase_request'
      ? `/api/v1/procurement/requests/${docId}`
      : docType === 'payment_request'
        ? `/api/v1/settlement/payments/${docId}`
        : ''
    if (!url) {
      docError.value = '该单据类型暂不支持明细展示'
      return
    }
    docLoading.value = true
    try {
      doc.value = await apiJson<DocumentDetail>(url, { silent: true })
    } catch (err) {
      docError.value = err instanceof ApiError ? err.detail : '明细加载失败'
    } finally {
      docLoading.value = false
    }
  },
  { immediate: true },
)

async function act(approved: boolean) {
  const inst = props.instance
  if (!inst || !canAct.value) return
  if (!approved) {
    if (!await confirmDanger({
      level: 'medium',
      title: '驳回审批',
      message: '确认驳回该申请？驳回后需重新发起审批。',
    })) return
  }
  const finalComment = comment.value.trim() || (approved ? '同意' : '审批人驳回')
  acting.value = true
  const data = await submitJson(`${API}/instances/${inst.id}/act`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ approved, comment: finalComment }),
    successMessage: approved ? '已通过' : '已驳回',
  })
  acting.value = false
  if (isQueuedResult(data) || !data) return
  comment.value = ''
  emit('acted')
  popupShow.value = false
}
</script>

<template>
  <van-popup
    v-model:show="popupShow"
    position="bottom"
    round
    class="popup-detail"
    :style="{ height: isPC ? '84vh' : '90vh' }"
  >
    <van-nav-bar :title="title" left-text="关闭" left-arrow @click-left="popupShow = false" />

    <div class="detail-body">
      <div v-if="!instance" class="detail-empty">暂无审批实例</div>
      <template v-else>
        <!-- 基本信息 -->
        <div class="detail-section">
          <div class="section-title">基本信息</div>
          <div class="info-grid">
            <div><span class="info-label">单据编号</span><span class="info-value">{{ doc?.code || `#${instance.doc_id}` }}</span></div>
            <div v-if="doc?.title"><span class="info-label">请购标题</span><span class="info-value">{{ doc.title }}</span></div>
            <div><span class="info-label">申请人</span><span class="info-value">{{ userName(instance.applicant_id) }}</span></div>
            <div><span class="info-label">单据金额</span><span class="info-value">{{ formatMoney(doc?.total_amount ?? doc?.amount ?? instance.amount) }}</span></div>
            <div><span class="info-label">单据状态</span><span class="info-value">{{ doc?.status || instance.status }}</span></div>
            <div><span class="info-label">审批状态</span><span class="info-value">{{ instance.status }}</span></div>
            <div v-if="doc?.supplier_name"><span class="info-label">供应商</span><span class="info-value">{{ doc.supplier_name }}</span></div>
            <div v-if="doc?.due_date"><span class="info-label">到期日</span><span class="info-value">{{ formatDate(doc.due_date) }}</span></div>
            <div v-if="doc?.needed_date"><span class="info-label">需求日期</span><span class="info-value">{{ formatDate(doc.needed_date) }}</span></div>
            <div><span class="info-label">创建时间</span><span class="info-value">{{ formatDate(instance.created_at) }}</span></div>
          </div>
          <div v-if="doc?.remark" class="detail-note">备注：{{ doc.remark }}</div>
          <div v-if="doc?.reject_reason" class="detail-note danger">驳回原因：{{ doc.reject_reason }}</div>
        </div>

        <!-- 业务明细 -->
        <div class="detail-section">
          <div class="section-title">业务明细</div>
          <div v-if="docLoading" class="detail-empty">明细加载中…</div>
          <div v-else-if="docError" class="detail-empty danger">{{ docError }}</div>
          <template v-else-if="doc">
            <!-- 请购单明细 -->
            <template v-if="instance.doc_type === 'purchase_request'">
              <div v-if="isPC" class="pc-table-wrap">
                <table class="pc-table">
                  <thead>
                    <tr>
                      <th style="width:13%">物料编码</th>
                      <th style="width:20%">物料名称</th>
                      <th style="width:19%">规格</th>
                      <th style="width:8%" class="pc-num">数量</th>
                      <th style="width:11%" class="pc-num">参考单价</th>
                      <th style="width:10%" class="pc-num">小计</th>
                      <th style="width:19%">备注</th>
                    </tr>
                  </thead>
                  <tbody>
                    <tr v-for="item in doc.items || []" :key="item.id">
                      <td class="ellipsis">{{ item.material_code }}</td>
                      <td class="ellipsis" :title="item.material_name">{{ item.material_name }}</td>
                      <td class="ellipsis" :title="item.spec">{{ item.spec }}</td>
                      <td class="pc-num">{{ item.qty }}</td>
                      <td class="pc-num">{{ formatMoney(item.unit_price) }}</td>
                      <td class="pc-num">{{ formatMoney(item.amount) }}</td>
                      <td class="ellipsis" :title="item.remark || ''">{{ item.remark || '—' }}</td>
                    </tr>
                    <tr v-if="!doc.items?.length"><td colspan="7" class="detail-empty">暂无明细</td></tr>
                  </tbody>
                </table>
              </div>
              <div v-else>
                <div v-for="item in doc.items || []" :key="item.id" class="item-card">
                  <div class="item-head">{{ item.material_code }} · {{ item.material_name }}</div>
                  <div class="item-line">规格：{{ item.spec || '—' }}</div>
                  <div class="item-line">数量：{{ item.qty }} × {{ formatMoney(item.unit_price) }} = <b>{{ formatMoney(item.amount) }}</b></div>
                  <div v-if="item.remark" class="item-line">备注：{{ item.remark }}</div>
                </div>
                <div v-if="!doc.items?.length" class="detail-empty">暂无明细</div>
              </div>
            </template>

            <!-- 付款单明细 -->
            <template v-else-if="instance.doc_type === 'payment_request'">
              <div class="info-grid">
                <div><span class="info-label">付款单号</span><span class="info-value">{{ doc.code || '—' }}</span></div>
                <div><span class="info-label">付款金额</span><span class="info-value">{{ formatMoney(doc.amount) }}</span></div>
                <div><span class="info-label">关联对账单</span><span class="info-value">#{{ doc.statement_id ?? '—' }}</span></div>
                <div><span class="info-label">供应商</span><span class="info-value">{{ doc.supplier_name || '—' }}</span></div>
                <div><span class="info-label">账期到期日</span><span class="info-value">{{ formatDate(doc.due_date) }}</span></div>
                <div><span class="info-label">付款流水号</span><span class="info-value">{{ doc.payment_no || '—' }}</span></div>
              </div>
            </template>
            <div v-else class="detail-empty">暂无明细数据</div>
          </template>
        </div>

        <!-- 审批路径 -->
        <div class="detail-section">
          <div class="section-title">审批路径</div>
          <StatusProgress
            :steps="instance.steps.map(s => s.approver_source)"
            :current-index="instance.current_step - 1"
          />
          <div v-if="isPC" class="pc-table-wrap">
            <table class="pc-table">
              <thead>
                <tr>
                  <th style="width:90px">级别</th>
                  <th style="width:18%">审批来源</th>
                  <th style="width:14%">审批人</th>
                  <th style="width:10%">状态</th>
                  <th>审批意见</th>
                  <th style="width:150px">处理时间</th>
                </tr>
              </thead>
              <tbody>
                <tr v-for="s in instance.steps" :key="s.id">
                  <td>第{{ s.step_no }}级</td>
                  <td class="ellipsis">{{ s.approver_source }}</td>
                  <td class="ellipsis">{{ userName(s.approver_id) }}</td>
                  <td><van-tag :type="stepType(s.status)">{{ s.status }}</van-tag></td>
                  <td class="ellipsis">{{ s.comment || '—' }}</td>
                  <td class="ellipsis">{{ formatDate(s.acted_at) }}</td>
                </tr>
              </tbody>
            </table>
          </div>
          <div v-else>
            <div v-for="s in instance.steps" :key="s.id" class="step-row">
              <span class="step-no">第{{ s.step_no }}级</span>
              <span class="step-source">{{ s.approver_source }} · {{ userName(s.approver_id) }}</span>
              <van-tag :type="stepType(s.status)">{{ s.status }}</van-tag>
            </div>
          </div>
        </div>
      </template>
    </div>

    <!-- 审批操作：意见选填，未填写时按通过/驳回默认口径记录 -->
    <div v-if="instance && instance.status === '审批中'" class="detail-footer">
      <template v-if="canAct">
        <van-field
          v-model="comment"
          class="comment-field"
          rows="1"
          autosize
          type="textarea"
          placeholder="审批意见（选填，驳回建议说明原因）"
        />
        <div class="footer-actions">
          <van-button size="small" type="primary" :loading="acting" @click="act(true)">通过</van-button>
          <van-button size="small" :loading="acting" style="margin-left:8px" @click="act(false)">驳回</van-button>
        </div>
      </template>
      <span v-else class="no-permission">当前第 {{ instance.current_step }} 级由 {{ currentApprover }} 审批，请切换账号</span>
    </div>
  </van-popup>
</template>

<style scoped>
.detail-body {
  flex: 1;
  min-height: 0;
  padding: 12px 16px 20px;
  overflow-y: auto;
}
.detail-section { margin-bottom: 16px; }
.section-title { font-size: 14px; font-weight: 600; margin-bottom: 8px; color: #323233; }
.info-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(240px, 1fr));
  gap: 8px 16px;
  background: #f7f8fa;
  border-radius: 6px;
  padding: 10px 12px;
}
.info-grid > div { display: flex; gap: 8px; font-size: 13px; min-width: 0; }
.info-label { color: #969799; flex: none; }
.info-value { color: #323233; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.detail-note { margin-top: 8px; font-size: 13px; color: #646566; }
.detail-note.danger, .detail-empty.danger { color: #ee0a24; }
.detail-empty { text-align: center; padding: 16px 0; font-size: 13px; color: #969799; }
.item-card { border: 1px solid #ebedf0; border-radius: 6px; padding: 8px 10px; margin-bottom: 8px; font-size: 13px; }
.item-head { font-weight: 600; margin-bottom: 4px; }
.item-line { color: #646566; padding: 2px 0; }
.step-row { display: flex; align-items: center; gap: 8px; font-size: 13px; padding: 5px 0; }
.step-no { color: #1989fa; }
.step-source { flex: 1; color: #646566; }
.detail-footer {
  border-top: 1px solid #ebedf0;
  padding: 6px 16px 10px;
  text-align: right;
  background: #fff;
}
.comment-field {
  padding: 4px 0;
  text-align: left;
  border: 1px solid var(--color-border);
  border-radius: var(--radius-sm);
}
.footer-actions { margin-top: 8px; }
.no-permission { font-size: 12px; color: #ff976a; }
</style>
