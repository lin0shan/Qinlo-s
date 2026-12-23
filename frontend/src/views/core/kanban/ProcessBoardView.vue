<script setup lang="ts">
import { apiJson, isQueuedResult, submitJson } from '../../../utils/request'
import { focusFirstError, requiredRule, numberRule, type FormFailedInfo, type FormRuleMap } from '../../../utils/formRules'
import { usePageState } from '../../../composables/usePageState'
import { ref, onMounted, nextTick } from 'vue'
import { useRouter } from 'vue-router'
import Sortable from 'sortablejs'
import AppState from '../../../components/AppState.vue'

const router = useRouter()
const API = '/api/v1/kanban'
const { state: pageState, error: pageError, run: runPage } = usePageState()

interface BoardCard {
  id: number; code: string; title: string; customer: string
  quote: number; status: string; deadline: string | null
  steps_count: number; current_step: string | null; current_step_status: string | null
  total_labor_minutes: number
}

interface BoardData {
  待开工: BoardCard[]
  进行中: BoardCard[]
  已完工: BoardCard[]
  已交付: BoardCard[]
}

const board = ref<BoardData>({ 待开工: [], 进行中: [], 已完工: [], 已交付: [] })
const stats = ref({ total: 0, completed: 0, in_progress: 0, delivered: 0, total_labor_hours: 0 })
const showForm = ref(false)
const formRef = ref<{ scrollToField?: (name: string) => void; submit?: () => void } | null>(null)

const form = ref({
  title: '', customer: '', customer_phone: '', requirement: '',
  quote: 0, deadline: '',
})

const rules: FormRuleMap = {
  title: [requiredRule('请填写工单标题')],
  customer_phone: [{ pattern: /^1[3-9]\d{9}$/, message: '请输入正确的 11 位手机号', trigger: 'onBlur' }],
  quote: [numberRule('报价必须为非负数字', { min: 0 })],
}

function onFormFailed(info: FormFailedInfo) {
  focusFirstError(formRef, info)
}

async function fetchBoard() {
  await runPage(async () => {
    const [boardData, statsData] = await Promise.all([
      apiJson<BoardData>(`${API}/board`, { silent: true }),
      apiJson<typeof stats.value>(`${API}/stats`, { silent: true }),
    ])
    board.value = boardData as BoardData
    stats.value = statsData as typeof stats.value
    await nextTick()
    initSortable()
    return boardData
  }, {
    isEmpty: (data) => !data || Object.values(data).every(list => list.length === 0),
  })
}

async function saveOrder() {
  const body = { ...form.value }
  if (!body.deadline) delete (body as Record<string, unknown>).deadline
  const data = await submitJson(`${API}/work-orders`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
    successMessage: '工单创建成功',
  })
  if (isQueuedResult(data) || !data) return
  showForm.value = false
  form.value = { title: '', customer: '', customer_phone: '', requirement: '', quote: 0, deadline: '' }
  await fetchBoard()
}

function openDetail(card: BoardCard) {
  router.push(`/kanban/work-order/${card.id}`)
}

/* 拖拽流转：通过更新工单 status 实现列间移动 */
async function onDrop(evt: any, targetStatus: string) {
  const itemId = evt.item.dataset.id
  if (!itemId) return
  const data = await submitJson(`${API}/work-orders/${itemId}`, {
    method: 'PUT',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ status: targetStatus }),
    successMessage: `已移至${targetStatus}`,
  })
  if (isQueuedResult(data)) return
  await fetchBoard()
}

function initSortable() {
  const columns = [
    { id: 'col-todo', status: '待开工' },
    { id: 'col-progress', status: '进行中' },
    { id: 'col-done', status: '已完工' },
    { id: 'col-delivered', status: '已交付' },
  ]
  columns.forEach(col => {
    const el = document.getElementById(col.id)
    if (el && !Sortable.get(el)) {
      Sortable.create(el, {
        group: 'kanban',
        animation: 150,
        onEnd: (evt) => onDrop(evt, col.status),
      })
    }
  })
}

onMounted(fetchBoard)
</script>

<template>
  <div class="page">
    <van-nav-bar title="任务看板" fixed placeholder />
    <van-button type="primary" block @click="showForm = true" style="margin:8px 16px">新建工单</van-button>

    <AppState :state="pageState" :error="pageError" @retry="fetchBoard">
      <!-- 统计栏 -->
      <div class="stats-bar">
        <div class="stat-item"><span class="stat-num">{{ stats.total }}</span><span class="stat-label">总任务</span></div>
        <div class="stat-item"><span class="stat-num in-progress">{{ stats.in_progress }}</span><span class="stat-label">进行中</span></div>
        <div class="stat-item"><span class="stat-num completed">{{ stats.completed }}</span><span class="stat-label">已完工</span></div>
        <div class="stat-item"><span class="stat-num">{{ stats.total_labor_hours }}h</span><span class="stat-label">总工时</span></div>
      </div>

      <!-- 看板列 -->
      <div class="board-container">
        <div class="board-column">
          <div class="column-header todo">待开工 ({{ board.待开工.length }})</div>
          <div class="column-body" id="col-todo">
            <div v-for="card in board.待开工" :key="card.id" class="kanban-card" :data-id="card.id"
              role="button" tabindex="0" :aria-label="`${card.code} ${card.title}`"
              @click="openDetail(card)" @keydown.enter.prevent="openDetail(card)">
              <div class="card-code">{{ card.code }}</div>
              <div class="card-title">{{ card.title }}</div>
              <div class="card-customer">{{ card.customer || '-' }}</div>
              <div class="card-step">{{ card.current_step || '未开工' }}</div>
            </div>
          </div>
        </div>

        <div class="board-column">
          <div class="column-header progress">进行中 ({{ board.进行中.length }})</div>
          <div class="column-body" id="col-progress">
            <div v-for="card in board.进行中" :key="card.id" class="kanban-card" :data-id="card.id"
              role="button" tabindex="0" :aria-label="`${card.code} ${card.title}`"
              @click="openDetail(card)" @keydown.enter.prevent="openDetail(card)">
              <div class="card-code">{{ card.code }}</div>
              <div class="card-title">{{ card.title }}</div>
              <div class="card-customer">{{ card.customer || '-' }}</div>
              <div class="card-step">{{ card.current_step || '-' }}</div>
            </div>
          </div>
        </div>

        <div class="board-column">
          <div class="column-header done">已完工 ({{ board.已完工.length }})</div>
          <div class="column-body" id="col-done">
            <div v-for="card in board.已完工" :key="card.id" class="kanban-card" :data-id="card.id"
              role="button" tabindex="0" :aria-label="`${card.code} ${card.title}`"
              @click="openDetail(card)" @keydown.enter.prevent="openDetail(card)">
              <div class="card-code">{{ card.code }}</div>
              <div class="card-title">{{ card.title }}</div>
              <div class="card-customer">{{ card.customer || '-' }}</div>
              <div class="card-step">工时 {{ card.total_labor_minutes }}min</div>
            </div>
          </div>
        </div>

        <div class="board-column">
          <div class="column-header delivered">已交付 ({{ board.已交付.length }})</div>
          <div class="column-body" id="col-delivered">
            <div v-for="card in board.已交付" :key="card.id" class="kanban-card" :data-id="card.id"
              role="button" tabindex="0" :aria-label="`${card.code} ${card.title}`"
              @click="openDetail(card)" @keydown.enter.prevent="openDetail(card)">
              <div class="card-code">{{ card.code }}</div>
              <div class="card-title">{{ card.title }}</div>
              <div class="card-customer">{{ card.customer || '-' }}</div>
            </div>
          </div>
        </div>
      </div>
    </AppState>

    <!-- 新建工单弹窗 -->
    <van-popup v-model:show="showForm" position="bottom" round class="popup-form">
      <van-nav-bar title="新建工单" left-text="取消" @click-left="showForm = false" />
      <div class="popup-form-body">
        <van-form ref="formRef" @submit="saveOrder" @failed="onFormFailed" :validate-trigger="'onChange'">
          <van-field v-model="form.title" label="标题" placeholder="工单标题" :rules="rules.title" />
          <van-field v-model="form.customer" label="客户" placeholder="客户名称" />
          <van-field v-model="form.customer_phone" label="客户电话" placeholder="选填" :rules="rules.customer_phone" />
          <van-field v-model="form.quote" label="报价" type="number" :rules="rules.quote" />
          <van-field v-model="form.deadline" label="交付日期" type="date" />
          <van-field v-model="form.requirement" label="要求" type="textarea" rows="2" />
        </van-form>
      </div>
      <div class="popup-form-footer">
        <van-button plain @click="showForm = false">取消</van-button>
        <van-button type="primary" @click="formRef?.submit?.()">创建</van-button>
      </div>
    </van-popup>
  </div>
</template>

<style scoped>
.stats-bar {
  display: flex; justify-content: space-around; padding: 12px 16px; background: #fff; margin-bottom: 8px;
}
.stat-item { text-align: center; }
.stat-num { display: block; font-size: 20px; font-weight: 700; color: var(--color-text-1); }
.stat-num.in-progress { color: var(--color-warning); }
.stat-num.completed { color: var(--color-success); }
.stat-label { font-size: 12px; color: var(--color-text-3); }

.board-container {
  display: flex; gap: 12px; padding: 0 16px 16px; overflow-x: auto; min-height: 400px;
}
.board-column {
  flex: 1; min-width: 240px; background: var(--color-bg-subtle); border-radius: 8px; display: flex; flex-direction: column;
}
.column-header {
  padding: 10px 12px; font-weight: 600; font-size: 14px; border-radius: 8px 8px 0 0;
}
.column-header.todo { background: #e8eaec; color: var(--color-text-2); }
.column-header.progress { background: var(--color-warning-light); color: #d96b28; }
.column-header.done { background: var(--color-success-light); color: #059348; }
.column-header.delivered { background: var(--color-primary-light); color: var(--color-primary-dark); }
.column-body { flex: 1; padding: 8px; min-height: 100px; }
.kanban-card {
  background: #fff; border-radius: 6px; padding: 10px; margin-bottom: 8px; cursor: pointer;
  box-shadow: var(--shadow-card); transition: box-shadow 0.2s;
}
.kanban-card:hover { box-shadow: 0 2px 8px rgba(0,0,0,0.12); }
.card-code { font-size: 12px; color: var(--color-primary); font-weight: 600; margin-bottom: 4px; }
.card-title { font-size: 14px; font-weight: 500; margin-bottom: 4px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.card-customer { font-size: 12px; color: var(--color-text-3); margin-bottom: 2px; }
.card-step { font-size: 12px; color: #d96b28; }

/* PC 端：看板铺满内容区，四列等高并排；统计栏加大卡片感 */
.pc-layout .stats-bar {
  margin: 0 0 12px;
  border-radius: var(--radius-md);
  padding: 16px;
  gap: 24px;
  justify-content: space-between;
}
.pc-layout .stat-num { font-size: 24px; }
.pc-layout .board-container { padding: 0 0 16px; min-height: 520px; }
.pc-layout .board-column { min-width: 0; }
</style>
