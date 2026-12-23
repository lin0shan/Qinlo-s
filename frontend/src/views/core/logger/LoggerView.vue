<script setup lang="ts">
import { apiJson, apiRequest } from '../../../utils/request'
import { usePageState } from '../../../composables/usePageState'
import { useLayout } from '../../../composables/useLayout'
import { ref, onMounted } from 'vue'
import { showToast } from 'vant'
import AppState from '../../../components/AppState.vue'
import PcDataTable, { type TableColumn } from '../../../components/PcDataTable.vue'

const { isPC } = useLayout()
const { state: pageState, error: pageError, run: runPage } = usePageState()
const API = '/api/v1/logger'

interface LogEntry {
  timestamp?: string; level?: string; event?: string; message?: string
  [key: string]: any
}

const activeTab = ref('filter')
const logs = ref<LogEntry[]>([])
const total = ref(0)
const page = ref(1)
const pageSize = ref(50)
const loading = ref(false)
const actions = ref<string[]>([])

/* 筛选条件 */
const filterAction = ref('')
const filterStartDate = ref('')
const filterEndDate = ref('')

/* 搜索条件 */
const searchKeyword = ref('')

const columns: TableColumn[] = [
  { key: 'time_text', title: '时间', width: '18%' },
  { key: 'event_text', title: '事件', width: '22%' },
  { key: 'details', title: '详情', width: '60%' },
]

const tableRows = () => logs.value.map(log => ({
  ...log,
  time_text: formatTime(log.timestamp),
  event_text: getEvent(log),
  details: getDetails(log),
})) as Array<Record<string, any>>

async function fetchActions() {
  const data = await apiJson<{ actions: string[] }>(`${API}/actions`, { silent: true })
  actions.value = data?.actions || []
}

async function fetchLogs() {
  await runPage(async () => {
    const params = new URLSearchParams({ page: String(page.value), page_size: String(pageSize.value) })
    if (activeTab.value === 'filter') {
      if (filterAction.value) params.set('action', filterAction.value)
      if (filterStartDate.value) params.set('start_date', filterStartDate.value)
      if (filterEndDate.value) params.set('end_date', filterEndDate.value)
    } else if (activeTab.value === 'search') {
      if (searchKeyword.value) params.set('keyword', searchKeyword.value)
    }
    const data = await apiJson<{ items: LogEntry[]; total: number }>(`${API}/operations?${params}`, { silent: true })
    logs.value = data?.items || []
    total.value = data?.total || 0
    return data
  }, { isEmpty: data => !data?.items?.length })
}

function onFilter() { page.value = 1; fetchLogs() }
function onSearch() { page.value = 1; fetchLogs() }
function onTabChange() { page.value = 1; fetchLogs() }
function onPageChange() { fetchLogs() }

async function exportLogs() {
  const res = await apiRequest(`${API}/export`, { offlineQueue: false })
  if (!res.ok || !navigator.onLine) {
    showToast('导出失败，请检查网络')
    return
  }
  const blob = await res.blob()
  const url = URL.createObjectURL(blob)
  const a = document.createElement('a')
  a.href = url
  a.download = `operation_logs_${new Date().toISOString().slice(0, 10)}.csv`
  a.click()
  URL.revokeObjectURL(url)
}

function formatTime(ts: string | undefined): string {
  return ts?.substring(0, 19).replace('T', ' ') || '-'
}

function getEvent(log: LogEntry): string {
  return log.event || log.message || '-'
}

function getDetails(log: LogEntry): string {
  const exclude = ['timestamp', 'level', 'event', 'message', 'logger', 'log_level']
  const parts: string[] = []
  for (const [k, v] of Object.entries(log)) {
    if (!exclude.includes(k) && v !== null && v !== undefined) {
      parts.push(`${k}=${v}`)
    }
  }
  return parts.join(', ')
}

onMounted(() => {
  fetchActions()
  fetchLogs()
})
</script>

<template>
  <div class="page">
    <van-nav-bar title="运行日志" fixed placeholder />

    <van-tabs v-model:active="activeTab" @change="onTabChange">
      <van-tab title="筛选" name="filter">
        <div class="filter-bar">
          <select v-model="filterAction" class="filter-select" aria-label="日志类型" @change="onFilter">
            <option value="">全部类型</option>
            <option v-for="a in actions" :key="a" :value="a">{{ a }}</option>
          </select>
          <van-field v-model="filterStartDate" label="开始" type="date" @change="onFilter" style="flex:1" />
          <van-field v-model="filterEndDate" label="结束" type="date" @change="onFilter" style="flex:1" />
        </div>
        <van-button type="primary" size="small" @click="onFilter" style="margin:8px 16px">查询</van-button>
      </van-tab>

      <van-tab title="搜索" name="search">
        <van-search v-model="searchKeyword" placeholder="全文搜索" @search="onSearch" />
      </van-tab>

      <van-tab title="导出" name="export">
        <div style="padding:16px;text-align:center">
          <van-button type="primary" @click="exportLogs">导出操作日志</van-button>
        </div>
      </van-tab>
    </van-tabs>

    <AppState :state="pageState" :error="pageError" @retry="fetchLogs">
      <!-- PC 表格 / 移动端卡片 -->
      <div v-if="isPC" class="pc-wrap">
        <PcDataTable
          :columns="columns" :rows="tableRows()" :total="total"
          v-model:page="page" v-model:page-size="pageSize"
          :loading="loading" export-name="运行日志"
          @update:page="onPageChange" @update:page-size="onPageChange"
        >
          <template #cell-event_text="{ row }">
            <van-tag size="medium" type="primary">{{ row.event_text }}</van-tag>
          </template>
          <template #cell-details="{ row }">
            <span class="detail-text" :title="row.details">{{ row.details }}</span>
          </template>
        </PcDataTable>
      </div>

      <div v-else class="log-list">
        <div class="log-summary">共 {{ total }} 条记录</div>
        <div v-for="(log, idx) in logs" :key="idx" class="log-item">
          <div class="log-header">
            <span class="log-time">{{ formatTime(log.timestamp) }}</span>
            <van-tag size="medium" type="primary">{{ getEvent(log) }}</van-tag>
          </div>
          <div class="log-details">{{ getDetails(log) }}</div>
        </div>
        <div v-if="total > pageSize" class="pagination">
          <van-button size="small" :disabled="page <= 1" @click="page--; fetchLogs()">上一页</van-button>
          <span class="page-info">第 {{ page }} 页</span>
          <van-button size="small" :disabled="logs.length < pageSize" @click="page++; fetchLogs()">下一页</van-button>
        </div>
      </div>
    </AppState>
  </div>
</template>

<style scoped>
.filter-bar { display: flex; gap: 8px; padding: 8px 16px; align-items: center; }
.filter-select {
  border: 1px solid var(--color-border-strong); padding: 6px 10px; border-radius: 4px;
  font-size: 13px; background: #fff;
}
.log-list { padding: 0 16px; }
.log-summary { font-size: 13px; color: var(--color-text-3); padding: 8px 0; }
.log-item { background: #fff; border-radius: 6px; padding: 10px; margin-bottom: 8px; }
.log-header { display: flex; justify-content: space-between; align-items: center; margin-bottom: 4px; }
.log-time { font-size: 12px; color: var(--color-text-3); }
.log-details { font-size: 12px; color: var(--color-text-2); word-break: break-all; }
.detail-text { display: block; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.pagination { display: flex; justify-content: center; align-items: center; gap: 12px; padding: 16px; }
.page-info { font-size: 13px; color: var(--color-text-2); }
.pc-wrap { padding: 0; }
</style>
