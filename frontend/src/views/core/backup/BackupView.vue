<script setup lang="ts">
import { apiJson, isQueuedResult, submitJson } from '../../../utils/request'
import { focusFirstError, requiredRule, numberRule, type FormFailedInfo, type FormRuleMap } from '../../../utils/formRules'
import { usePageState } from '../../../composables/usePageState'
import { confirmDanger } from '../../../composables/useDangerAction'
import { useLayout } from '../../../composables/useLayout'
import { ref, onMounted } from 'vue'
import { showToast } from 'vant'
import AppState from '../../../components/AppState.vue'
import PcDataTable, { type TableColumn } from '../../../components/PcDataTable.vue'

type TagType = 'default' | 'primary' | 'success' | 'warning' | 'danger'

const { isPC } = useLayout()
const { state: pageState, error: pageError, run: runPage } = usePageState()
const API = '/api/v1/backup'

interface BackupRecord {
  id: number; file_name: string; file_size: number
  backup_type: string; encrypted: boolean; created_at: string | null
}

const backups = ref<BackupRecord[]>([])
const total = ref(0)
const page = ref(1)
const pageSize = ref(50)
const loading = ref(false)

/* 手动备份弹窗 */
const showBackup = ref(false)
const backupPassword = ref('')

/* 恢复弹窗 */
const showRestore = ref(false)
const restoreTarget = ref<BackupRecord | null>(null)
const restorePassword = ref('')

/* 定时配置 */
const showSchedule = ref(false)
const intervalHours = ref(24)
const scheduleRunning = ref(false)
const scheduleFormRef = ref<{ scrollToField?: (name: string) => void; submit?: () => void } | null>(null)
const scheduleRules: FormRuleMap = {
  intervalHours: [requiredRule('请填写间隔小时'), numberRule('间隔需为 1~720 的整数', { min: 1, max: 720, integer: true })],
}

const columns: TableColumn[] = [
  { key: 'file_name', title: '备份文件', width: '34%' },
  { key: 'backup_type', title: '类型', width: '12%' },
  { key: 'file_size_text', title: '大小', width: '10%', align: 'right' },
  { key: 'encrypted_text', title: '加密', width: '8%' },
  { key: 'created_text', title: '创建时间', width: '18%' },
  { key: 'actions', title: '操作', width: '18%' },
]

const tableRows = () => backups.value.map(b => ({
  ...b,
  file_size_text: formatSize(b.file_size),
  encrypted_text: b.encrypted ? '是' : '否',
  created_text: b.created_at?.substring(0, 16).replace('T', ' ') || '-',
  actions: '',
})) as Array<Record<string, any>>

async function fetchBackups() {
  await runPage(async () => {
    const params = new URLSearchParams({ page: String(page.value), page_size: String(pageSize.value) })
    const data = await apiJson<{ items: BackupRecord[]; total: number }>(`${API}?${params}`, { silent: true })
    backups.value = data?.items || []
    total.value = data?.total || 0
    return data
  }, { isEmpty: data => !data?.items?.length })
}

async function fetchScheduleStatus() {
  const data = await apiJson<{ running: boolean }>(`${API}/schedule/status`, { silent: true })
  scheduleRunning.value = !!data?.running
}

async function createBackup() {
  const body = backupPassword.value ? { password: backupPassword.value } : {}
  const data = await submitJson<{ file_name: string }>(`${API}`, {
    method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body),
    successMessage: '备份成功',
  })
  if (isQueuedResult(data)) {
    showToast(data.message)
    return
  }
  if (!data) return
  showBackup.value = false
  backupPassword.value = ''
  await fetchBackups()
}

async function deleteBackup(id: number) {
  const b = backups.value.find(item => item.id === id)
  if (!b) return
  if (!await confirmDanger({
    level: 'high',
    title: '删除备份',
    message: `删除备份 ${b.file_name}？删除后无法恢复。`,
    confirmText: '删除',
  })) return
  const data = await submitJson(`${API}/${b.id}`, { method: 'DELETE', successMessage: '删除成功' })
  if (isQueuedResult(data) || !data) return
  await fetchBackups()
}

function openRestore(id: number) {
  const b = backups.value.find(item => item.id === id)
  if (!b) return
  restoreTarget.value = b
  restorePassword.value = ''
  showRestore.value = true
}

async function doRestore() {
  if (!restoreTarget.value) return
  if (!await confirmDanger({
    level: 'high',
    title: '确认恢复',
    message: `恢复 ${restoreTarget.value.file_name}？当前数据将自动备份，恢复后需重启服务。`,
    confirmText: '恢复',
  })) return
  const body: Record<string, unknown> = { file_name: restoreTarget.value.file_name }
  if (restorePassword.value) body.password = restorePassword.value
  const data = await submitJson<{ message: string }>(`${API}/restore`, {
    method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body),
    offlineQueue: false,
  })
  if (!data) return
  showToast(data.message || '恢复成功')
  showRestore.value = false
  await fetchBackups()
}

function onScheduleFailed(info: FormFailedInfo) {
  focusFirstError(scheduleFormRef, info)
}

async function saveSchedule() {
  const data = await submitJson(`${API}/schedule`, {
    method: 'POST', headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ interval_hours: Number(intervalHours.value) }),
    successMessage: '定时备份已配置',
  })
  if (isQueuedResult(data) || !data) return
  showSchedule.value = false
  await fetchScheduleStatus()
}

function formatSize(bytes: number): string {
  if (bytes < 1024) return `${bytes}B`
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)}KB`
  return `${(bytes / 1024 / 1024).toFixed(1)}MB`
}

function typeTag(type: string): TagType {
  if (type === 'manual') return 'primary'
  if (type === 'auto') return 'success'
  if (type === 'pre_restore') return 'warning'
  return 'default'
}

onMounted(() => {
  fetchBackups()
  fetchScheduleStatus()
})
</script>

<template>
  <div class="page">
    <van-nav-bar title="备份恢复" fixed placeholder />

    <AppState :state="pageState" :error="pageError" @retry="fetchBackups">
      <div class="action-bar">
        <van-button type="primary" size="small" @click="showBackup = true">手动备份</van-button>
        <van-button type="warning" size="small" @click="showSchedule = true">定时配置</van-button>
        <van-tag v-if="scheduleRunning" type="success" style="margin-left:8px">定时已启用</van-tag>
      </div>

      <!-- PC 表格 / 移动端卡片 -->
      <div v-if="isPC" class="pc-wrap">
        <PcDataTable
          :columns="columns" :rows="tableRows()" :total="total"
          v-model:page="page" v-model:page-size="pageSize"
          :loading="loading" export-name="备份记录"
          @update:page="fetchBackups" @update:page-size="fetchBackups"
        >
          <template #cell-backup_type="{ row }">
            <van-tag :type="typeTag(row.backup_type)" size="medium">{{ row.backup_type }}</van-tag>
          </template>
          <template #cell-actions="{ row }">
            <div class="row-actions">
              <van-button size="mini" type="success" @click="openRestore(row.id)">恢复</van-button>
              <van-button size="mini" type="danger" @click="deleteBackup(row.id)">删除</van-button>
            </div>
          </template>
        </PcDataTable>
      </div>

      <div v-else class="backup-list">
        <div v-for="b in backups" :key="b.id" class="backup-item">
          <div class="backup-header">
            <span class="backup-name">{{ b.file_name }}</span>
            <van-tag :type="typeTag(b.backup_type)" size="medium">{{ b.backup_type }}</van-tag>
          </div>
          <div class="backup-meta">
            <span>{{ formatSize(b.file_size) }}</span>
            <span v-if="b.encrypted"> | 加密</span>
            <span> | {{ b.created_at?.substring(0, 16).replace('T', ' ') || '-' }}</span>
          </div>
          <div class="backup-actions">
            <van-button size="mini" type="success" @click="openRestore(b.id)">恢复</van-button>
            <van-button size="mini" type="danger" @click="deleteBackup(b.id)">删除</van-button>
          </div>
        </div>
      </div>
    </AppState>

    <!-- 手动备份弹窗 -->
    <van-dialog v-model:show="showBackup" title="手动备份" show-cancel-button @confirm="createBackup">
      <van-field v-model="backupPassword" label="加密密码" placeholder="留空则不加密" style="margin:16px" />
    </van-dialog>

    <!-- 恢复弹窗 -->
    <van-popup v-model:show="showRestore" position="bottom" round class="popup-form">
      <van-nav-bar :title="`恢复 - ${restoreTarget?.file_name}`" left-text="取消" @click-left="showRestore = false" />
      <div class="popup-form-body">
        <van-field v-model="restorePassword" label="解密密码" placeholder="加密备份需填写" />
      </div>
      <div class="popup-form-footer">
        <van-button plain @click="showRestore = false">取消</van-button>
        <van-button type="success" @click="doRestore">确认恢复</van-button>
      </div>
    </van-popup>

    <!-- 定时配置弹窗 -->
    <van-popup v-model:show="showSchedule" position="bottom" round class="popup-form">
      <van-nav-bar title="定时备份配置" left-text="取消" @click-left="showSchedule = false" />
      <div class="popup-form-body">
        <van-form ref="scheduleFormRef" @submit="saveSchedule" @failed="onScheduleFailed">
          <van-field v-model="intervalHours" label="间隔(小时)" type="digit" :rules="scheduleRules.intervalHours" />
        </van-form>
      </div>
      <div class="popup-form-footer">
        <van-button plain @click="showSchedule = false">取消</van-button>
        <van-button type="primary" @click="scheduleFormRef?.submit?.()">保存配置</van-button>
      </div>
    </van-popup>
  </div>
</template>

<style scoped>
.action-bar {
  display: flex; align-items: center; gap: 8px; padding: 12px 16px; background: #fff; margin-bottom: 8px;
}
.backup-list { padding: 0 16px; }
.backup-item { background: #fff; border-radius: 8px; padding: 12px; margin-bottom: 8px; }
.backup-header { display: flex; justify-content: space-between; align-items: center; margin-bottom: 4px; }
.backup-name { font-size: 13px; font-weight: 500; word-break: break-all; }
.backup-meta { font-size: 12px; color: var(--color-text-3); margin-bottom: 8px; }
.backup-actions, .row-actions { display: flex; gap: 8px; justify-content: flex-end; }

.pc-wrap { padding: 0; }
</style>
