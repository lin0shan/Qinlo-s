/**
 * 统一请求封装（P0 底座）
 *
 * - apiRequest：底层 fetch 封装，自动注入 JWT，离线写操作入队；
 * - apiJson：面向业务视图的统一 JSON 请求，统一解析 detail、分级提示、401 跳登录；
 * - ApiError：统一的业务错误对象，携带状态码与后端 detail。
 */

import { showNotify } from 'vant'
import { enqueue, refreshPendingCount } from './offline_queue'
import { cacheGet } from './offline_storage'

const WRITE_METHODS = ['POST', 'PUT', 'PATCH', 'DELETE']

export type RequestOptions = RequestInit & {
  /** 离线时是否允许入队，默认写操作允许 */
  offlineQueue?: boolean
}

export type ApiJsonOptions = RequestOptions & {
  /** 成功提示文案；传 false 关闭成功提示 */
  successMessage?: string | false
  /** 失败兜底文案，默认取后端 detail */
  errorMessage?: string
  /** 是否统一弹出错误提示，默认 true */
  silent?: boolean
}

/** 离线暂存结果标记 */
export interface QueuedResult {
  queued: true
  message: string
}

export function isQueuedResult(value: unknown): value is QueuedResult {
  return !!value && typeof value === 'object' && (value as Record<string, unknown>).queued === true
}

/** 统一业务错误 */
export class ApiError extends Error {
  status: number
  detail: string
  payload: unknown

  constructor(status: number, detail: string, payload: unknown = null) {
    super(detail)
    this.name = 'ApiError'
    this.status = status
    this.detail = detail
    this.payload = payload
  }
}

/** 提取后端 detail（兼容 FastAPI 422 校验数组） */
function extractDetail(payload: unknown): string {
  if (typeof payload === 'string') return payload
  if (!payload || typeof payload !== 'object') return ''
  const detail = (payload as Record<string, unknown>).detail
  if (typeof detail === 'string') return detail
  if (Array.isArray(detail)) {
    const first = detail[0] as { msg?: string; loc?: unknown[] } | undefined
    if (first?.msg) {
      const field = Array.isArray(first.loc) ? String(first.loc[first.loc.length - 1]) : ''
      return field ? `${field}：${first.msg}` : first.msg
    }
  }
  return ''
}

/** 登录态失效事件，由 App.vue 统一处理跳转登录页 */
export function emitAuthExpired() {
  window.dispatchEvent(new CustomEvent('auth:expired'))
}

/**
 * 将后端返回的相对路径补全为可直接发给供应商的完整地址
 * - /api/... 为后端接口链接，直接拼当前站点源；
 * - /supplier/... 为前端 hash 路由，拼为 <origin>/#/supplier/...。
 */
export function toAbsoluteUrl(path: string): string {
  if (!path) return ''
  if (/^https?:\/\//i.test(path)) return path
  if (path.startsWith('/api/')) return `${window.location.origin}${path}`
  const routePath = path.startsWith('/') ? path : `/${path}`
  return `${window.location.origin}/#${routePath}`
}

/**
 * 统一请求入口
 *
 * 写操作在离线时入 IndexedDB 队列，返回 202 与 queued 标记，
 * 由同步引擎在恢复网络后自动重放；真实提交结果通过顶部同步条反馈。
 */
export async function apiRequest(url: string, options: RequestOptions = {}): Promise<Response> {
  const method = (options.method || 'GET').toUpperCase()

  if (!navigator.onLine && WRITE_METHODS.includes(method) && options.offlineQueue !== false) {
    const body = typeof options.body === 'string' ? options.body : null
    await enqueue(url, method, body ? JSON.parse(body) : null)
    const count = await refreshPendingCount()
    window.dispatchEvent(new CustomEvent('offline:queued', { detail: count }))
    showNotify({
      type: 'warning',
      message: '已离线暂存，联网后自动同步',
      duration: 2500,
    })
    return new Response(JSON.stringify({ queued: true, message: '已离线暂存，联网后自动同步' }), {
      status: 202,
      headers: { 'Content-Type': 'application/json' },
    })
  }

  if (!navigator.onLine && method === 'GET') {
    const cached = await cacheGet<any>(url)
    if (cached !== undefined) {
      return new Response(JSON.stringify(cached), {
        status: 200,
        headers: { 'Content-Type': 'application/json' },
      })
    }
    return new Response(JSON.stringify({ detail: '离线且无缓存' }), {
      status: 503,
      headers: { 'Content-Type': 'application/json' },
    })
  }

  // 注入登录令牌：后端对写操作强制校验 JWT，所有请求统一携带
  const headers = new Headers(options.headers)
  const token = localStorage.getItem('auth_token')
  if (token && !headers.has('Authorization')) {
    headers.set('Authorization', `Bearer ${token}`)
  }
  return fetch(url, { ...options, headers })
}

/**
 * 统一 JSON 请求：成功返回数据，失败抛 ApiError 并给出分级反馈
 *
 * 约定：
 * - 401 清理本地登录态并派发 auth:expired，由 App.vue 跳转登录页；
 * - 403 提示无权限；422 展示字段级校验信息；其他错误优先展示后端 detail；
 * - 离线入队返回 QueuedResult，调用方通过 isQueuedResult 判断，不按“已提交成功”处理。
 */
export function apiJson<T = any>(url: string, options?: ApiJsonOptions & { method?: 'GET' | 'get' }): Promise<T>
export function apiJson<T = any>(url: string, options: Omit<ApiJsonOptions, 'method'> & { method: string }): Promise<T | QueuedResult>
export function apiJson<T = any>(url: string, options: ApiJsonOptions = {}): Promise<T | QueuedResult> {
  return apiJsonRequest<T>(url, options)
}

async function apiJsonRequest<T>(url: string, options: ApiJsonOptions): Promise<T | QueuedResult> {
  const { successMessage, errorMessage, silent, ...requestOptions } = options
  let res: Response
  try {
    res = await apiRequest(url, requestOptions)
  } catch {
    const err = new ApiError(0, '网络连接失败，请检查服务是否运行')
    if (!silent) showNotify({ type: 'danger', message: err.detail })
    throw err
  }

  let payload: unknown = null
  try {
    payload = await res.json()
  } catch {
    payload = null
  }

  if (res.status === 202 && isQueuedResult(payload)) {
    return payload
  }

  if (!res.ok) {
    const detail = extractDetail(payload)
    const message = detail || errorMessage || `请求失败（${res.status}）`
    const err = new ApiError(res.status, message, payload)

    if (res.status === 401) {
      localStorage.removeItem('auth_token')
      localStorage.removeItem('auth_user')
      if (!url.includes('/auth/login')) emitAuthExpired()
      if (!silent) showNotify({ type: 'danger', message: detail || errorMessage || '登录已过期，请重新登录' })
    } else if (res.status === 403) {
      if (!silent) showNotify({ type: 'danger', message: detail || '无权限执行该操作' })
    } else if (!silent) {
      showNotify({ type: 'danger', message })
    }
    throw err
  }

  if (successMessage) {
    showNotify({ type: 'success', message: successMessage })
  }
  return payload as T
}

/**
 * 写操作统一入口：成功返回数据，离线入队返回 QueuedResult，业务失败返回 null。
 * 调用方需先通过 isQueuedResult 判断离线暂存，避免误报为“提交成功”。
 */
export async function submitJson<T = any>(
  url: string,
  options: ApiJsonOptions = {},
): Promise<T | QueuedResult | null> {
  try {
    return await apiJsonRequest<T>(url, options)
  } catch (err) {
    if (err instanceof ApiError) return null
    throw err
  }
}
