<script setup lang="ts">
import { apiJson, apiRequest } from '../../../utils/request'
import { usePageState } from '../../../composables/usePageState'
import { useLayout } from '../../../composables/useLayout'
import { onMounted, ref } from 'vue'
import { showToast } from 'vant'
import AppState from '../../../components/AppState.vue'

const { state: pageState, error: pageError, run: runPage } = usePageState()
const API = '/api/v1/warehouse'
const { isPC } = useLayout()

interface InboundRow {
  grn_code: string; material_code: string; material_name: string
  lot_no: string; qty: number; location_code: string; created_at: string | null
}
interface TurnoverRow {
  material_code: string; material_name: string; inbound_qty: number
  outbound_qty: number; current_qty: number; turnover_rate: number; turnover_days: number
}
interface AuditRow {
  id: number; entity_type: string; entity_id: number; from_status: string | null
  to_status: string; operator: string; created_at: string | null
}

const inbound = ref<InboundRow[]>([])
const turnover = ref<TurnoverRow[]>([])
const audit = ref<AuditRow[]>([])
const slowRatio = ref(0)
const start = ref('')
const end = ref('')

async function fetchAll() {
  const params = new URLSearchParams()
  if (start.value) params.set('start', new Date(start.value).toISOString())
  if (end.value) params.set('end', new Date(end.value).toISOString())
  await runPage(async () => {
    const [inboundData, turnoverData, auditData] = await Promise.all([
      apiJson<{ items: InboundRow[] }>(`${API}/reports/inbound-detail?${params}`, { silent: true }),
      apiJson<{ items: TurnoverRow[]; slow_ratio: number }>(`${API}/reports/turnover`, { silent: true }),
      apiJson<{ items: AuditRow[] }>(`${API}/reports/audit?page=1&page_size=50`, { silent: true }),
    ])
    inbound.value = inboundData.items || []
    turnover.value = turnoverData.items || []
    slowRatio.value = turnoverData.slow_ratio || 0
    audit.value = auditData.items || []
    return inboundData
  }, { isEmpty: data => !data?.items?.length })
}

async function download() {
  const params = new URLSearchParams()
  if (start.value) params.set('start', new Date(start.value).toISOString())
  if (end.value) params.set('end', new Date(end.value).toISOString())
  const res = await apiRequest(`${API}/reports/evidence?${params}`, { offlineQueue: false })
  if (!res.ok || !navigator.onLine) {
    showToast('导出失败，请检查网络')
    return
  }
  const blob = await res.blob()
  const url = URL.createObjectURL(blob)
  const link = document.createElement('a')
  link.href = url
  link.download = 'warehouse_evidence.csv'
  link.click()
  URL.revokeObjectURL(url)
}

onMounted(fetchAll)
</script>

<template>
  <div class="page">
    <van-nav-bar title="库存报表" fixed placeholder />
    <AppState :state="pageState" :error="pageError" empty-text="暂无入库明细" @retry="fetchAll">
    <div class="inline">
      <input v-model="start" class="input" type="date" />
      <input v-model="end" class="input" type="date" />
      <van-button size="mini" @click="fetchAll">查询</van-button>
      <van-button size="mini" type="primary" @click="download">导出证据</van-button>
    </div>

    <h4>入库明细</h4>
    <div v-if="isPC" class="pc-table-wrap">
      <table class="pc-table">
        <thead>
          <tr>
            <th style="width:16%">入库单号</th>
            <th style="width:15%">物料编码</th>
            <th>物料名称</th>
            <th style="width:12%">批次</th>
            <th style="width:12%">库位</th>
            <th style="width:110px" class="pc-num">数量</th>
            <th style="width:150px">创建时间</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="(item, index) in inbound" :key="`${item.grn_code}-${index}`">
            <td class="ellipsis">{{ item.grn_code }}</td>
            <td class="ellipsis">{{ item.material_code }}</td>
            <td class="ellipsis">{{ item.material_name }}</td>
            <td class="ellipsis">{{ item.lot_no }}</td>
            <td class="ellipsis">{{ item.location_code || '-' }}</td>
            <td class="pc-num">{{ item.qty }}</td>
            <td class="ellipsis">{{ item.created_at }}</td>
          </tr>
          <tr v-if="inbound.length === 0"><td colspan="7" class="pc-empty">暂无入库明细</td></tr>
        </tbody>
      </table>
    </div>
    <div v-else>
      <van-cell
        v-for="(item, index) in inbound"
        :key="`${item.grn_code}-${index}`"
        :title="`${item.grn_code} · ${item.material_code}`"
        :label="`批次 ${item.lot_no} · 库位 ${item.location_code || '-'} · ${item.created_at}`"
        :value="`${item.qty}`"
      />
    </div>

    <h4>库存周转</h4>
    <p class="hint">呆滞事件占比 {{ slowRatio }}%</p>
    <div v-if="isPC" class="pc-table-wrap">
      <table class="pc-table">
        <thead>
          <tr>
            <th style="width:15%">物料编码</th>
            <th>物料名称</th>
            <th style="width:110px" class="pc-num">入库</th>
            <th style="width:110px" class="pc-num">出库</th>
            <th style="width:110px" class="pc-num">现存</th>
            <th style="width:110px" class="pc-num">周转率</th>
            <th style="width:110px" class="pc-num">周转天数</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="item in turnover" :key="item.material_code">
            <td class="ellipsis">{{ item.material_code }}</td>
            <td class="ellipsis">{{ item.material_name }}</td>
            <td class="pc-num">{{ item.inbound_qty }}</td>
            <td class="pc-num">{{ item.outbound_qty }}</td>
            <td class="pc-num">{{ item.current_qty }}</td>
            <td class="pc-num">{{ item.turnover_rate }}</td>
            <td class="pc-num">{{ item.turnover_days }}</td>
          </tr>
          <tr v-if="turnover.length === 0"><td colspan="7" class="pc-empty">暂无周转数据</td></tr>
        </tbody>
      </table>
    </div>
    <div v-else>
      <van-cell
        v-for="item in turnover"
        :key="item.material_code"
        :title="`${item.material_code} · ${item.material_name}`"
        :label="`入 ${item.inbound_qty} / 出 ${item.outbound_qty} / 存 ${item.current_qty}`"
        :value="`${item.turnover_rate} 次 · ${item.turnover_days} 天`"
      />
    </div>

    <h4>审计追踪</h4>
    <div v-if="isPC" class="pc-table-wrap">
      <table class="pc-table">
        <thead>
          <tr>
            <th style="width:15%">实体类型</th>
            <th style="width:100px" class="pc-num">实体ID</th>
            <th style="width:110px">原状态</th>
            <th style="width:110px">新状态</th>
            <th style="width:110px">操作人</th>
            <th>创建时间</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="item in audit" :key="item.id">
            <td class="ellipsis">{{ item.entity_type }}</td>
            <td class="pc-num">{{ item.entity_id }}</td>
            <td class="ellipsis">{{ item.from_status || '无' }}</td>
            <td class="ellipsis">{{ item.to_status }}</td>
            <td class="ellipsis">{{ item.operator }}</td>
            <td class="ellipsis">{{ item.created_at || '' }}</td>
          </tr>
          <tr v-if="audit.length === 0"><td colspan="6" class="pc-empty">暂无审计记录</td></tr>
        </tbody>
      </table>
    </div>
    <div v-else>
      <van-cell
        v-for="item in audit"
        :key="item.id"
        :title="`${item.entity_type} · ${item.entity_id}`"
        :label="`${item.from_status || '无'} → ${item.to_status} · ${item.operator}`"
        :value="item.created_at || ''"
      />
    </div>
    </AppState>
  </div>
</template>

<style scoped>
.page { padding: 12px 12px 40px; }
.inline { display: flex; gap: 6px; align-items: center; margin: 10px 0; }
.input { flex: 1; min-width: 0; padding: 8px; border: 1px solid #dcdee0; border-radius: 4px; }
.hint { color: #969799; font-size: 12px; }
.pc-empty { text-align: center; color: #969799; padding: 24px 0; }
</style>
