<script setup lang="ts">
import { apiJson, isQueuedResult, submitJson } from '../../../utils/request'
import { focusFirstError, requiredRule, numberRule, type FormFailedInfo, type FormRuleMap } from '../../../utils/formRules'
import { usePageState } from '../../../composables/usePageState'
import { useLayout } from '../../../composables/useLayout'
import { ref, onMounted } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import AppState from '../../../components/AppState.vue'

const route = useRoute()
const router = useRouter()
const { isPC } = useLayout()
const { state: pageState, error: pageError, run: runPage } = usePageState()
const API = '/api/v1/member'
const memberId = Number(route.query.id)

interface PointsLog {
  id: number; change_type: string; points: number; remark: string; created_at: string | null
}

interface MemberDetail {
  id: number; name: string; phone: string; gender: string; birthday: string
  tags: string; total_spent: number; points: number; remark: string
  created_at: string | null; updated_at: string | null; points_logs: PointsLog[]
}

const member = ref<MemberDetail | null>(null)
const showEdit = ref(false)
const showPoints = ref(false)
const editFormRef = ref<{ scrollToField?: (name: string) => void; submit?: () => void } | null>(null)
const pointsFormRef = ref<{ scrollToField?: (name: string) => void; submit?: () => void } | null>(null)

const editForm = ref({
  name: '', phone: '', gender: '', birthday: '', tags: '', remark: '',
})

const pointsForm = ref({ change_type: '调整', points: 0, remark: '' })

const editRules: FormRuleMap = {
  name: [requiredRule('请填写姓名')],
}
const pointsRules: FormRuleMap = {
  points: [
    requiredRule('请填写积分变动'),
    numberRule('积分变动不能为 0', { integer: true }),
    { validator: value => Number(value) !== 0, message: '积分变动不能为 0', trigger: 'onChange' },
  ],
}

function onEditFailed(info: FormFailedInfo) { focusFirstError(editFormRef, info) }
function onPointsFailed(info: FormFailedInfo) { focusFirstError(pointsFormRef, info) }

async function fetchMember() {
  await runPage(async () => {
    const data = await apiJson<MemberDetail>(`${API}/members/${memberId}`, { silent: true })
    member.value = data as MemberDetail
    return data
  })
}

function openEdit() {
  if (!member.value) return
  editForm.value = {
    name: member.value.name, phone: member.value.phone,
    gender: member.value.gender, birthday: member.value.birthday,
    tags: member.value.tags, remark: member.value.remark,
  }
  showEdit.value = true
}

async function saveEdit() {
  const body = { ...editForm.value, phone: undefined }
  const data = await submitJson(`${API}/members/${memberId}`, {
    method: 'PUT', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body),
    successMessage: '更新成功',
  })
  if (isQueuedResult(data) || !data) return
  showEdit.value = false
  await fetchMember()
}

async function adjustPoints() {
  const data = await submitJson(`${API}/members/${memberId}/points`, {
    method: 'POST', headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ ...pointsForm.value, points: Number(pointsForm.value.points) }),
    successMessage: '积分调整成功',
  })
  if (isQueuedResult(data) || !data) return
  showPoints.value = false
  pointsForm.value = { change_type: '调整', points: 0, remark: '' }
  await fetchMember()
}

function changeTypeColor(type: string): string {
  if (type === '消费') return '#059348'
  if (type === '兑换') return '#d96b28'
  return '#0766cc'
}

onMounted(fetchMember)
</script>

<template>
  <div class="page">
    <van-nav-bar title="会员详情" left-arrow @click-left="router.back()" fixed placeholder />

    <AppState :state="pageState" :error="pageError" @retry="fetchMember">
      <div v-if="member" class="member-content">
        <!-- 会员信息卡片 -->
        <div class="info-card">
          <div class="info-header">
            <span class="info-name">{{ member.name }}</span>
            <van-tag v-if="member.gender" color="#1989fa">{{ member.gender }}</van-tag>
          </div>
          <div class="info-row"><span>手机：</span>{{ member.phone }}</div>
          <div class="info-row"><span>生日：</span>{{ member.birthday || '-' }}</div>
          <div class="info-row"><span>标签：</span>{{ member.tags || '-' }}</div>
          <div class="info-row"><span>备注：</span>{{ member.remark || '-' }}</div>
          <div class="info-stats">
            <div class="stat-item">
              <span class="stat-value">{{ member.total_spent }}</span>
              <span class="stat-label">累计消费</span>
            </div>
            <div class="stat-item">
              <span class="stat-value">{{ member.points }}</span>
              <span class="stat-label">当前积分</span>
            </div>
            <div class="stat-item">
              <span class="stat-value">{{ member.created_at?.substring(0, 10) || '-' }}</span>
              <span class="stat-label">注册日期</span>
            </div>
          </div>
          <div class="info-actions">
            <van-button size="small" type="primary" @click="openEdit">编辑</van-button>
            <van-button size="small" type="warning" @click="showPoints = true">积分调整</van-button>
          </div>
        </div>

        <!-- 积分日志：PC 表格 / 移动端卡片 -->
        <div class="points-panel">
          <div class="section-title">积分明细</div>
          <div v-if="isPC" class="pc-table-wrap">
            <table class="pc-table">
              <thead>
                <tr>
                  <th style="width:18%">类型</th>
                  <th style="width:44%">备注</th>
                  <th style="width:18%" class="pc-num">变动</th>
                  <th style="width:20%">时间</th>
                </tr>
              </thead>
              <tbody>
                <tr v-for="log in member.points_logs" :key="log.id">
                  <td><span :style="{ color: changeTypeColor(log.change_type) }">{{ log.change_type }}</span></td>
                  <td class="ellipsis">{{ log.remark || '-' }}</td>
                  <td class="pc-num" :class="log.points > 0 ? 'points-positive' : 'points-negative'">
                    {{ log.points > 0 ? '+' : '' }}{{ log.points }}
                  </td>
                  <td>{{ log.created_at?.substring(0, 16) || '-' }}</td>
                </tr>
                <tr v-if="!member.points_logs?.length"><td colspan="4" class="pc-empty">暂无积分记录</td></tr>
              </tbody>
            </table>
          </div>

          <div v-else>
            <div v-for="log in member.points_logs" :key="log.id" class="log-item">
              <div class="log-left">
                <span class="log-type" :style="{ color: changeTypeColor(log.change_type) }">{{ log.change_type }}</span>
                <span v-if="log.remark" class="log-remark">{{ log.remark }}</span>
              </div>
              <div class="log-right">
                <span :class="['log-points', log.points > 0 ? 'points-positive' : 'points-negative']">
                  {{ log.points > 0 ? '+' : '' }}{{ log.points }}
                </span>
                <span class="log-time">{{ log.created_at?.substring(0, 16) || '-' }}</span>
              </div>
            </div>
            <div v-if="!member.points_logs?.length" class="empty-tip">暂无积分记录</div>
          </div>
        </div>
      </div>
    </AppState>

    <!-- 编辑弹窗 -->
    <van-popup v-model:show="showEdit" position="bottom" round class="popup-form">
      <van-nav-bar title="编辑会员" left-text="取消" @click-left="showEdit = false" />
      <div class="popup-form-body">
        <van-form ref="editFormRef" @submit="saveEdit" @failed="onEditFailed">
          <van-field v-model="editForm.name" label="姓名" :rules="editRules.name" />
          <van-field v-model="editForm.phone" label="手机号" readonly />
          <van-field name="gender" label="性别">
            <template #input>
              <van-radio-group v-model="editForm.gender" direction="horizontal">
                <van-radio name="男">男</van-radio>
                <van-radio name="女">女</van-radio>
              </van-radio-group>
            </template>
          </van-field>
          <van-field v-model="editForm.birthday" label="生日" type="date" />
          <van-field v-model="editForm.tags" label="标签" placeholder="逗号分隔" />
          <van-field v-model="editForm.remark" label="备注" placeholder="选填" />
        </van-form>
      </div>
      <div class="popup-form-footer">
        <van-button plain @click="showEdit = false">取消</van-button>
        <van-button type="primary" @click="editFormRef?.submit?.()">保存</van-button>
      </div>
    </van-popup>

    <!-- 积分调整弹窗 -->
    <van-popup v-model:show="showPoints" position="bottom" round class="popup-form">
      <van-nav-bar title="积分调整" left-text="取消" @click-left="showPoints = false" />
      <div class="popup-form-body">
        <van-form ref="pointsFormRef" @submit="adjustPoints" @failed="onPointsFailed">
          <van-field name="change_type" label="变更类型">
            <template #input>
              <van-radio-group v-model="pointsForm.change_type" direction="horizontal">
                <van-radio name="消费">消费</van-radio>
                <van-radio name="兑换">兑换</van-radio>
                <van-radio name="调整">调整</van-radio>
              </van-radio-group>
            </template>
          </van-field>
          <van-field v-model="pointsForm.points" label="积分变动" type="number" placeholder="正数增加，负数减少" :rules="pointsRules.points" />
          <van-field v-model="pointsForm.remark" label="备注" placeholder="如 购买材料 / 积分兑换礼品" />
        </van-form>
      </div>
      <div class="popup-form-footer">
        <van-button plain @click="showPoints = false">取消</van-button>
        <van-button type="primary" @click="pointsFormRef?.submit?.()">确认调整</van-button>
      </div>
    </van-popup>
  </div>
</template>

<style scoped>
.info-card { background: #fff; border-radius: 8px; padding: 16px; margin-bottom: 16px; }
.info-header { display: flex; align-items: center; gap: 8px; margin-bottom: 8px; }
.info-name { font-size: 20px; font-weight: 700; }
.info-row { font-size: 13px; color: var(--color-text-2); padding: 3px 0; }
.info-row span { color: var(--color-text-3); }
.info-stats { display: flex; justify-content: space-around; margin: 14px 0; padding: 12px 0; border-top: 1px solid var(--color-border); border-bottom: 1px solid var(--color-border); }
.stat-item { text-align: center; }
.stat-value { display: block; font-size: 18px; font-weight: 700; color: var(--color-primary); }
.stat-label { font-size: 12px; color: var(--color-text-3); }
.info-actions { margin-top: 12px; display: flex; gap: 8px; }
.section-title { font-weight: 600; font-size: 15px; margin: 16px 0 8px; }
.log-item { display: flex; justify-content: space-between; align-items: center; background: #fff; border-radius: 6px; padding: 12px; margin-bottom: 6px; }
.log-left { display: flex; flex-direction: column; gap: 2px; }
.log-type { font-size: 14px; font-weight: 500; }
.log-remark { font-size: 12px; color: var(--color-text-3); }
.log-right { text-align: right; }
.log-points { font-size: 16px; font-weight: 600; display: block; }
.points-positive { color: #059348; }
.points-negative { color: var(--color-danger); }
.log-time { font-size: 11px; color: var(--color-text-3); }
.empty-tip { text-align: center; color: var(--color-text-3); padding: 16px 0; }

.pc-layout .member-content { display: grid; grid-template-columns: 380px minmax(0, 1fr); gap: 16px; align-items: start; }
.pc-layout .info-card { margin-bottom: 0; }
.pc-layout .info-stats { flex-direction: column; gap: 10px; }
.pc-layout .points-panel .section-title { margin-top: 0; }
</style>
