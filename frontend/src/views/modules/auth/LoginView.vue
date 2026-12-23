<script setup lang="ts">
import { submitJson, isQueuedResult } from '../../../utils/request'
import { focusFirstError, requiredRule, type FormFailedInfo, type FormRuleMap } from '../../../utils/formRules'
import { ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { showToast } from 'vant'

const router = useRouter()
const route = useRoute()
const API = '/api/v1/auth'
const formRef = ref<{ scrollToField?: (name: string) => void; submit?: () => void } | null>(null)

const username = ref('')
const password = ref('')
const loading = ref(false)

const rules: FormRuleMap = {
  username: [requiredRule('请输入用户名')],
  password: [requiredRule('请输入密码')],
}

function onFormFailed(info: FormFailedInfo) {
  focusFirstError(formRef, info)
}

async function login() {
  loading.value = true
  const data = await submitJson<{
    access_token: string; username: string; display_name: string; role: string
    user_id: number; org_id: number | null
  }>(`${API}/login`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ username: username.value, password: password.value }),
    offlineQueue: false,
    errorMessage: '用户名或密码错误',
  })
  loading.value = false
  if (isQueuedResult(data) || !data) return
  localStorage.setItem('auth_token', data.access_token)
  localStorage.setItem('auth_user', JSON.stringify({
    username: data.username,
    display_name: data.display_name,
    role: data.role,
    user_id: data.user_id,
    org_id: data.org_id,
  }))
  showToast('登录成功')
  const redirect = route.query.redirect
  router.replace(typeof redirect === 'string' && redirect.startsWith('/') ? redirect : '/')
}
</script>

<template>
  <div class="page">
    <van-nav-bar title="登录" fixed placeholder />
    <div class="login-box">
      <div class="login-title">Qinlo-s</div>
      <van-form ref="formRef" @submit="login" @failed="onFormFailed">
        <van-field v-model="username" label="用户名" placeholder="请输入用户名" :rules="rules.username" />
        <van-field v-model="password" label="密码" type="password" placeholder="请输入密码" :rules="rules.password" />
        <van-button type="primary" block :loading="loading" native-type="submit" style="margin-top:24px">登录</van-button>
      </van-form>
    </div>
  </div>
</template>

<style scoped>
.login-box { max-width: 360px; margin: 60px auto 0; padding: 0 24px; }
.login-title { font-size: 28px; font-weight: 700; color: var(--color-primary); text-align: center; margin-bottom: 32px; }
</style>
