<script setup lang="ts">
import { ref, onMounted, onUnmounted, computed, watch } from 'vue'
import { useRouter, useRoute } from 'vue-router'
import { showToast } from 'vant'
import { apiRequest } from './utils/request'
import { useOffline } from './composables/useOffline'
import { useLayout } from './composables/useLayout'
import { buildNavGroups, buildNavItems, MOBILE_TAB_ORDER } from './router/nav'

const router = useRouter()
const route = useRoute()
const { status, pendingCount, syncNow } = useOffline()
const { isPC } = useLayout()

// 从路由 meta 生成导航项（消除与 router/index.ts 的重复维护）
const tabs = computed(() => buildNavItems(router.getRoutes()))
const groups = computed(() => buildNavGroups(tabs.value))
// 移动端底部仅保留高频入口 +「更多」，避免 19 项全部平铺
const mobileTabs = computed(() => [
  ...MOBILE_TAB_ORDER
    .map(name => tabs.value.find(i => i.name === name))
    .filter((item): item is NonNullable<typeof item> => !!item),
  { name: 'More', label: '更多', icon: 'apps-o', group: '', mobileTab: false },
])

function groupOf(name: string): string {
  return tabs.value.find(i => i.name === name)?.group || ''
}

// 面包屑：分组 › 当前页
const breadcrumb = computed(() => {
  const group = route.meta?.group as string | undefined
  const title = route.meta?.title as string | undefined
  return [group, title].filter(Boolean).join(' / ')
})

const active = ref(route.name as string)
const activeGroup = ref(groupOf(active.value))
const isLoginPage = computed(() => route.name === 'Login')

// 当前登录用户（登录时写入 localStorage.auth_user）
interface AuthUser { username: string; display_name: string; role: string }
const currentUser = ref<AuthUser | null>(null)
function loadUser() {
  try {
    const raw = localStorage.getItem('auth_user')
    currentUser.value = raw ? JSON.parse(raw) : null
  } catch {
    currentUser.value = null
  }
}
loadUser()

// 登录失效事件（由 request.ts 派发）统一清理用户态并跳转登录页
function onAuthExpired() {
  currentUser.value = null
  router.replace({ name: 'Login', query: { redirect: route.fullPath } })
}

// 路由变化时重新读取用户信息并展开当前分组：登录后 replace('/') 会触发，无需手动刷新页面
watch(() => route.fullPath, () => {
  loadUser()
  active.value = route.name as string
  const group = groupOf(active.value)
  if (group) activeGroup.value = group
})

function toggleGroup(name: string) {
  activeGroup.value = activeGroup.value === name ? '' : name
}

function logout() {
  localStorage.removeItem('auth_token')
  localStorage.removeItem('auth_user')
  currentUser.value = null
  router.push('/auth/login')
}

// 快速切换账号：选择账号后仍需输入密码校验，不做免密 impersonation
interface SwitchUser { id: number; username: string; display_name: string; role: string }
const showSwitch = ref(false)
const switchUsers = ref<SwitchUser[]>([])
const switchUsername = ref('')
const switchPassword = ref('')
const switchLoading = ref(false)

async function openSwitch() {
  switchUsername.value = currentUser.value?.username || ''
  switchPassword.value = ''
  showSwitch.value = true
  try {
    const res = await apiRequest('/api/v1/auth/users')
    if (res.ok) switchUsers.value = (await res.json()).items || []
  } catch { /* 忽略加载失败 */ }
}

async function confirmSwitch() {
  if (!switchUsername.value) { showToast('请选择账号'); return }
  if (!switchPassword.value) { showToast('请输入密码'); return }
  switchLoading.value = true
  try {
    const res = await apiRequest('/api/v1/auth/login', {
      method: 'POST',
      offlineQueue: false,
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ username: switchUsername.value, password: switchPassword.value }),
    })
    if (!res.ok) {
      showToast((await res.json()).detail || '切换失败')
      return
    }
    const data = await res.json()
    localStorage.setItem('auth_token', data.access_token)
    localStorage.setItem('auth_user', JSON.stringify({
      username: data.username,
      display_name: data.display_name,
      role: data.role,
      user_id: data.user_id,
      org_id: data.org_id,
    }))
    // 刷新页面以确保各视图重新读取当前登录人与待办数据
    window.location.reload()
  } catch {
    showToast('网络错误')
  } finally {
    switchLoading.value = false
  }
}

function onTabChange(name: string) {
  router.push({ name })
}

function onNavClick(name: string) {
  active.value = name
  router.push({ name })
}

// 判断元素是否可见（非 display:none / visibility:hidden / 宽高为0）
function isElementVisible(el: Element): boolean {
  const rect = el.getBoundingClientRect()
  if (rect.width === 0 && rect.height === 0) return false
  const style = window.getComputedStyle(el)
  return style.display !== 'none' && style.visibility !== 'hidden' && style.opacity !== '0'
}

// 键盘快捷键
function onKeyDown(e: KeyboardEvent) {
  if (e.key === 'F2') {
    e.preventDefault()
    const input = document.querySelector('input[placeholder]') as HTMLInputElement
    if (input) input.focus()
  }
  if (e.key === 'Escape') {
    // 关闭最上层可见弹窗：优先触发弹窗内的关闭按钮，保证与点击关闭行为一致
    const popups = document.querySelectorAll<HTMLElement>('.van-popup')
    for (let i = popups.length - 1; i >= 0; i--) {
      const popup = popups[i]
      if (!isElementVisible(popup)) continue
      const closeBtn = popup.querySelector<HTMLElement>('.van-nav-bar__left, .van-popup__close-icon')
      if (closeBtn) {
        closeBtn.click()
        return
      }
      const cancel = popup.querySelector<HTMLElement>('.van-dialog__cancel')
      if (cancel) {
        cancel.click()
        return
      }
      // 无关闭按钮的提示类弹窗（如令牌链接）：点击同层遮罩关闭
      const zIndex = popup.style.zIndex
      const overlays = Array.from(document.querySelectorAll<HTMLElement>('.van-overlay'))
        .filter(el => isElementVisible(el) && (!zIndex || el.style.zIndex === zIndex))
      overlays[overlays.length - 1]?.click()
      return
    }
  }
  if (e.key === 'Enter') {
    // 排除输入框内的 Enter，保留原生行为（如 form submit、textarea 换行）
    const tag = (e.target as HTMLElement)?.tagName?.toLowerCase()
    if (tag === 'input' || tag === 'textarea' || tag === 'select') return
    if ((e.target as HTMLElement)?.isContentEditable) return

    // 优先处理 van-dialog 确认按钮
    const dialogConfirm = document.querySelector('.van-dialog .van-dialog__confirm')
    if (dialogConfirm && isElementVisible(dialogConfirm)) {
      e.preventDefault()
      ;(dialogConfirm as HTMLElement).click()
      return
    }

    // 处理 van-popup 中的确认按钮（取可见 popup 中最后一个 primary/danger 按钮）
    const popups = document.querySelectorAll('.van-overflow-hidden .van-popup, .van-popup--center, .van-popup--bottom')
    for (const popup of popups) {
      if (!isElementVisible(popup)) continue
      const btn = popup.querySelector('.van-button--primary, .van-button--danger') as HTMLElement
      if (btn && isElementVisible(btn)) {
        e.preventDefault()
        btn.click()
        return
      }
    }
  }
}
onMounted(() => {
  document.addEventListener('keydown', onKeyDown)
  window.addEventListener('auth:expired', onAuthExpired)
  loadUser()
})
onUnmounted(() => {
  document.removeEventListener('keydown', onKeyDown)
  window.removeEventListener('auth:expired', onAuthExpired)
})

const statusInfo: Record<string, { text: string; color: string; bg: string }> = {
  online: { text: '在线', color: '#07c160', bg: '#e8f8ee' },
  offline: { text: '离线', color: '#ff976a', bg: '#fff3eb' },
  syncing: { text: '同步中…', color: '#1989fa', bg: '#e8f2ff' },
  sync_failed: { text: '同步失败', color: '#ee0a24', bg: '#fde8ec' },
}
</script>

<template>
  <div class="app-container" :class="{ 'pc-layout': isPC && !isLoginPage }">
    <!-- 离线同步状态栏：有离线暂存或同步异常时常驻，并提供手动重试 -->
    <div
      class="sync-bar"
      v-if="!isLoginPage && (status !== 'online' || pendingCount > 0)"
      :style="{ color: statusInfo[status]?.color, background: statusInfo[status]?.bg }"
    >
      <span>{{ statusInfo[status]?.text }}</span>
      <span v-if="pendingCount > 0" style="margin-left:8px">
        {{ status === 'offline' ? '已暂存' : '' }} {{ pendingCount }} 条待同步 · 联网后自动同步
      </span>
      <button class="sync-retry" :disabled="status === 'syncing'" aria-label="立即同步离线暂存数据" @click="syncNow">立即同步</button>
    </div>

    <!-- PC 侧边栏 -->
    <aside v-if="isPC && !isLoginPage" class="pc-sidebar">
      <div class="sidebar-brand">Qinlo-s</div>
      <nav>
        <div v-for="group in groups" :key="group.name" class="nav-group">
          <div
            class="group-header"
            :class="{ active: activeGroup === group.name, 'has-active': group.items.some(i => i.name === active) }"
            role="button"
            tabindex="0"
            :aria-expanded="activeGroup === group.name"
            :aria-label="`${group.name}分组`"
            @click="toggleGroup(group.name)"
            @keydown.enter.prevent="toggleGroup(group.name)"
            @keydown.space.prevent="toggleGroup(group.name)"
          >
            <van-icon :name="group.icon" size="18" />
            <span>{{ group.name }}</span>
            <van-icon :name="activeGroup === group.name ? 'arrow-up' : 'arrow-down'" size="12" class="group-arrow" />
          </div>
          <div v-if="activeGroup === group.name" class="group-items">
            <div
              v-for="item in group.items"
              :key="item.name"
              class="sidebar-item"
              :class="{ active: active === item.name }"
              role="button"
              tabindex="0"
              :aria-current="active === item.name ? 'page' : undefined"
              :aria-label="item.label"
              @click="onNavClick(item.name)"
              @keydown.enter.prevent="onNavClick(item.name)"
              @keydown.space.prevent="onNavClick(item.name)"
            >
              <van-icon :name="item.icon" size="16" />
              <span>{{ item.label }}</span>
            </div>
          </div>
        </div>
      </nav>
      <div class="sidebar-user" v-if="currentUser">
        <div class="user-line">
          <span class="user-name">{{ currentUser.display_name || currentUser.username }}</span>
          <span class="user-role">{{ currentUser.role }}</span>
        </div>
        <div class="user-actions">
          <button class="user-logout" @click="openSwitch">切换账号</button>
          <button class="user-logout" @click="logout">退出登录</button>
        </div>
      </div>
      <div class="sidebar-user" v-else>
        <button class="user-logout" @click="router.push('/auth/login')">未登录 · 点击登录</button>
      </div>
    </aside>

    <main class="app-main">
      <!-- PC 面包屑 -->
      <div v-if="isPC && !isLoginPage && breadcrumb" class="pc-breadcrumb">
        <van-icon name="location-o" size="14" />
        <span>{{ breadcrumb }}</span>
      </div>
      <router-view />
    </main>

    <!-- 移动端 TabBar（高频入口 + 更多） -->
    <van-tabbar
      v-if="!isPC && !isLoginPage"
      v-model="active"
      :fixed="true"
      :border="true"
      active-color="#1989fa"
      @change="onTabChange"
    >
      <van-tabbar-item
        v-for="tab in mobileTabs"
        :key="tab.name"
        :name="tab.name"
        :icon="tab.icon"
      >
        {{ tab.label }}
      </van-tabbar-item>
    </van-tabbar>

    <!-- 移动端用户信息条 -->
    <div class="mobile-user" v-if="!isPC && !isLoginPage && currentUser">
      <span>{{ currentUser.display_name || currentUser.username }}</span>
      <span class="user-role">{{ currentUser.role }}</span>
      <button class="user-logout" @click="openSwitch">切换</button>
      <button class="user-logout" @click="logout">退出</button>
    </div>

    <!-- 快速切换账号弹窗 -->
    <van-popup v-model:show="showSwitch" position="center" round class="switch-popup" :style="{ width: isPC ? '420px' : '90vw' }">
      <van-nav-bar title="切换账号" left-text="取消" @click-left="showSwitch = false" />
      <div class="switch-body">
        <div class="switch-label">选择账号</div>
        <div class="switch-list">
          <div
            v-for="u in switchUsers"
            :key="u.id"
            class="switch-item"
            :class="{ active: switchUsername === u.username }"
            role="button"
            tabindex="0"
            :aria-label="`选择账号 ${u.display_name}`"
            @click="switchUsername = u.username"
            @keydown.enter.prevent="switchUsername = u.username"
            @keydown.space.prevent="switchUsername = u.username"
          >
            <span>{{ u.display_name }}</span>
            <span class="switch-role">{{ u.role }}</span>
          </div>
          <div v-if="switchUsers.length === 0" class="switch-empty">暂无可选账号</div>
        </div>
        <van-field
          v-model="switchPassword"
          type="password"
          label="密码"
          placeholder="请输入该账号密码"
          @keyup.enter="confirmSwitch"
        />
        <van-button type="primary" block :loading="switchLoading" style="margin-top:14px" @click="confirmSwitch">
          登录并切换
        </van-button>
      </div>
    </van-popup>
  </div>
</template>

<style scoped>
.app-container {
  min-height: 100vh;
  background: var(--color-bg-page);
}
.app-main {
  padding-bottom: 80px;
}

/* ====== PC Layout ====== */
.pc-layout {
  display: flex;
}
.pc-layout .app-main {
  flex: 1;
  margin-left: 200px;
  padding-bottom: 28px;
  min-height: 100vh;
}
.pc-breadcrumb {
  position: fixed;
  top: 46px;
  left: 200px;
  right: 0;
  z-index: 99;
  box-sizing: border-box;
  display: flex;
  align-items: center;
  gap: 6px;
  height: 28px;
  padding: 0 24px;
  font-size: var(--font-sm);
  color: var(--color-text-3);
  background: var(--color-bg-card);
  border-bottom: 1px solid var(--color-border);
}
.pc-sidebar {
  position: fixed;
  top: 0;
  left: 0;
  width: 200px;
  height: 100vh;
  background: #1a1a2e;
  color: #eee;
  z-index: var(--z-sidebar);
  display: flex;
  flex-direction: column;
}
.sidebar-brand {
  padding: 20px 16px;
  font-size: 18px;
  font-weight: 700;
  color: var(--color-primary);
  border-bottom: 1px solid rgba(255,255,255,0.08);
  margin-bottom: 8px;
}
.nav-group { margin-bottom: 2px; }
.group-header {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 12px 14px;
  cursor: pointer;
  font-size: var(--font-md);
  font-weight: 600;
  color: rgba(255,255,255,0.85);
  border-left: 3px solid transparent;
  transition: all 0.15s;
  user-select: none;
}
.group-header:hover { color: #fff; background: rgba(255,255,255,0.05); }
.group-header.has-active { color: var(--color-primary); }
.group-header.active { background: rgba(25,137,250,0.08); }
.group-arrow { margin-left: auto; opacity: 0.6; }
.sidebar-item {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 12px 16px;
  cursor: pointer;
  font-size: var(--font-md);
  color: rgba(255,255,255,0.65);
  transition: all 0.15s;
  border-left: 3px solid transparent;
}
.group-items .sidebar-item { padding: 9px 16px 9px 28px; font-size: var(--font-base); }
.sidebar-item:hover {
  color: #fff;
  background: rgba(255,255,255,0.05);
}
.sidebar-item.active {
  color: var(--color-primary);
  background: rgba(25,137,250,0.1);
  border-left-color: var(--color-primary);
}
.sidebar-user {
  margin-top: auto;
  padding: 12px 16px;
  border-top: 1px solid rgba(255,255,255,0.08);
}
.user-line {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 6px;
  margin-bottom: 8px;
}
.user-name { font-size: var(--font-base); color: #fff; }
.user-role {
  font-size: var(--font-xs);
  padding: 2px 6px;
  border-radius: 10px;
  background: rgba(25,137,250,0.2);
  color: var(--color-primary);
}
.user-logout {
  width: 100%;
  padding: 6px 0;
  font-size: var(--font-sm);
  color: rgba(255,255,255,0.6);
  background: transparent;
  border: 1px solid rgba(255,255,255,0.15);
  border-radius: var(--radius-sm);
  cursor: pointer;
}
.user-logout:hover { color: #fff; border-color: rgba(255,255,255,0.4); }
.user-actions { display: flex; gap: 6px; }
.user-actions .user-logout { flex: 1; }
.switch-popup { overflow: hidden; }
.switch-body { padding: 12px 16px 18px; max-height: 70vh; overflow-y: auto; }
.switch-label { font-size: var(--font-sm); color: var(--color-text-3); margin-bottom: 8px; }
.switch-list { display: grid; grid-template-columns: repeat(2, 1fr); gap: 8px; margin-bottom: 12px; }
.switch-item {
  display: flex;
  flex-direction: column;
  gap: 2px;
  padding: 8px 10px;
  border: 1px solid var(--color-border-strong);
  border-radius: var(--radius-sm);
  font-size: var(--font-base);
  cursor: pointer;
}
.switch-item.active {
  border-color: var(--color-primary);
  background: var(--color-primary-light);
  color: var(--color-primary);
}
.switch-role { font-size: var(--font-xs); color: var(--color-text-3); }
.switch-empty { grid-column: 1 / -1; text-align: center; color: var(--color-text-3); font-size: var(--font-sm); padding: 12px 0; }
.mobile-user {
  position: fixed;
  top: 46px;
  right: 8px;
  z-index: 50;
  display: flex;
  align-items: center;
  gap: 6px;
  padding: 3px 8px;
  background: rgba(255,255,255,0.92);
  border-radius: 12px;
  font-size: var(--font-xs);
  box-shadow: 0 1px 4px rgba(0,0,0,0.08);
}
.mobile-user .user-logout { width: auto; padding: 2px 6px; color: var(--color-text-2); border-color: var(--color-border-strong); }

/* ====== Sync Bar ====== */
.sync-bar {
  position: fixed;
  bottom: 50px;
  left: 0;
  right: 0;
  z-index: var(--z-sync-bar);
  padding: 4px 16px;
  font-size: var(--font-sm);
  text-align: center;
  font-weight: 500;
}
.pc-layout .sync-bar {
  bottom: 0;
  left: 200px;
}
.sync-retry {
  margin-left: 10px;
  padding: 1px 8px;
  font-size: var(--font-xs);
  border: 1px solid currentColor;
  border-radius: var(--radius-sm);
  background: transparent;
  color: inherit;
  cursor: pointer;
}
.sync-retry:disabled { opacity: 0.5; cursor: not-allowed; }
</style>
