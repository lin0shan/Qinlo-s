<script setup lang="ts">
import { apiJson, isQueuedResult, submitJson } from '../../../utils/request'
import { usePageState } from '../../../composables/usePageState'
import { confirmDanger } from '../../../composables/useDangerAction'
import { useLayout } from '../../../composables/useLayout'
import { onMounted, onUnmounted, ref } from 'vue'
import { showToast } from 'vant'
import AppState from '../../../components/AppState.vue'

const { state: pageState, error: pageError, run: runPage } = usePageState()
const API = '/api/v1/warehouse'
const { isPC } = useLayout()

type TagType = 'default' | 'primary' | 'success' | 'warning' | 'danger'

interface Material { id: number; code: string; name: string }
interface Warehouse { id: number; name: string }
interface Location { id: number; code: string; warehouse_id: number }
interface Order { id: number; code: string; supplier_name: string }
interface ExceptionItem { id: number; exception_type: string; qty: number; reason: string; status: string }
interface GRNItem { id: number; material_name: string; planned_qty: number; received_qty: number; status: string }
interface GRN { id: number; code: string; status: string; warehouse_name: string; items: GRNItem[]; exceptions: ExceptionItem[] }

const grns = ref<GRN[]>([])
const exceptions = ref<ExceptionItem[]>([])
const materials = ref<Material[]>([])
const warehouses = ref<Warehouse[]>([])
const locations = ref<Location[]>([])
const orders = ref<Order[]>([])
const detail = ref<GRN | null>(null)
const showDetail = ref(false)
const videoRef = ref<HTMLVideoElement | null>(null)
const BarcodeDetectorCtor = (window as any).BarcodeDetector
const cameraSupported = ref(Boolean(BarcodeDetectorCtor))
let cameraStream: MediaStream | null = null
let detectTimer = 0

const grnForm = ref({ purchase_order_id: 0, warehouse_id: 0 })
const scanForm = ref({ payload: '', qty: 1, location_code: '', client_op_id: '' })
const manualForm = ref({ material_id: 0, qty: 1, lot_no: '', location_code: '', client_op_id: '', remark: '' })

function statusType(status: string): TagType {
  if (status === '已过账') return 'success'
  if (status === '部分入库') return 'primary'
  if (status === '待扫码') return 'warning'
  if (status === '已取消') return 'danger'
  return 'default'
}

function newOpId() {
  return `${Date.now()}-${Math.random().toString(36).slice(2)}`
}

function resetForms() {
  scanForm.value = { payload: '', qty: 1, location_code: '', client_op_id: newOpId() }
  manualForm.value = {
    material_id: materials.value[0]?.id || 0,
    qty: 1,
    lot_no: '',
    location_code: '',
    client_op_id: newOpId(),
    remark: '',
  }
}

async function fetchAll() {
  await runPage(async () => {
    const [grnData, materialData, warehouseData, locationData, orderData, excData] = await Promise.all([
      apiJson<{ items: GRN[] }>(`${API}/grns?page=1&page_size=50`, { silent: true }),
      apiJson<{ items: Material[] }>('/api/v1/inventory/materials?page=1&page_size=100', { silent: true }),
      apiJson<{ items: Warehouse[] }>(`${API}/warehouses`, { silent: true }),
      apiJson<{ items: Location[] }>(`${API}/locations`, { silent: true }),
      apiJson<{ items: Order[] }>('/api/v1/inventory/purchases?page=1&page_size=50', { silent: true }),
      apiJson<{ items: ExceptionItem[] }>(`${API}/inbound-exceptions`, { silent: true }),
    ])
    grns.value = grnData.items || []
    materials.value = materialData.items || []
    warehouses.value = warehouseData.items || []
    locations.value = locationData.items || []
    orders.value = orderData.items || []
    exceptions.value = excData.items || []
    if (!grnForm.value.purchase_order_id && orders.value.length) grnForm.value.purchase_order_id = orders.value[0].id
    if (!grnForm.value.warehouse_id && warehouses.value.length) grnForm.value.warehouse_id = warehouses.value[0].id
    if (!scanForm.value.client_op_id) resetForms()
    return grnData
  }, { isEmpty: data => !data?.items?.length })
}

async function createGRN() {
  const data = await submitJson(`${API}/grns`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(grnForm.value),
    successMessage: '入库单已创建',
  })
  if (isQueuedResult(data) || !data) return
  await fetchAll()
}

async function openDetail(grn: GRN) {
  detail.value = await apiJson<GRN>(`${API}/grns/${grn.id}`, { silent: true })
  showDetail.value = true
}

async function scan() {
  const current = detail.value || grns.value[0]
  if (!current) {
    showToast('请先创建或选择入库单')
    return
  }
  const data = await submitJson<{ duplicate?: boolean; exception?: string }>(`${API}/grns/${current.id}/scan`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(scanForm.value),
  })
  if (isQueuedResult(data) || !data) return
  showToast(data.duplicate ? '重复操作已忽略' : data.exception ? `已记录，异常：${data.exception}` : '扫码成功')
  scanForm.value.payload = ''
  scanForm.value.client_op_id = newOpId()
  await openDetail(current)
  await fetchAll()
}

async function manualInbound() {
  const current = detail.value || grns.value[0]
  if (!current) {
    showToast('请先创建或选择入库单')
    return
  }
  const data = await submitJson(`${API}/grns/${current.id}/manual`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(manualForm.value),
    successMessage: '无码物料已录入',
  })
  if (isQueuedResult(data) || !data) return
  manualForm.value.client_op_id = newOpId()
  manualForm.value.lot_no = ''
  await openDetail(current)
  await fetchAll()
}

async function postGRN() {
  const current = detail.value || grns.value[0]
  if (!current) return
  if (!await confirmDanger({ level: 'medium', title: '确认过账', message: `入库单 ${current.code} 过账后将生成库存批次，确认执行？` })) return
  const data = await submitJson(`${API}/grns/${current.id}/post`, { method: 'POST', successMessage: '入库已过账' })
  if (isQueuedResult(data) || !data) return
  await openDetail(current)
  await fetchAll()
}

async function handleException(item: ExceptionItem, status: string) {
  const data = await submitJson(`${API}/inbound-exceptions/${item.id}/handle`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ status, note: '工作台处理' }),
    successMessage: '异常已处理',
  })
  if (isQueuedResult(data) || !data) return
  await fetchAll()
}

function stopCamera() {
  if (detectTimer) window.clearTimeout(detectTimer)
  detectTimer = 0
  if (cameraStream) {
    cameraStream.getTracks().forEach(track => track.stop())
    cameraStream = null
  }
}

async function startCamera() {
  if (!cameraSupported.value) {
    showToast('当前浏览器不支持摄像头识别，请使用扫码枪或手工输入')
    return
  }
  try {
    const detector = new BarcodeDetectorCtor({ formats: ['code_39', 'code_128', 'qr_code'] })
    cameraStream = await navigator.mediaDevices.getUserMedia({ video: { facingMode: 'environment' } })
    if (!videoRef.value) return
    videoRef.value.srcObject = cameraStream
    await videoRef.value.play()
    const detect = async () => {
      if (!videoRef.value || !cameraStream) return
      const codes = await detector.detect(videoRef.value)
      if (codes.length) {
        scanForm.value.payload = codes[0].rawValue
        stopCamera()
        showToast('识别成功')
        return
      }
      detectTimer = window.setTimeout(detect, 300)
    }
    await detect()
  } catch {
    stopCamera()
    showToast('摄像头不可用，请使用扫码枪或手工输入')
  }
}

onMounted(async () => {
  resetForms()
  await fetchAll()
})
onUnmounted(stopCamera)
</script>

<template>
  <div class="page">
    <van-nav-bar title="扫码入库" fixed placeholder />
    <AppState :state="pageState" :error="pageError" empty-text="暂无入库单" @retry="fetchAll">
    <video v-show="cameraSupported" ref="videoRef" class="preview" playsinline muted></video>

    <h4>创建入库单</h4>
    <div class="inline">
      <select v-model.number="grnForm.purchase_order_id" class="select">
        <option v-for="item in orders" :key="item.id" :value="item.id">{{ item.code }} · {{ item.supplier_name }}</option>
      </select>
      <select v-model.number="grnForm.warehouse_id" class="select">
        <option v-for="item in warehouses" :key="item.id" :value="item.id">{{ item.name }}</option>
      </select>
      <van-button size="mini" type="primary" @click="createGRN">创建</van-button>
    </div>

    <h4>入库单</h4>
    <div v-if="isPC" class="pc-table-wrap">
      <table class="pc-table">
        <thead>
          <tr>
            <th style="width:18%">入库单号</th>
            <th>仓库</th>
            <th style="width:110px" class="pc-num">明细数</th>
            <th style="width:110px" class="pc-num">异常数</th>
            <th style="width:110px">状态</th>
            <th style="width:80px">操作</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="item in grns" :key="item.id">
            <td class="ellipsis">{{ item.code }}</td>
            <td class="ellipsis">{{ item.warehouse_name }}</td>
            <td class="pc-num">{{ item.items.length }}</td>
            <td class="pc-num">{{ item.exceptions.length }}</td>
            <td><van-tag :type="statusType(item.status)">{{ item.status }}</van-tag></td>
            <td><van-button size="mini" type="primary" plain @click="openDetail(item)">详情</van-button></td>
          </tr>
          <tr v-if="grns.length === 0"><td colspan="6" class="pc-empty">暂无入库单</td></tr>
        </tbody>
      </table>
    </div>
    <div v-else>
      <van-cell
        v-for="item in grns"
        :key="item.id"
        :title="`${item.code} · ${item.warehouse_name}`"
        :label="`明细 ${item.items.length} 项 · 异常 ${item.exceptions.length} 条`"
        is-link
        @click="openDetail(item)"
      >
        <template #value>
          <van-tag :type="statusType(item.status)">{{ item.status }}</van-tag>
        </template>
      </van-cell>
    </div>

    <h4>扫码录入</h4>
    <van-field v-model="scanForm.payload" label="扫码内容" placeholder="RM000001" />
    <div class="inline">
      <input v-model.number="scanForm.qty" class="input" type="number" min="1" placeholder="数量" />
      <select v-model="scanForm.location_code" class="select">
        <option value="">未指定库位</option>
        <option v-for="item in locations" :key="item.id" :value="item.code">{{ item.code }}</option>
      </select>
    </div>
    <p class="hint">操作 ID：{{ scanForm.client_op_id }}（离线重放时用于去重）</p>
    <div class="actions">
      <van-button size="small" type="primary" @click="scan">提交扫码</van-button>
      <van-button size="small" @click="startCamera">摄像头识别</van-button>
    </div>

    <h4>无码兜底录入</h4>
    <select v-model.number="manualForm.material_id" class="select">
      <option v-for="item in materials" :key="item.id" :value="item.id">{{ item.code }} {{ item.name }}</option>
    </select>
    <div class="inline">
      <input v-model.number="manualForm.qty" class="input" type="number" min="1" placeholder="数量" />
      <input v-model="manualForm.lot_no" class="input" placeholder="批次号" />
    </div>
    <van-button size="small" @click="manualInbound">录入</van-button>

    <h4>入库异常</h4>
    <div v-if="isPC" class="pc-table-wrap">
      <table class="pc-table">
        <thead>
          <tr>
            <th style="width:16%">异常类型</th>
            <th style="width:100px" class="pc-num">数量</th>
            <th>原因</th>
            <th style="width:100px">状态</th>
            <th style="width:140px">操作</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="item in exceptions" :key="item.id">
            <td class="ellipsis">{{ item.exception_type }}</td>
            <td class="pc-num">{{ item.qty }}</td>
            <td class="ellipsis">{{ item.reason }}</td>
            <td>{{ item.status }}</td>
            <td>
              <div v-if="item.status === '待处理'" class="actions">
                <van-button size="mini" type="primary" @click="handleException(item, '已处理')">已处理</van-button>
                <van-button size="mini" @click="handleException(item, '已忽略')">忽略</van-button>
              </div>
            </td>
          </tr>
          <tr v-if="exceptions.length === 0"><td colspan="5" class="pc-empty">暂无入库异常</td></tr>
        </tbody>
      </table>
    </div>
    <div v-else>
      <div v-for="item in exceptions" :key="item.id" class="card">
        <p>{{ item.exception_type }} · 数量 {{ item.qty }} · {{ item.status }}</p>
        <p class="hint">{{ item.reason }}</p>
        <div v-if="item.status === '待处理'" class="actions">
          <van-button size="mini" type="primary" @click="handleException(item, '已处理')">已处理</van-button>
          <van-button size="mini" @click="handleException(item, '已忽略')">忽略</van-button>
        </div>
      </div>
    </div>

    </AppState>

    <van-popup v-model:show="showDetail" position="bottom" round style="height: 80%">
      <div v-if="detail" class="form">
        <h3>{{ detail.code }} · {{ detail.status }}</h3>
        <div v-if="isPC" class="pc-table-wrap">
          <table class="pc-table">
            <thead>
              <tr>
                <th>物料</th>
                <th style="width:110px" class="pc-num">已收</th>
                <th style="width:110px" class="pc-num">计划</th>
                <th style="width:110px">状态</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="item in detail.items" :key="item.id">
                <td class="ellipsis">{{ item.material_name }}</td>
                <td class="pc-num">{{ item.received_qty }}</td>
                <td class="pc-num">{{ item.planned_qty }}</td>
                <td>{{ item.status }}</td>
              </tr>
              <tr v-if="detail.items.length === 0"><td colspan="4" class="pc-empty">暂无入库明细</td></tr>
            </tbody>
          </table>
        </div>
        <div v-else>
          <van-cell
            v-for="item in detail.items"
            :key="item.id"
            :title="item.material_name"
            :value="`${item.received_qty}/${item.planned_qty}`"
            :label="item.status"
          />
        </div>
        <van-button v-if="detail.status !== '已过账'" size="small" type="primary" @click="postGRN">审核过账</van-button>
      </div>
    </van-popup>
  </div>
</template>

<style scoped>
.page { padding: 12px 12px 40px; }
.preview { width: 100%; height: 200px; background: #000; margin: 8px 0; }
.inline { display: flex; gap: 6px; align-items: center; margin: 8px 0; }
.select { flex: 1; min-width: 0; padding: 8px; border: 1px solid #dcdee0; border-radius: 4px; }
.input { flex: 1; min-width: 0; padding: 8px; border: 1px solid #dcdee0; border-radius: 4px; }
.actions { display: flex; gap: 8px; margin: 8px 0; }
.card { background: #fff; padding: 10px; border-radius: 6px; margin: 8px 0; }
.form { padding: 16px; }
.hint { color: #969799; font-size: 12px; word-break: break-all; }
.pc-empty { text-align: center; color: #969799; padding: 24px 0; }
</style>
