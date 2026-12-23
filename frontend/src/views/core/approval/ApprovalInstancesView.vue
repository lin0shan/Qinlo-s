<script setup lang="ts">
import { apiJson, isQueuedResult, submitJson } from '../../../utils/request'
import { usePageState } from '../../../composables/usePageState'
import { confirmDanger } from '../../../composables/useDangerAction'
import { ref, onMounted, watch, nextTick } from 'vue'
import { useRoute } from 'vue-router'
import { showToast } from 'vant'
import { useLayout } from '../../../composables/useLayout'
import { useApprovalFilter, canActOn, docTypeName } from '../../../composables/useApprovalFilter'
import AppState from '../../../components/AppState.vue'
import ApprovalDetailPopup from './ApprovalDetailPopup.vue'

interface ApprovalStep {
  id: number; step_no: number; approver_id: number | null; approver_source: string
  status: string; comment: string; acted_at: string | null
}
interface Instance {
  id: number; doc_type: string; doc_id: number; status: string; current_step: number
  applicant_id: number; org_id: number | null; amount: number
  created_at: string | null; finished_at: string | null; steps: ApprovalStep[]
}
interface User { id: number; username: string; display_name: string; role: string; org_id: number | null }

const API = '/api/v1/approval'
const { isPC } = useLayout()
const { state: pageState, error: pageError, run: runPage } = usePageState()
const instances = ref<Instance[]>([])
const users = ref<User[]>([])
const statusFilter = ref('审批中')

// 单据详情弹窗
const detailShow = ref(false)
const detailInstance = ref<Instance | null>(null)

// 当前登录用户（登录时写入 localStorage.auth_user）
const currentUserId = ref<number | null>(null)
const currentUserName = ref('')
function loadCurrentUser() {
  try {
    const raw = localStorage.getItem('auth_user')
    if (raw) {
      const u = JSON.parse(raw)
      currentUserId.value = u.user_id ?? null
      currentUserName.value = u.display_name || u.username || ''
    }
  } catch { /* 忽略解析异常 */ }
}
loadCurrentUser()

const route = useRoute()
watch(() => route.fullPath, loadCurrentUser)

const { scope, docType, keyword, counts, filtered, userName } = useApprovalFilter(
  instances,
  users,
  currentUserId,
  { defaultScope: 'mine' },
)

function canAct(inst: Instance): boolean {
  return canActOn(inst, currentUserId.value)
}
async function fetchData() {
  await runPage(async () => {
    const [i, u] = await Promise.all([
      apiJson<{ items: Instance[] }>(`${API}/instances?status=${statusFilter.value}&page_size=100`, { silent: true }),
      apiJson<{ items: User[] }>('/api/v1/auth/users', { silent: true }),
    ])
    instances.value = i.items || []
    users.value = u.items || []
    return i
  }, { isEmpty: data => !data?.items?.length })
}

function openDetail(inst: Instance) {
  detailInstance.value = inst
  detailShow.value = true
}

async function onApprovalActed() {
  const handledId = detailInstance.value?.id
  await fetchData()
  await nextTick()
  const next = filtered.value.find(i => i.id !== handledId && canAct(i))
  if (next) {
    detailInstance.value = next
    detailShow.value = true
  }
}

async function act(instance: Instance, approved: boolean) {
  if (!canAct(instance)) {
    const step = instance.steps.find(s => s.step_no === instance.current_step && s.status === '待审批')
    const approver = step ? userName(step.approver_id) : '—'
    showToast(`当前审批人为 ${approver}，请切换该账号操作`)
    return
  }
  let comment = '同意'
  if (!approved) {
    if (!await confirmDanger({
      level: 'medium',
      title: '驳回审批',
      message: '确认驳回该申请？驳回后需重新发起审批。',
      confirmText: '驳回',
    })) return
    comment = '审批人驳回'
  }
  const data = await submitJson(`${API}/instances/${instance.id}/act`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ approved, comment }),
    successMessage: approved ? '已通过' : '已驳回',
  })
  if (isQueuedResult(data) || !data) return
  await fetchData()
}

function onStatusChange() {
  fetchData()
}

onMounted(fetchData)
</script>

<template>
  <div class="page" :class="{ pc: isPC }">
    <van-nav-bar title="审批工作台" fixed placeholder>
      <template #right>
        <select v-model="statusFilter" @change="onStatusChange">
          <option value="审批中">审批中</option>
          <option value="通过">已通过</option>
          <option value="驳回">已驳回</option>
          <option value="">全部</option>
        </select>
      </template>
    </van-nav-bar>

    <div class="login-hint">
      当前登录：{{ currentUserName || '未登录' }}
      <span v-if="!currentUserId">（请重新登录）</span>
    </div>

    <AppState :state="pageState" :error="pageError" empty-text="暂无审批实例" @retry="fetchData">
    <!-- 范围切换与筛选 -->
    <div class="filter-bar">
      <van-tabs v-model:active="scope" type="card" animated>
        <van-tab name="mine" :title="`待我审批 ${counts.mine}`" />
        <van-tab name="applicant" :title="`我发起的 ${counts.applicant}`" />
        <van-tab name="all" :title="`全部 ${counts.all}`" />
      </van-tabs>
      <div class="filter-row">
        <select v-model="docType" class="filter-select">
          <option value="">全部单据</option>
          <option value="purchase_request">采购请购单</option>
          <option value="payment_request">付款申请单</option>
        </select>
        <van-search
          v-model="keyword"
          class="filter-search"
          shape="round"
          placeholder="搜索单据编号 / 申请人"
          background="transparent"
        />
      </div>
    </div>

    <!-- PC 端审批实例列表 -->
    <div v-if="isPC" class="pc-table-wrap">
      <table class="pc-table">
        <thead>
          <tr>
            <th style="width:18%">单据</th>
            <th style="width:12%">申请人</th>
            <th style="width:11%" class="pc-num">金额</th>
            <th style="width:10%">当前层级</th>
            <th style="width:9%">状态</th>
            <th style="width:40%">操作</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="inst in filtered" :key="inst.id">
            <td class="ellipsis">{{ docTypeName(inst.doc_type) }} #{{ inst.doc_id }}</td>
            <td class="ellipsis">{{ userName(inst.applicant_id) }}</td>
            <td class="pc-num">¥{{ inst.amount }}</td>
            <td>第 {{ inst.current_step }} 级</td>
            <td>
              <van-tag :type="inst.status === '通过' ? 'success' : inst.status === '驳回' ? 'danger' : 'primary'">
                {{ inst.status }}
              </van-tag>
            </td>
            <td>
              <van-button size="mini" type="primary" plain @click="openDetail(inst)">详情</van-button>
              <template v-if="inst.steps.some(s => s.step_no === inst.current_step && s.status === '待审批')">
                <template v-if="canAct(inst)">
                  <van-button size="mini" type="primary" style="margin-left:6px" @click="act(inst, true)">通过</van-button>
                  <van-button size="mini" style="margin-left:6px" @click="act(inst, false)">驳回</van-button>
                </template>
                <span v-else class="no-permission">
                  当前第 {{ inst.current_step }} 级由 {{ userName(inst.steps.find(s => s.step_no === inst.current_step)?.approver_id ?? null) }} 审批，请切换账号
                </span>
              </template>
            </td>
          </tr>
          <tr v-if="filtered.length === 0"><td colspan="6" class="pc-empty">暂无审批实例</td></tr>
        </tbody>
      </table>
    </div>
    <div v-else>
      <van-cell
        v-for="inst in filtered"
        :key="inst.id"
        :title="`${docTypeName(inst.doc_type)} #${inst.doc_id} · ¥${inst.amount}`"
        :label="`申请人 ${userName(inst.applicant_id)} · 当前第 ${inst.current_step} 级`"
        is-link
        @click="openDetail(inst)"
      >
        <template #value>
          <van-tag :type="inst.status === '通过' ? 'success' : inst.status === '驳回' ? 'danger' : 'primary'">
            {{ inst.status }}
          </van-tag>
        </template>
      </van-cell>
      <van-empty v-if="filtered.length === 0" description="暂无审批实例" />
    </div>
    </AppState>

    <ApprovalDetailPopup
      v-model:show="detailShow"
      :instance="detailInstance"
      :users="users"
      :current-user-id="currentUserId"
      @acted="onApprovalActed"
    />
  </div>
</template>

<style scoped>
.page { padding-bottom: 20px; }
.login-hint { padding: 6px 16px; font-size: 12px; color: #646566; }
.pc .login-hint { display: none; }
.no-permission { font-size: 11px; color: #ff976a; }
select { border: 1px solid #dcdee0; border-radius: 4px; padding: 4px; font-size: 12px; }
.pc-empty { text-align: center; color: #969799; padding: 24px 0; }
.filter-bar { margin: 8px 16px; }
.filter-bar :deep(.van-tabs) { max-width: 460px; }
.filter-bar :deep(.van-tab) { flex: none; min-width: 130px; }
.filter-row { display: flex; align-items: center; gap: 8px; margin-top: 8px; }
.filter-select { flex: none; }
.filter-search { flex: 1; padding: 0; }
@media (min-width: 1280px) {
  .filter-bar { margin: 0 0 12px; }
  .filter-row { padding: 0 0 0 8px; }
}
</style>
