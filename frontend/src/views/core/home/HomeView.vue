<script setup lang="ts">
import { apiJson } from '../../../utils/request'
import { computed, nextTick, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useLayout } from '../../../composables/useLayout'
import { usePageState } from '../../../composables/usePageState'
import { canActOn, currentApproverId, docTypeName, useApprovalFilter } from '../../../composables/useApprovalFilter'
import AppState from '../../../components/AppState.vue'
import ApprovalDetailPopup from '../approval/ApprovalDetailPopup.vue'

interface ApprovalStep {
  id: number; step_no: number; approver_id: number | null; approver_source: string
  status: string; comment: string; acted_at: string | null
}
interface Instance {
  id: number; doc_type: string; doc_id: number; status: string; current_step: number
  applicant_id: number; org_id: number | null; amount: number
  created_at: string | null; finished_at: string | null; steps: ApprovalStep[]
}
interface User { id: number; username: string; display_name: string; role: string }
interface BoardCard {
  id: number; code: string; title: string; customer: string
  quote: number; status: string; deadline: string | null
  steps_count: number; current_step: string | null; current_step_status: string | null
  total_labor_minutes: number
}

const router = useRouter()
const route = useRoute()
const { isPC } = useLayout()

const currentUser = ref<{ username: string; display_name: string; role: string; user_id?: number } | null>(null)
function loadUser() {
  try {
    const raw = localStorage.getItem('auth_user')
    currentUser.value = raw ? JSON.parse(raw) : null
  } catch {
    currentUser.value = null
  }
}
loadUser()
watch(() => route.fullPath, loadUser)

const { state: pageState, error: pageError, run: runPage } = usePageState()
const instances = ref<Instance[]>([])
const users = ref<User[]>([])
const inProgressOrders = ref<BoardCard[]>([])
const stats = ref({ total: 0, completed: 0, in_progress: 0, delivered: 0, total_labor_hours: 0 })

const detailShow = ref(false)
const detailInstance = ref<Instance | null>(null)

const { scope, counts, filtered, userName } = useApprovalFilter(
  instances,
  users,
  computed(() => currentUser.value?.user_id ?? null),
  { defaultScope: 'mine' },
)
const myPendingCount = computed(() => counts.value.mine)

async function fetchData() {
  await runPage(async () => {
    const [instData, userData, board, statsData] = await Promise.all([
      apiJson<{ items: Instance[] }>('/api/v1/approval/instances?status=审批中&page_size=100', { silent: true }),
      apiJson<{ items: User[] }>('/api/v1/auth/users', { silent: true }),
      apiJson<Record<string, BoardCard[]>>('/api/v1/kanban/board', { silent: true }),
      apiJson<typeof stats.value>('/api/v1/kanban/stats', { silent: true }),
    ])
    instances.value = instData.items || []
    users.value = userData.items || []
    inProgressOrders.value = board['进行中'] || []
    stats.value = statsData
    return statsData
  })
}

function openDetail(inst: Instance) {
  detailInstance.value = inst
  detailShow.value = true
}

async function onApprovalActed() {
  const handledId = detailInstance.value?.id
  await fetchData()
  await nextTick()
  const next = filtered.value.find(i => i.id !== handledId && canActOn(i, currentUser.value?.user_id ?? null))
  if (next) {
    detailInstance.value = next
    detailShow.value = true
  }
}

function go(path: string) {
  router.push(path)
}

onMounted(fetchData)
</script>

<template>
  <div class="page home-page" :class="{ pc: isPC }">
    <van-nav-bar title="首页" fixed placeholder />

    <!-- 欢迎区 -->
    <div class="welcome">
      <div>
        <div class="welcome-title">Qinlo-s</div>
        <div class="welcome-sub">
          {{ currentUser ? `${currentUser.display_name || currentUser.username} · ${currentUser.role}` : '未登录' }}
          <span v-if="myPendingCount > 0" class="pending-badge">{{ myPendingCount }} 项待我审批</span>
        </div>
      </div>
      <van-button size="small" plain type="primary" @click="fetchData">刷新</van-button>
    </div>

    <!-- 统计卡片 -->
    <div class="stat-grid">
      <div class="stat-card" @click="go('/approval/instances')">
        <div class="stat-num primary">{{ myPendingCount }}</div>
        <div class="stat-label">待我审批</div>
      </div>
      <div class="stat-card" @click="go('/approval/instances')">
        <div class="stat-num warning">{{ instances.length }}</div>
        <div class="stat-label">待审批总数</div>
      </div>
      <div class="stat-card" @click="go('/kanban')">
        <div class="stat-num orange">{{ stats.in_progress }}</div>
        <div class="stat-label">进行中工单</div>
      </div>
      <div class="stat-card" @click="go('/kanban')">
        <div class="stat-num green">{{ stats.total_labor_hours }}h</div>
        <div class="stat-label">累计工时</div>
      </div>
    </div>

    <AppState :state="pageState" :error="pageError" @retry="fetchData">
      <!-- 当前待审批项 -->
      <div class="panel">
        <div class="panel-head">
          <span class="panel-title">当前待审批项</span>
          <van-button size="mini" plain type="primary" @click="go('/approval/instances')">进入审批工作台</van-button>
        </div>
        <van-tabs v-model:active="scope" type="card" class="scope-tabs">
          <van-tab name="mine" :title="`待我审批 ${counts.mine}`" />
          <van-tab name="all" :title="`全部待审 ${counts.all}`" />
        </van-tabs>
        <div v-if="isPC" class="pc-table-wrap">
          <table class="pc-table">
            <thead>
              <tr>
                <th style="width:16%">单据</th>
                <th style="width:12%">申请人</th>
                <th style="width:11%" class="pc-num">金额</th>
                <th style="width:10%">当前层级</th>
                <th style="width:16%">当前审批人</th>
                <th style="width:12%">标识</th>
                <th style="width:23%">操作</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="inst in filtered" :key="inst.id">
                <td class="ellipsis">{{ docTypeName(inst.doc_type) }} #{{ inst.doc_id }}</td>
                <td class="ellipsis">{{ userName(inst.applicant_id) }}</td>
                <td class="pc-num">¥{{ inst.amount }}</td>
                <td>第 {{ inst.current_step }} 级</td>
                <td class="ellipsis">{{ userName(currentApproverId(inst)) }}</td>
                <td>
                  <van-tag v-if="canActOn(inst, currentUser?.user_id ?? null)" type="warning">待我审批</van-tag>
                  <span v-else class="muted">—</span>
                </td>
                <td>
                  <van-button size="mini" type="primary" plain @click="openDetail(inst)">查看详情并审批</van-button>
                </td>
              </tr>
              <tr v-if="filtered.length === 0"><td colspan="7" class="empty">暂无待审批项</td></tr>
            </tbody>
          </table>
        </div>
        <div v-else>
          <van-cell
            v-for="inst in filtered"
            :key="inst.id"
            :title="`${docTypeName(inst.doc_type)} #${inst.doc_id} · ¥${inst.amount}`"
            :label="`申请人 ${userName(inst.applicant_id)} · 第 ${inst.current_step} 级：${userName(currentApproverId(inst))}`"
            is-link
            @click="openDetail(inst)"
          >
            <template #value>
              <van-tag v-if="canActOn(inst, currentUser?.user_id ?? null)" type="warning">待我审批</van-tag>
            </template>
          </van-cell>
          <van-empty v-if="filtered.length === 0" description="暂无待审批项" />
        </div>
      </div>

      <!-- 进行中工单摘要 -->
      <div class="panel">
        <div class="panel-head">
          <span class="panel-title">进行中工单摘要</span>
          <van-button size="mini" plain type="primary" @click="go('/kanban')">查看完整看板</van-button>
        </div>
        <div v-if="isPC" class="pc-table-wrap">
          <table class="pc-table">
            <thead>
              <tr>
                <th style="width:15%">工单编号</th>
                <th>工单标题</th>
                <th style="width:15%">客户</th>
                <th style="width:18%">当前工序</th>
                <th style="width:13%">交期</th>
                <th style="width:10%">操作</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="card in inProgressOrders" :key="card.id">
                <td class="ellipsis">{{ card.code }}</td>
                <td class="ellipsis" :title="card.title">{{ card.title }}</td>
                <td class="ellipsis">{{ card.customer || '—' }}</td>
                <td class="ellipsis">{{ card.current_step || '—' }}</td>
                <td class="ellipsis">{{ card.deadline || '—' }}</td>
                <td><van-button size="mini" plain type="primary" @click="go(`/kanban/work-order/${card.id}`)">查看</van-button></td>
              </tr>
              <tr v-if="inProgressOrders.length === 0"><td colspan="6" class="empty">暂无进行中工单</td></tr>
            </tbody>
          </table>
        </div>
        <div v-else>
          <van-cell
            v-for="card in inProgressOrders"
            :key="card.id"
            :title="`${card.code} · ${card.title}`"
            :label="`${card.customer || '无客户'} · ${card.current_step || '未设置工序'} · 交期 ${card.deadline || '未设置'}`"
            is-link
            @click="go(`/kanban/work-order/${card.id}`)"
          />
          <van-empty v-if="inProgressOrders.length === 0" description="暂无进行中工单" />
        </div>
      </div>
    </AppState>

    <!-- 常用入口 -->
    <div class="panel">
      <div class="panel-head"><span class="panel-title">常用入口</span></div>
      <div class="quick-grid">
        <van-button size="small" plain icon="cart-o" @click="go('/procurement/requests')">采购请购</van-button>
        <van-button size="small" plain icon="scan" @click="go('/warehouse/scan-inbound')">扫码入库</van-button>
        <van-button size="small" plain icon="balance-o" @click="go('/settlement/statements')">供应商对账</van-button>
        <van-button size="small" plain icon="warning-o" @click="go('/warehouse/alerts')">库存预警</van-button>
      </div>
    </div>

    <ApprovalDetailPopup
      v-model:show="detailShow"
      :instance="detailInstance"
      :users="users"
      :current-user-id="currentUser?.user_id ?? null"
      @acted="onApprovalActed"
    />
  </div>
</template>

<style scoped>
.home-page { padding-bottom: 24px; }
.welcome {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 16px;
  background: #fff;
  margin: 8px 0;
}
.welcome-title { font-size: 20px; font-weight: 700; color: #1989fa; }
.welcome-sub { font-size: 13px; color: #646566; margin-top: 4px; }
.pending-badge {
  margin-left: 8px;
  padding: 2px 8px;
  border-radius: 10px;
  background: #fff3eb;
  color: #ff976a;
  font-size: 11px;
}
.stat-grid {
  display: grid;
  grid-template-columns: repeat(4, 1fr);
  gap: 10px;
  padding: 0 16px;
  margin-bottom: 12px;
}
.stat-card {
  background: #fff;
  border-radius: 8px;
  padding: 14px 10px;
  text-align: center;
  cursor: pointer;
  box-shadow: 0 1px 3px rgba(0, 0, 0, 0.04);
}
.stat-num { font-size: 24px; font-weight: 700; }
.stat-num.primary { color: #1989fa; }
.stat-num.warning { color: #ff976a; }
.stat-num.orange { color: #ff976a; }
.stat-num.green { color: #07c160; }
.stat-label { font-size: 12px; color: #969799; margin-top: 4px; }
.panel {
  background: #fff;
  border-radius: 8px;
  margin: 0 16px 12px;
  overflow: hidden;
}
.panel-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 10px 12px;
  border-bottom: 1px solid #ebedf0;
}
.panel-title { font-size: 14px; font-weight: 600; }
.scope-tabs { padding: 0 8px; max-width: 460px; }
.scope-tabs :deep(.van-tab) { flex: none; min-width: 130px; }
.quick-grid {
  display: flex;
  flex-wrap: wrap;
  gap: 10px;
  padding: 14px 12px;
}
.empty { text-align: center; color: #969799; padding: 20px 0; }
.muted { color: #c8c9cc; }
@media (max-width: 600px) {
  .stat-grid { grid-template-columns: repeat(2, 1fr); }
}
</style>
