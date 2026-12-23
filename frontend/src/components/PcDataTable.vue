<script setup lang="ts">
import { computed, ref } from 'vue'

/**
 * PC 通用数据表格（P1 底座）
 * 提供密度切换、服务端排序、分页器与当前页 CSV 导出；
 * 单元格通过 #cell-<key> 插槽自定义渲染，保留业务视图的字段与操作自由度。
 */
export interface TableColumn {
  key: string
  title: string
  width?: string
  align?: 'left' | 'right'
  sortable?: boolean
}

const props = withDefaults(defineProps<{
  columns: TableColumn[]
  rows: Array<Record<string, any>>
  total: number
  page: number
  pageSize: number
  loading?: boolean
  emptyText?: string
  sortBy?: string
  sortOrder?: 'asc' | 'desc'
  exportName?: string
}>(), {
  loading: false,
  emptyText: '暂无数据',
  sortBy: '',
  sortOrder: 'desc',
  exportName: 'data',
})

const emit = defineEmits<{
  (e: 'update:page', value: number): void
  (e: 'update:pageSize', value: number): void
  (e: 'sort-change', payload: { key: string; order: 'asc' | 'desc' }): void
}>()

const density = ref<'compact' | 'comfortable'>('comfortable')
const pageModel = computed({
  get: () => props.page,
  set: (v: number) => emit('update:page', v),
})

function toggleSort(col: TableColumn) {
  if (!col.sortable) return
  const order = props.sortBy === col.key && props.sortOrder === 'asc' ? 'desc' : 'asc'
  emit('sort-change', { key: col.key, order })
}

function onPageSizeChange(e: Event) {
  emit('update:pageSize', Number((e.target as HTMLSelectElement).value))
}

function csvCell(value: unknown): string {
  const text = value === null || value === undefined ? '' : String(value)
  return /[",\r\n]/.test(text) ? `"${text.replace(/"/g, '""')}"` : text
}

function exportCsv() {
  const header = props.columns.map(c => csvCell(c.title)).join(',')
  const lines = props.rows.map(row => props.columns.map(c => csvCell(row[c.key])).join(','))
  const blob = new Blob(['\uFEFF', [header, ...lines].join('\r\n')], { type: 'text/csv;charset=utf-8' })
  const url = URL.createObjectURL(blob)
  const a = document.createElement('a')
  a.href = url
  a.download = `${props.exportName}_${new Date().toISOString().slice(0, 10)}.csv`
  a.click()
  URL.revokeObjectURL(url)
}
</script>

<template>
  <div class="pc-data-table" :class="`density-${density}`">
    <div class="table-toolbar">
      <span class="table-count">共 {{ total }} 条</span>
      <div class="toolbar-right">
        <span class="density-label">密度</span>
        <select v-model="density" class="density-select" aria-label="表格密度">
          <option value="comfortable">舒适</option>
          <option value="compact">紧凑</option>
        </select>
        <van-button size="mini" plain @click="exportCsv">导出 CSV</van-button>
      </div>
    </div>
    <div class="pc-table-wrap">
      <table class="pc-table">
        <thead>
          <tr>
            <th
              v-for="col in columns"
              :key="col.key"
              :style="col.width ? { width: col.width } : undefined"
              :class="{ 'pc-num': col.align === 'right', sortable: col.sortable }"
              @click="toggleSort(col)"
            >
              {{ col.title }}
              <span v-if="col.sortable" class="sort-indicator">
                {{ sortBy === col.key ? (sortOrder === 'asc' ? '↑' : '↓') : '↕' }}
              </span>
            </th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="(row, idx) in rows" :key="row.id ?? idx">
            <td
              v-for="col in columns"
              :key="col.key"
              :class="{ 'pc-num': col.align === 'right', ellipsis: true }"
            >
              <slot :name="`cell-${col.key}`" :row="row" :index="idx">{{ row[col.key] ?? '-' }}</slot>
            </td>
          </tr>
          <tr v-if="rows.length === 0">
            <td :colspan="columns.length" class="pc-empty">{{ loading ? '加载中…' : emptyText }}</td>
          </tr>
        </tbody>
      </table>
    </div>
    <div class="table-footer">
      <span>每页</span>
      <select :value="pageSize" class="page-size-select" aria-label="每页条数" @change="onPageSizeChange">
        <option :value="20">20</option>
        <option :value="50">50</option>
        <option :value="100">100</option>
      </select>
      <span>条</span>
      <van-pagination
        v-model="pageModel"
        :total-items="total"
        :items-per-page="pageSize"
        :show-page-size="3"
        force-ellipses
        mode="simple"
      />
    </div>
  </div>
</template>

<style scoped>
.pc-data-table { background: #fff; border-radius: 8px; overflow: hidden; }
.table-toolbar, .table-footer {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  padding: 8px 12px;
}
.table-toolbar { border-bottom: 1px solid var(--color-border); }
.table-footer { border-top: 1px solid var(--color-border); justify-content: flex-end; }
.table-count { font-size: var(--font-sm); color: var(--color-text-3); }
.toolbar-right { display: flex; align-items: center; gap: 8px; }
.density-label, .table-footer > span { font-size: var(--font-sm); color: var(--color-text-3); }
.density-select, .page-size-select {
  border: 1px solid var(--color-border-strong);
  border-radius: var(--radius-sm);
  padding: 2px 6px;
  font-size: var(--font-sm);
}
.sortable { cursor: pointer; user-select: none; }
.sortable:hover { color: var(--color-primary); }
.sort-indicator { font-size: 11px; margin-left: 2px; color: var(--color-text-3); }
.density-compact :deep(.pc-table th),
.density-compact :deep(.pc-table td) { padding: 5px 8px; }
</style>
