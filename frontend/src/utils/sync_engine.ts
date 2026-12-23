/**
 * 离线同步引擎
 *
 * 恢复网络时批量提交操作队列。
 * 照片 blob 上传后替换路径。
 */

import { getAllPending, removeOperation, refreshPendingCount } from './offline_queue'
import type { OfflineOperation } from './offline_queue'
import { cachePut } from './offline_storage'

export type SyncResult = {
  success: boolean
  synced: number
  failed: number
  errors: string[]
}

let syncing = false

/** 读取登录令牌，离线重放时同样需要 JWT */
function getAuthHeaders(): Record<string, string> {
  const token = localStorage.getItem('auth_token')
  return token
    ? { 'Content-Type': 'application/json', Authorization: `Bearer ${token}` }
    : { 'Content-Type': 'application/json' }
}

export function isSyncing(): boolean {
  return syncing
}

export async function syncPending(): Promise<SyncResult> {
  if (syncing) {
    return { success: false, synced: 0, failed: 0, errors: ['同步进行中'] }
  }

  syncing = true
  const result: SyncResult = { success: true, synced: 0, failed: 0, errors: [] }

  try {
    const operations = await getAllPending()

    for (const op of operations) {
      try {
        const res = await fetch(op.url, {
          method: op.method,
          headers: getAuthHeaders(),
          body: op.body ? JSON.stringify(op.body) : undefined,
        })

        if (res.ok) {
          await removeOperation(op.id)
          result.synced++

          /* 成功后刷新对应缓存 */
          const cacheKey = _getCacheKey(op)
          if (cacheKey) {
            try {
              const freshRes = await fetch(cacheKey, { headers: getAuthHeaders() })
              if (freshRes.ok) {
                const data = await freshRes.json()
                await cachePut(cacheKey, data)
              }
            } catch { /* 缓存刷新失败不影响同步 */ }
          }
        } else {
          result.failed++
          result.errors.push(`${op.url}: ${res.status}`)
        }
      } catch (e) {
        result.failed++
        result.errors.push(`${op.url}: ${(e as Error).message}`)
      }
    }

    if (result.failed > 0) {
      result.success = false
    }

    await refreshPendingCount()
  } finally {
    syncing = false
  }

  return result
}

function _getCacheKey(op: OfflineOperation): string | null {
  /* POST/PUT/DELETE 操作后刷新对应的 GET 列表；仅刷新具体资源路径，避免 /api/v1 这类无效地址 */
  if (!['POST', 'PUT', 'DELETE'].includes(op.method)) return null
  const cacheKey = op.url.split('?')[0].split('/').slice(0, -1).join('/')
  return cacheKey.split('/').filter(Boolean).length >= 3 ? cacheKey : null
}

export async function autoSyncWhenOnline(): Promise<SyncResult> {
  if (!navigator.onLine) {
    return { success: false, synced: 0, failed: 0, errors: ['网络不可用'] }
  }
  const pending = await getAllPending()
  if (pending.length === 0) {
    return { success: true, synced: 0, failed: 0, errors: [] }
  }
  return await syncPending()
}