<script setup lang="ts">
import { apiJson, isQueuedResult, submitJson } from '../../../utils/request'
import { focusFirstError, requiredRule, type FormFailedInfo, type FormRuleMap } from '../../../utils/formRules'
import { usePageState } from '../../../composables/usePageState'
import { confirmDanger } from '../../../composables/useDangerAction'
import { useLayout } from '../../../composables/useLayout'
import { ref, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import AppState from '../../../components/AppState.vue'

const { isPC } = useLayout()
const { state: pageState, error: pageError, run: runPage } = usePageState()
const router = useRouter()
const API = '/api/v1/auth'

interface User {
  id: number; username: string; display_name: string; role: string; status: string
  created_at: string | null
}

const users = ref<User[]>([])
const showForm = ref(false)
const editingId = ref<number | null>(null)
const formRef = ref<{ scrollToField?: (name: string) => void; submit?: () => void } | null>(null)

const form = ref({
  username: '', password: '', display_name: '', role: '查看者',
})

const rules: FormRuleMap = {
  username: [requiredRule('请填写用户名')],
  password: [{ validator: value => !!editingId.value || !!String(value ?? '').trim(), message: '请填写密码', trigger: 'onBlur' }],
}

function onFormFailed(info: FormFailedInfo) {
  focusFirstError(formRef, info)
}

async function fetchUsers() {
  await runPage(async () => {
    const data = await apiJson<{ items: User[] }>(`${API}/users`, { silent: true })
    users.value = data.items || []
    return data
  }, { isEmpty: data => !data?.items?.length })
}

function openCreate() {
  editingId.value = null
  form.value = { username: '', password: '', display_name: '', role: '查看者' }
  showForm.value = true
}

function openEdit(row: User) {
  editingId.value = row.id
  form.value = { username: row.username, password: '', display_name: row.display_name, role: row.role }
  showForm.value = true
}

async function saveUser() {
  const url = editingId.value ? `${API}/users/${editingId.value}` : `${API}/users`
  const method = editingId.value ? 'PUT' : 'POST'
  const body: Record<string, any> = { username: form.value.username, display_name: form.value.display_name, role: form.value.role }
  if (form.value.password) body.password = form.value.password

  const data = await submitJson(url, {
    method, headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
    successMessage: editingId.value ? '更新成功' : '创建成功',
  })
  if (isQueuedResult(data) || !data) return
  showForm.value = false
  await fetchUsers()
}

async function deleteUser(row: User) {
  if (!await confirmDanger({
    level: 'high',
    title: '删除用户',
    message: `确定删除用户「${row.username}」？删除后该账号无法登录。`,
    confirmText: '删除',
  })) return
  const data = await submitJson(`${API}/users/${row.id}`, { method: 'DELETE', successMessage: '删除成功' })
  if (isQueuedResult(data) || !data) return
  await fetchUsers()
}

function logout() {
  localStorage.removeItem('auth_token')
  localStorage.removeItem('auth_user')
  router.replace('/auth/login')
}

onMounted(() => fetchUsers())
</script>

<template>
  <div class="page">
    <van-nav-bar title="用户管理" fixed placeholder>
      <template #right>
        <van-button size="small" type="danger" @click="logout">退出</van-button>
      </template>
    </van-nav-bar>

    <van-button type="primary" block @click="openCreate" style="margin:8px 16px">新建用户</van-button>

    <AppState :state="pageState" :error="pageError" empty-text="暂无用户" @retry="fetchUsers">
    <!-- PC 端用户列表 -->
    <div v-if="isPC" class="pc-table-wrap">
      <table class="pc-table">
        <thead>
          <tr>
            <th style="width:8%" class="pc-num">ID</th>
            <th style="width:18%">用户名</th>
            <th>显示名</th>
            <th style="width:12%">角色</th>
            <th style="width:10%">状态</th>
            <th style="width:16%">操作</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="u in users" :key="u.id">
            <td class="pc-num">{{ u.id }}</td>
            <td class="ellipsis">{{ u.username }}</td>
            <td class="ellipsis">{{ u.display_name || '-' }}</td>
            <td>
              <van-tag :type="u.role === '管理员' ? 'danger' : u.role === '操作员' ? 'warning' : 'default'">
                {{ u.role }}
              </van-tag>
            </td>
            <td>
              <van-tag :type="u.status === '启用' ? 'success' : 'default'">{{ u.status }}</van-tag>
            </td>
            <td>
              <van-button size="mini" type="primary" @click="openEdit(u)">编辑</van-button>
              <van-button size="mini" type="danger" plain @click="deleteUser(u)" style="margin-left:6px">删除</van-button>
            </td>
          </tr>
          <tr v-if="!users.length"><td colspan="6" class="pc-empty">暂无用户</td></tr>
        </tbody>
      </table>
    </div>
    <div v-else>
      <van-cell-group>
        <van-cell v-for="u in users" :key="u.id" :title="u.username" :label="u.display_name || '-'">
          <template #value>
            <van-tag :type="u.role === '管理员' ? 'danger' : u.role === '操作员' ? 'warning' : 'default'" size="medium" style="margin-right:8px">{{ u.role }}</van-tag>
            <van-tag :type="u.status === '启用' ? 'success' : 'default'" size="medium">{{ u.status }}</van-tag>
          </template>
          <template #right-icon>
            <van-button size="mini" type="primary" @click.stop="openEdit(u)">编辑</van-button>
            <van-button size="mini" type="danger" @click.stop="deleteUser(u)" style="margin-left:4px">删除</van-button>
          </template>
        </van-cell>
      </van-cell-group>
      <van-empty v-if="!users.length" description="暂无用户" />
    </div>
    </AppState>

    <!-- 新建/编辑弹窗 -->
    <van-popup v-model:show="showForm" position="bottom" round class="popup-form">
      <van-nav-bar :title="editingId ? '编辑用户' : '新建用户'" left-text="取消" @click-left="showForm = false" />
      <div class="popup-form-body">
        <van-form ref="formRef" @submit="saveUser" @failed="onFormFailed">
          <van-field v-model="form.username" label="用户名" :disabled="!!editingId" :rules="rules.username" />
          <van-field v-model="form.password" label="密码" type="password" :placeholder="editingId ? '留空则不修改' : '请设置密码'" :rules="rules.password" />
          <van-field v-model="form.display_name" label="显示名" placeholder="选填" />
          <van-field label="角色" required>
            <template #input>
              <select v-model="form.role" class="van-select">
                <option value="管理员">管理员</option>
                <option value="操作员">操作员</option>
                <option value="查看者">查看者</option>
              </select>
            </template>
          </van-field>
        </van-form>
      </div>
      <div class="popup-form-footer">
        <van-button plain @click="showForm = false">取消</van-button>
        <van-button type="primary" @click="formRef?.submit?.()">{{ editingId ? '保存修改' : '创建用户' }}</van-button>
      </div>
    </van-popup>
  </div>
</template>

<style scoped>
.van-select {
  flex: 1; border: none; background: #f5f5f5; padding: 6px 10px; border-radius: 4px; font-size: 14px;
}
.pc-empty { text-align: center; color: #969799; padding: 24px 0; }
</style>