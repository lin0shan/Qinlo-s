/**
 * 离线状态检测 + 自动/手动同步
 *
 * 监听 navigator.onLine 事件，提供响应式状态给 UI。
 * 网络恢复时自动触发 syncPending 同步离线操作队列；
 * 顶部同步条可通过 syncNow 手动重试同步失败的操作。
 */

import { ref, onMounted, onUnmounted } from 'vue'
import { showNotify } from 'vant'
import { refreshPendingCount } from '../utils/offline_queue'
import { autoSyncWhenOnline } from '../utils/sync_engine'

export type NetworkStatus = 'online' | 'offline' | 'syncing' | 'sync_failed'

export function useOffline() {
  const status = ref<NetworkStatus>(navigator.onLine ? 'online' : 'offline')
  const pendingCount = ref(0)

  let healthTimer: ReturnType<typeof setInterval> | null = null

  async function syncNow() {
    if (status.value === 'syncing') return
    if (!navigator.onLine) {
      status.value = 'offline'
      showNotify({ type: 'warning', message: '当前离线，暂无法同步' })
      return
    }
    const pending = await refreshPendingCount()
    if (pending === 0) {
      status.value = 'online'
      showNotify({ type: 'primary', message: '没有待同步的操作' })
      return
    }
    status.value = 'syncing'
    const result = await autoSyncWhenOnline()
    pendingCount.value = await refreshPendingCount()
    status.value = result.success ? 'online' : 'sync_failed'
    if (result.success) {
      showNotify({ type: 'success', message: `已同步 ${result.synced} 条离线操作` })
    } else {
      showNotify({ type: 'danger', message: `同步失败 ${result.failed} 条，请稍后重试` })
    }
  }

  async function handleOnline() {
    status.value = 'online'
    const pending = await refreshPendingCount()
    pendingCount.value = pending
    if (pending > 0) {
      status.value = 'syncing'
      const result = await autoSyncWhenOnline()
      status.value = result.success ? 'online' : 'sync_failed'
      pendingCount.value = await refreshPendingCount()
    }
  }

  function handleOffline() {
    status.value = 'offline'
  }

  function onQueued(e: Event) {
    pendingCount.value = (e as CustomEvent<number>).detail
    if (status.value === 'online') status.value = 'offline'
  }

  onMounted(async () => {
    window.addEventListener('online', handleOnline)
    window.addEventListener('offline', handleOffline)
    window.addEventListener('offline:queued', onQueued)
    pendingCount.value = await refreshPendingCount()

    // 定期健康检查（每 30 秒），检测静默断网
    healthTimer = setInterval(async () => {
      if (!navigator.onLine) {
        status.value = 'offline'
        return
      }
      try {
        const res = await fetch('/api/v1/health')
        if (res.ok && status.value !== 'online') {
          status.value = 'online'
          await handleOnline()
        }
      } catch {
        if (status.value === 'online') {
          status.value = 'offline'
        }
      }
    }, 30000)
  })

  onUnmounted(() => {
    window.removeEventListener('online', handleOnline)
    window.removeEventListener('offline', handleOffline)
    window.removeEventListener('offline:queued', onQueued)
    if (healthTimer) clearInterval(healthTimer)
  })

  return { status, pendingCount, syncNow }
}
