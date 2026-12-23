/**
 * 离线操作队列
 *
 * 断网时暂存操作，恢复网络后批量提交。
 * 操作格式遵循 OfflineOperation 接口。
 */

import { queueAdd, queueGetAll, queueDelete, queueClear } from './offline_storage'

export interface OfflineOperation {
  id: string
  url: string
  method: string
  body: any
  timestamp: number
}

let pendingCount = 0

export function getPendingCount(): number {
  return pendingCount
}

export async function refreshPendingCount(): Promise<number> {
  const ops = await queueGetAll()
  pendingCount = ops.length
  return pendingCount
}

export async function enqueue(url: string, method: string, body: any = null): Promise<OfflineOperation> {
  const operation: OfflineOperation = {
    id: `${Date.now()}-${Math.random().toString(36).substring(2, 9)}`,
    url,
    method,
    body,
    timestamp: Date.now(),
  }
  await queueAdd(operation)
  pendingCount++
  return operation
}

export async function getAllPending(): Promise<OfflineOperation[]> {
  const ops = await queueGetAll()
  ops.sort((a, b) => a.timestamp - b.timestamp)
  return ops
}

export async function removeOperation(id: string): Promise<void> {
  await queueDelete(id)
  pendingCount = Math.max(0, pendingCount - 1)
}

export async function clearAll(): Promise<void> {
  await queueClear()
  pendingCount = 0
}