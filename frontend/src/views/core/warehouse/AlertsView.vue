<script setup lang="ts">
import { apiJson, isQueuedResult, submitJson } from '../../../utils/request'
import { usePageState } from '../../../composables/usePageState'
import { useLayout } from '../../../composables/useLayout'
import { onMounted, ref } from 'vue'
import { showToast } from 'vant'
import AppState from '../../../components/AppState.vue'

const { state: pageState, error: pageError, run: runPage } = usePageState()
const API = '/api/v1/warehouse'
const { isPC } = useLayout()

interface Rule { id: number; code: string; rule_type: string; threshold: number; days: number; enabled: number }
interface Alert { id: number; rule_type: string; level: string; message: string; status: string; created_at: string | null }
interface Push { id: number; event_id: number; channel: string; receiver: string; status: string; created_at: string | null }

const rules = ref<Rule[]>([])
const alerts = ref<Alert[]>([])
const pushes = ref<Push[]>([])
const ruleForm = ref({ code: '', rule_type: '安全库存', threshold: 0, days: 0 })
const statusFilter = ref('')

async function fetchAll() {
  await runPage(async () => {
    const [ruleData, alertData, pushData] = await Promise.all([
      apiJson<{ items: Rule[] }>(`${API}/alert-rules`, { silent: true }),
      apiJson<{ items: Alert[] }>(`${API}/alerts`, { silent: true }),
      apiJson<{ items: Push[] }>(`${API}/alert-pushes`, { silent: true }),
    ])
    rules.value = ruleData.items || []
    alerts.value = alertData.items || []
    pushes.value = pushData.items || []
    return alertData
  }, { isEmpty: data => !data?.items?.length })
}

async function saveRule() {
  const data = await submitJson(`${API}/alert-rules`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(ruleForm.value),
    successMessage: '规则已保存',
  })
  if (isQueuedResult(data) || !data) return
  await fetchAll()
}

async function generate() {
  const data = await submitJson<{ generated: number }>(`${API}/alerts/generate`, { method: 'POST' })
  if (isQueuedResult(data) || !data) return
  showToast(`生成 ${data.generated} 条预警`)
  await fetchAll()
}

async function handle(item: Alert, status: string) {
  const data = await submitJson(`${API}/alerts/${item.id}/handle`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ status }),
    successMessage: '预警已处理',
  })
  if (isQueuedResult(data) || !data) return
  await fetchAll()
}

async function push(item: Alert) {
  const data = await submitJson(`${API}/alerts/${item.id}/push`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ channel: '站内', receiver: '仓库主管' }),
    successMessage: '已推送',
  })
  if (isQueuedResult(data) || !data) return
  await fetchAll()
}

const filteredAlerts = () => {
  if (!statusFilter.value) return alerts.value
  return alerts.value.filter(item => item.status === statusFilter.value)
}

onMounted(fetchAll)
</script>

<template>
  <div class="page">
    <van-nav-bar title="库存预警" fixed placeholder />
    <AppState :state="pageState" :error="pageError" empty-text="暂无预警数据" @retry="fetchAll">
    <div class="toolbar">
      <van-button size="small" @click="fetchAll">刷新</van-button>
      <van-button size="small" type="primary" @click="generate">生成预警</van-button>
    </div>

    <h4>预警规则</h4>
    <div v-if="isPC" class="pc-table-wrap">
      <table class="pc-table">
        <thead>
          <tr>
            <th style="width:20%">编码</th>
            <th style="width:16%">规则类型</th>
            <th style="width:110px" class="pc-num">阈值</th>
            <th style="width:110px" class="pc-num">天数</th>
            <th style="width:90px" class="pc-num">启用</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="rule in rules" :key="rule.id">
            <td class="ellipsis">{{ rule.code }}</td>
            <td>{{ rule.rule_type }}</td>
            <td class="pc-num">{{ rule.threshold }}</td>
            <td class="pc-num">{{ rule.days }}</td>
            <td class="pc-num">{{ rule.enabled }}</td>
          </tr>
          <tr v-if="rules.length === 0"><td colspan="5" class="pc-empty">暂无预警规则</td></tr>
        </tbody>
      </table>
    </div>
    <div v-else>
      <van-cell
        v-for="rule in rules"
        :key="rule.id"
        :title="`${rule.code} · ${rule.rule_type}`"
        :label="`阈值 ${rule.threshold} · 天数 ${rule.days} · 启用 ${rule.enabled}`"
      />
    </div>
    <div class="form">
      <van-field v-model="ruleForm.code" label="编码" placeholder="SAFETY-CUSTOM" />
      <select v-model="ruleForm.rule_type" class="select">
        <option value="安全库存">安全库存</option>
        <option value="缺料">缺料</option>
        <option value="呆滞">呆滞</option>
      </select>
      <input v-model.number="ruleForm.threshold" class="input" type="number" min="0" placeholder="阈值" />
      <input v-model.number="ruleForm.days" class="input" type="number" min="0" placeholder="天数" />
      <van-button size="small" type="primary" @click="saveRule">新增规则</van-button>
    </div>

    <h4>预警事件</h4>
    <select v-model="statusFilter" class="select">
      <option value="">全部状态</option>
      <option value="待处理">待处理</option>
      <option value="已处理">已处理</option>
      <option value="已忽略">已忽略</option>
    </select>
    <div v-if="isPC" class="pc-table-wrap">
      <table class="pc-table">
        <thead>
          <tr>
            <th style="width:14%">规则类型</th>
            <th style="width:10%">级别</th>
            <th style="width:10%">状态</th>
            <th>预警内容</th>
            <th style="width:150px">创建时间</th>
            <th style="width:170px">操作</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="item in filteredAlerts()" :key="item.id">
            <td>{{ item.rule_type }}</td>
            <td>{{ item.level }}</td>
            <td>{{ item.status }}</td>
            <td class="ellipsis">{{ item.message }}</td>
            <td class="ellipsis">{{ item.created_at }}</td>
            <td>
              <div v-if="item.status === '待处理'" class="actions">
                <van-button size="mini" type="primary" @click="handle(item, '已处理')">已处理</van-button>
                <van-button size="mini" @click="push(item)">推送</van-button>
                <van-button size="mini" @click="handle(item, '已忽略')">忽略</van-button>
              </div>
            </td>
          </tr>
          <tr v-if="filteredAlerts().length === 0"><td colspan="6" class="pc-empty">暂无预警事件</td></tr>
        </tbody>
      </table>
    </div>
    <div v-else>
      <div v-for="item in filteredAlerts()" :key="item.id" class="card">
        <p>{{ item.rule_type }} · {{ item.level }} · {{ item.status }}</p>
        <p class="hint">{{ item.message }}</p>
        <div v-if="item.status === '待处理'" class="actions">
          <van-button size="mini" type="primary" @click="handle(item, '已处理')">已处理</van-button>
          <van-button size="mini" @click="push(item)">推送</van-button>
          <van-button size="mini" @click="handle(item, '已忽略')">忽略</van-button>
        </div>
      </div>
    </div>

    <h4>推送记录</h4>
    <div v-if="isPC" class="pc-table-wrap">
      <table class="pc-table">
        <thead>
          <tr>
            <th style="width:100px" class="pc-num">事件ID</th>
            <th style="width:110px">渠道</th>
            <th>接收人</th>
            <th style="width:110px">状态</th>
            <th style="width:160px">创建时间</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="item in pushes" :key="item.id">
            <td class="pc-num">{{ item.event_id }}</td>
            <td>{{ item.channel }}</td>
            <td class="ellipsis">{{ item.receiver || '未指定接收人' }}</td>
            <td>{{ item.status }}</td>
            <td class="ellipsis">{{ item.created_at }}</td>
          </tr>
          <tr v-if="pushes.length === 0"><td colspan="5" class="pc-empty">暂无推送记录</td></tr>
        </tbody>
      </table>
    </div>
    <div v-else>
      <van-cell
        v-for="item in pushes"
        :key="item.id"
        :title="`事件 ${item.event_id} · ${item.channel}`"
        :label="`${item.receiver || '未指定接收人'} · ${item.created_at}`"
        :value="item.status"
      />
    </div>
    </AppState>
  </div>
</template>

<style scoped>
.page { padding: 12px 12px 40px; }
.toolbar { display: flex; gap: 8px; margin: 10px 0; }
.form { padding: 10px 0; }
.select, .input { width: 100%; padding: 8px; margin: 6px 0; border: 1px solid #dcdee0; border-radius: 4px; }
.card { background: #fff; padding: 10px; border-radius: 6px; margin: 8px 0; }
.actions { display: flex; gap: 8px; margin-top: 8px; }
.hint { color: #969799; font-size: 12px; }
.pc-empty { text-align: center; color: #969799; padding: 24px 0; }
</style>
