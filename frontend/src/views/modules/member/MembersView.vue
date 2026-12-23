<script setup lang="ts">
import { apiJson, isQueuedResult, submitJson } from '../../../utils/request'
import { focusFirstError, requiredRule, phoneRule, type FormFailedInfo, type FormRuleMap } from '../../../utils/formRules'
import { usePageState } from '../../../composables/usePageState'
import { confirmDanger } from '../../../composables/useDangerAction'
import { ref, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import { useLayout } from '../../../composables/useLayout'
import AppState from '../../../components/AppState.vue'

const router = useRouter()
const { state: pageState, error: pageError, run: runPage } = usePageState()
const API = '/api/v1/member'

interface Member {
  id: number; name: string; phone: string; gender: string; tags: string
  total_spent: number; points: number; created_at: string | null
}

interface RankingItem {
  rank: number; id: number; name: string; phone: string
  total_spent: number; points: number
}

const members = ref<Member[]>([])
const ranking = ref<RankingItem[]>([])
const total = ref(0)
const keyword = ref('')
const page = ref(1)
const loading = ref(false)
const refreshing = ref(false)
const showForm = ref(false)
const editingId = ref<number | null>(null)
const activeTab = ref(0)
const formRef = ref<{ scrollToField?: (name: string) => void; submit?: () => void } | null>(null)

const form = ref({
  name: '', phone: '', gender: '', birthday: '', tags: '', remark: '',
})

const rules: FormRuleMap = {
  name: [requiredRule('请填写会员姓名')],
  phone: [requiredRule('请填写手机号'), phoneRule],
}

function onFormFailed(info: FormFailedInfo) {
  focusFirstError(formRef, info)
}

async function fetchMembers(showRefresh = false) {
  if (showRefresh) refreshing.value = true
  await runPage(async () => {
    const params = new URLSearchParams({ page: String(page.value), page_size: '20' })
    if (keyword.value) params.set('keyword', keyword.value)
    const data = await apiJson<{ items: Member[]; total: number }>(`${API}/members?${params}`, { silent: true })
    members.value = data.items || []
    total.value = data.total || 0
    return data
  }, { isEmpty: data => !data?.items?.length })
  refreshing.value = false
}

async function fetchRanking() {
  const data = await apiJson<{ items: RankingItem[] }>(`${API}/members/ranking?limit=20`, { silent: true })
  ranking.value = data.items || []
}

async function onLoad() {
  if (loading.value || members.value.length >= total.value) return
  page.value++
  loading.value = true
  const params = new URLSearchParams({ page: String(page.value), page_size: '20' })
  if (keyword.value) params.set('keyword', keyword.value)
  const data = await apiJson<{ items: Member[]; total: number }>(`${API}/members?${params}`, { silent: true })
  members.value = [...members.value, ...(data.items || [])]
  total.value = data.total || 0
  loading.value = false
}

function onRefresh() { page.value = 1; fetchMembers(true) }
function onSearch() { page.value = 1; fetchMembers() }

function openCreate() {
  editingId.value = null
  form.value = { name: '', phone: '', gender: '', birthday: '', tags: '', remark: '' }
  showForm.value = true
}

function openEdit(m: Member) {
  editingId.value = m.id
  form.value = {
    name: m.name, phone: m.phone, gender: m.gender, birthday: '', tags: m.tags, remark: '',
  }
  showForm.value = true
}

async function saveMember() {
  const url = editingId.value ? `${API}/members/${editingId.value}` : `${API}/members`
  const method = editingId.value ? 'PUT' : 'POST'
  const body = editingId.value
    ? { ...form.value, phone: undefined }
    : form.value
  const data = await submitJson(url, {
    method, headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
    successMessage: editingId.value ? '更新成功' : '创建成功',
  })
  if (isQueuedResult(data) || !data) return
  showForm.value = false
  await fetchMembers()
}

async function deleteMember(id: number, name: string) {
  if (!await confirmDanger({ level: 'medium', title: '确认删除', message: `删除会员「${name}」？` })) return
  const data = await submitJson(`${API}/members/${id}`, { method: 'DELETE', successMessage: '删除成功' })
  if (isQueuedResult(data) || !data) return
  await fetchMembers()
}

function openDetail(id: number) {
  router.push(`/members/detail?id=${id}`)
}

const { isPC } = useLayout()

onMounted(() => {
  fetchMembers()
  fetchRanking()
})
</script>

<template>
  <div class="page">
    <van-nav-bar title="会员管理" fixed placeholder />

    <van-tabs v-model:active="activeTab">
      <van-tab title="会员列表">
        <AppState :state="pageState" :error="pageError" @retry="fetchMembers">
        <van-search v-model="keyword" placeholder="搜索姓名/手机号/标签" @search="onSearch" />
        <van-button type="primary" block @click="openCreate" style="margin:0 16px 8px">新增会员</van-button>

        <van-pull-refresh v-model="refreshing" @refresh="onRefresh" success-text="刷新成功">
          <van-list v-model:loading="loading" :finished="members.length >= total" finished-text="没有更多了" @load="onLoad">

            <!-- PC 表格 -->
            <div v-if="isPC" class="data-table-wrap">
              <table class="data-table">
                <thead>
                  <tr>
                    <th style="width:4%">#</th>
                    <th>姓名</th>
                    <th style="width:14%">手机号</th>
                    <th style="width:5%">性别</th>
                    <th style="width:10%">标签</th>
                    <th style="width:8%">累计消费</th>
                    <th style="width:6%">积分</th>
                    <th style="width:14%">操作</th>
                  </tr>
                </thead>
                <tbody>
                  <tr v-for="(m, idx) in members" :key="m.id">
                    <td>{{ idx + 1 }}</td>
                    <td><span class="cell-name">{{ m.name }}</span></td>
                    <td>{{ m.phone }}</td>
                    <td>{{ m.gender || '-' }}</td>
                    <td>{{ m.tags || '-' }}</td>
                    <td class="num-cell">{{ m.total_spent }}</td>
                    <td class="num-cell">{{ m.points }}</td>
                    <td>
                      <van-button size="mini" type="primary" @click="openDetail(m.id)">详情</van-button>
                      <van-button size="mini" @click="openEdit(m)">编辑</van-button>
                      <van-button size="mini" type="danger" @click="deleteMember(m.id, m.name)">删除</van-button>
                    </td>
                  </tr>
                </tbody>
              </table>
            </div>

            <!-- 移动端卡片 -->
            <template v-else>
              <van-card v-for="(m, idx) in members" :key="m.id" :title="`${idx + 1}. ${m.name}`">
                <template #desc>
                  <span style="color:#999;font-size:12px">{{ m.phone }}</span>
                </template>
                <template #tags>
                  <van-tag v-if="m.gender" color="#1989fa">{{ m.gender }}</van-tag>
                </template>
                <template #price>
                  <span style="font-weight:700;font-size:16px">{{ m.total_spent }}</span>
                  <span style="font-size:11px;color:#999;margin-left:4px">{{ m.points }}分</span>
                </template>
                <template #footer>
                  <van-button size="mini" type="primary" @click="openDetail(m.id)">详情</van-button>
                  <van-button size="mini" @click="openEdit(m)">编辑</van-button>
                  <van-button size="mini" type="danger" @click="deleteMember(m.id, m.name)">删除</van-button>
                </template>
              </van-card>
            </template>
          </van-list>
        </van-pull-refresh>
        </AppState>
      </van-tab>

      <van-tab title="消费排行">
        <div v-if="!ranking.length" class="empty-tip">暂无消费记录</div>
        <div v-else class="ranking-list">
          <div v-for="item in ranking" :key="item.id" class="ranking-item">
            <div :class="['rank-badge', { gold: item.rank === 1, silver: item.rank === 2, bronze: item.rank === 3 }]">
              {{ item.rank }}
            </div>
            <div class="rank-info">
              <div class="rank-name">{{ item.name }}</div>
              <div class="rank-phone">{{ item.phone }}</div>
            </div>
            <div class="rank-meta">
              <div class="rank-spent">{{ item.total_spent }}</div>
              <div class="rank-points">{{ item.points }}分</div>
            </div>
          </div>
        </div>
      </van-tab>
    </van-tabs>

    <!-- 新增/编辑弹窗 -->
    <van-popup v-model:show="showForm" position="bottom" round class="popup-form">
      <van-nav-bar :title="editingId ? '编辑会员' : '新增会员'" left-text="取消" @click-left="showForm = false" />
      <div class="popup-form-body">
        <van-form ref="formRef" @submit="saveMember" @failed="onFormFailed">
          <van-field v-model="form.name" label="姓名" placeholder="会员姓名" :rules="rules.name" />
          <van-field v-model="form.phone" label="手机号" :readonly="!!editingId" placeholder="手机号" :rules="rules.phone" />
          <van-field name="gender" label="性别">
            <template #input>
              <van-radio-group v-model="form.gender" direction="horizontal">
                <van-radio name="男">男</van-radio>
                <van-radio name="女">女</van-radio>
              </van-radio-group>
            </template>
          </van-field>
          <van-field v-model="form.birthday" label="生日" type="date" placeholder="选填" />
          <van-field v-model="form.tags" label="标签" placeholder="如 VIP/新客（逗号分隔）" />
          <van-field v-model="form.remark" label="备注" placeholder="选填" />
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
.data-table td {
  padding: 10px 8px;
  border: 1px solid #e9e9e9;
  vertical-align: middle;
}
.cell-name {
  display: block;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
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

.empty-tip {
  text-align: center;
  color: #999;
  padding: 32px 0;
}

.ranking-list {
  padding: 0 16px;
}
.ranking-item {
  display: flex;
  align-items: center;
  padding: 12px 0;
  border-bottom: 1px solid #f0f0f0;
}
.rank-badge {
  width: 28px;
  height: 28px;
  border-radius: 50%;
  background: #e8eaec;
  color: #666;
  font-size: 13px;
  font-weight: 600;
  display: flex;
  align-items: center;
  justify-content: center;
  margin-right: 12px;
  flex-shrink: 0;
}
.rank-badge.gold { background: #ffd700; color: #fff; }
.rank-badge.silver { background: #c0c0c0; color: #fff; }
.rank-badge.bronze { background: #cd7f32; color: #fff; }
.rank-info { flex: 1; }
.rank-name { font-size: 15px; font-weight: 500; }
.rank-phone { font-size: 12px; color: #999; }
.rank-meta { text-align: right; }
.rank-spent { font-size: 16px; font-weight: 700; color: #1989fa; }
.rank-points { font-size: 12px; color: #999; }
</style>