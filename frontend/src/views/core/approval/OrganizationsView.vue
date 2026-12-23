<script setup lang="ts">
import { apiJson, isQueuedResult, submitJson } from '../../../utils/request'
import { focusFirstError, requiredRule, type FormFailedInfo, type FormRuleMap } from '../../../utils/formRules'
import { usePageState } from '../../../composables/usePageState'
import { useLayout } from '../../../composables/useLayout'

import { ref, onMounted, computed } from 'vue'
import AppState from '../../../components/AppState.vue'

const { isPC } = useLayout()
const { state: pageState, error: pageError, run: runPage } = usePageState()

interface Organization {
  id: number; code: string; name: string; parent_id: number | null
  level: number; manager_user_id: number | null; sort_order: number; status: string
}
interface User { id: number; username: string; display_name: string; role: string; org_id: number | null }

const API = '/api/v1/approval'
const orgs = ref<Organization[]>([])
const users = ref<User[]>([])
const showForm = ref(false)
const formRef = ref<{ scrollToField?: (name: string) => void; submit?: () => void } | null>(null)
const form = ref({ code: '', name: '', parent_id: null as number | null, manager_user_id: null as number | null, level: 1 })
const rules: FormRuleMap = {
  code: [requiredRule('请填写组织编码')],
  name: [requiredRule('请填写组织名称')],
}

function onFormFailed(info: FormFailedInfo) {
  focusFirstError(formRef, info)
}

const userName = (id: number | null) => users.value.find(u => u.id === id)?.display_name || '—'
const roots = computed(() => orgs.value.filter(o => o.parent_id === null))

async function fetchData() {
  await runPage(async () => {
    const [o, u] = await Promise.all([
      apiJson<{ items: Organization[] }>(`${API}/organizations`, { silent: true }),
      apiJson<{ items: User[] }>('/api/v1/auth/users', { silent: true }),
    ])
    orgs.value = o.items || []
    users.value = u.items || []
    return o
  }, { isEmpty: data => !data?.items?.length })
}

async function createOrg() {
  const data = await submitJson(`${API}/organizations`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(form.value),
    successMessage: '组织已创建',
  })
  if (isQueuedResult(data) || !data) return
  showForm.value = false
  await fetchData()
}

async function setManager(org: Organization, manager: string) {
  const uid = manager ? Number(manager) : null
  const data = await submitJson(`${API}/organizations/${org.id}`, {
    method: 'PUT',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ manager_user_id: uid }),
    successMessage: '负责人已更新',
  })
  if (isQueuedResult(data) || !data) return
  await fetchData()
}

onMounted(fetchData)
</script>

<template>
  <div class="page">
    <van-nav-bar title="组织架构" fixed placeholder>
      <template #right>
        <van-button size="mini" type="primary" @click="showForm = true">新建</van-button>
      </template>
    </van-nav-bar>

    <AppState :state="pageState" :error="pageError" empty-text="暂无组织" @retry="fetchData">
    <!-- PC 端组织架构列表 -->
    <div v-if="isPC">
      <div class="org-root-title">总经理（根组织）{{ roots.length ? ' · ' + roots[0].name : '' }}</div>
      <div class="pc-table-wrap">
        <table class="pc-table">
          <thead>
            <tr>
              <th style="width:16%">组织编码</th>
              <th>组织名称</th>
              <th style="width:8%" class="pc-num">层级</th>
              <th style="width:14%">负责人</th>
              <th style="width:9%">状态</th>
              <th style="width:22%">设置负责人</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="o in orgs.filter(x => x.parent_id !== null)" :key="o.id">
              <td class="ellipsis">{{ o.code }}</td>
              <td class="ellipsis">{{ o.name }}</td>
              <td class="pc-num">{{ o.level }}</td>
              <td class="ellipsis">{{ userName(o.manager_user_id) }}</td>
              <td>{{ o.status }}</td>
              <td>
                <select :value="o.manager_user_id ?? ''" class="pc-input" @change="setManager(o, ($event.target as HTMLSelectElement).value)">
                  <option value="">未设置</option>
                  <option v-for="u in users" :key="u.id" :value="u.id">{{ u.display_name }}</option>
                </select>
              </td>
            </tr>
            <tr v-if="orgs.length === 0"><td colspan="6" class="pc-empty">暂无组织</td></tr>
          </tbody>
        </table>
      </div>
    </div>
    <div v-else>
      <van-cell-group :title="`总经理（根组织）${roots.length ? ' · ' + roots[0].name : ''}`">
        <van-cell
          v-for="o in orgs.filter(x => x.parent_id !== null)"
          :key="o.id"
          :title="`${o.name}（${o.code}）`"
          :label="`负责人：${userName(o.manager_user_id)} · 层级 ${o.level}`"
        >
          <template #value>
            <select :value="o.manager_user_id ?? ''" @change="setManager(o, ($event.target as HTMLSelectElement).value)">
              <option value="">未设置</option>
              <option v-for="u in users" :key="u.id" :value="u.id">{{ u.display_name }}</option>
            </select>
          </template>
        </van-cell>
      </van-cell-group>
      <van-empty v-if="orgs.length === 0" description="暂无组织" />
    </div>
    </AppState>

    <van-popup v-model:show="showForm" position="bottom" round class="popup-form">
      <van-nav-bar title="新建组织" left-text="取消" @click-left="showForm = false" />
      <div class="popup-form-body">
        <van-form ref="formRef" @submit="createOrg" @failed="onFormFailed">
          <van-field v-model="form.code" label="组织编码" placeholder="ORG-004" :rules="rules.code" />
          <van-field v-model="form.name" label="组织名称" placeholder="部门名称" :rules="rules.name" />
          <van-field v-model.number="form.level" label="层级" type="digit" />
          <van-field name="parent_id" label="上级组织">
            <template #input>
              <select v-model.number="form.parent_id">
                <option :value="null">无（根组织）</option>
                <option v-for="o in orgs" :key="o.id" :value="o.id">{{ o.name }}</option>
              </select>
            </template>
          </van-field>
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
.page { padding-bottom: 20px; }
.popup-body { padding: 16px; }
select { border: 1px solid #dcdee0; border-radius: 4px; padding: 4px; font-size: 12px; }
.org-root-title { font-size: 14px; font-weight: 600; color: #323233; padding: 8px 0; }
.pc-empty { text-align: center; color: #969799; padding: 24px 0; }
</style>
