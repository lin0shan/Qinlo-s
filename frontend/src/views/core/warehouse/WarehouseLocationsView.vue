<script setup lang="ts">
import { apiJson, isQueuedResult, submitJson } from '../../../utils/request'
import { usePageState } from '../../../composables/usePageState'
import { confirmDanger } from '../../../composables/useDangerAction'
import { useLayout } from '../../../composables/useLayout'
import { onMounted, ref } from 'vue'
import AppState from '../../../components/AppState.vue'

const { state: pageState, error: pageError, run: runPage } = usePageState()
const API = '/api/v1/warehouse'
const { isPC } = useLayout()

interface Warehouse { id: number; code: string; name: string; address: string }
interface Location { id: number; warehouse_id: number; code: string; capacity: number }

const warehouses = ref<Warehouse[]>([])
const locations = ref<Location[]>([])
const warehouseFilter = ref(0)
const showWarehouse = ref(false)
const showLocation = ref(false)
const warehouseForm = ref({ code: '', name: '', address: '' })
const locationForm = ref({ warehouse_id: 0, code: '', capacity: 0 })

async function fetchAll() {
  await runPage(async () => {
    const [warehouseData, locationData] = await Promise.all([
      apiJson<{ items: Warehouse[] }>(`${API}/warehouses`, { silent: true }),
      apiJson<{ items: Location[] }>(`${API}/locations`, { silent: true }),
    ])
    warehouses.value = warehouseData.items || []
    locations.value = locationData.items || []
    if (!locationForm.value.warehouse_id && warehouses.value.length) {
      locationForm.value.warehouse_id = warehouses.value[0].id
    }
    return warehouseData
  }, { isEmpty: data => !data?.items?.length })
}

async function saveWarehouse() {
  const data = await submitJson(`${API}/warehouses`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(warehouseForm.value),
    successMessage: '仓库已创建',
  })
  if (isQueuedResult(data) || !data) return
  showWarehouse.value = false
  warehouseForm.value = { code: '', name: '', address: '' }
  await fetchAll()
}

async function saveLocation() {
  const data = await submitJson(`${API}/locations`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(locationForm.value),
    successMessage: '库位已创建',
  })
  if (isQueuedResult(data) || !data) return
  showLocation.value = false
  locationForm.value = { warehouse_id: warehouses.value[0]?.id || 0, code: '', capacity: 0 }
  await fetchAll()
}

async function removeLocation(item: Location) {
  if (!await confirmDanger({ level: 'medium', title: '删除库位', message: `删除库位「${item.code}」？` })) return
  const data = await submitJson(`${API}/locations/${item.id}`, { method: 'DELETE', successMessage: '库位已删除' })
  if (isQueuedResult(data) || !data) return
  await fetchAll()
}

const filteredLocations = () => {
  if (!warehouseFilter.value) return locations.value
  return locations.value.filter(item => item.warehouse_id === warehouseFilter.value)
}

onMounted(fetchAll)
</script>

<template>
  <div class="page">
    <van-nav-bar title="仓库与库位" fixed placeholder />
    <AppState :state="pageState" :error="pageError" empty-text="暂无仓库" @retry="fetchAll">
    <div class="toolbar">
      <van-button size="small" @click="fetchAll">刷新</van-button>
      <van-button size="small" type="primary" @click="showWarehouse = true">新建仓库</van-button>
      <van-button size="small" @click="showLocation = true">新建库位</van-button>
    </div>

    <h4>仓库</h4>
    <div v-if="isPC" class="pc-table-wrap">
      <table class="pc-table">
        <thead>
          <tr>
            <th style="width:18%">编码</th>
            <th style="width:22%">名称</th>
            <th>地址</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="item in warehouses" :key="item.id">
            <td class="ellipsis">{{ item.code }}</td>
            <td class="ellipsis">{{ item.name }}</td>
            <td class="ellipsis">{{ item.address || '未填写地址' }}</td>
          </tr>
          <tr v-if="warehouses.length === 0"><td colspan="3" class="pc-empty">暂无仓库</td></tr>
        </tbody>
      </table>
    </div>
    <div v-else>
      <van-cell
        v-for="item in warehouses"
        :key="item.id"
        :title="`${item.code} · ${item.name}`"
        :label="item.address || '未填写地址'"
      />
    </div>

    <h4>库位</h4>
    <select v-model.number="warehouseFilter" class="select">
      <option :value="0">全部仓库</option>
      <option v-for="item in warehouses" :key="item.id" :value="item.id">{{ item.name }}</option>
    </select>
    <div v-if="isPC" class="pc-table-wrap">
      <table class="pc-table">
        <thead>
          <tr>
            <th style="width:22%">库位编码</th>
            <th>所属仓库</th>
            <th style="width:120px" class="pc-num">容量</th>
            <th style="width:80px">操作</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="item in filteredLocations()" :key="item.id">
            <td class="ellipsis">{{ item.code }}</td>
            <td class="ellipsis">{{ warehouses.find(w => w.id === item.warehouse_id)?.name || '' }}</td>
            <td class="pc-num">{{ item.capacity }}</td>
            <td><van-button size="mini" @click.stop="removeLocation(item)">删除</van-button></td>
          </tr>
          <tr v-if="filteredLocations().length === 0"><td colspan="4" class="pc-empty">暂无库位</td></tr>
        </tbody>
      </table>
    </div>
    <div v-else>
      <van-cell
        v-for="item in filteredLocations()"
        :key="item.id"
        :title="item.code"
        :label="`容量 ${item.capacity}`"
      >
        <template #value>
          <van-button size="mini" @click.stop="removeLocation(item)">删除</van-button>
        </template>
      </van-cell>
    </div>

    <van-popup v-model:show="showWarehouse" position="bottom" round>
      <div class="form">
        <h3>新建仓库</h3>
        <van-field v-model="warehouseForm.code" label="编码" placeholder="WH-01" />
        <van-field v-model="warehouseForm.name" label="名称" placeholder="原料仓" />
        <van-field v-model="warehouseForm.address" label="地址" placeholder="选填" />
        <van-button type="primary" block @click="saveWarehouse">保存</van-button>
      </div>
    </van-popup>

    <van-popup v-model:show="showLocation" position="bottom" round>
      <div class="form">
        <h3>新建库位</h3>
        <select v-model.number="locationForm.warehouse_id" class="select">
          <option v-for="item in warehouses" :key="item.id" :value="item.id">{{ item.name }}</option>
        </select>
        <van-field v-model="locationForm.code" label="编码" placeholder="A-01-01-01" />
        <van-field v-model.number="locationForm.capacity" label="容量" type="number" />
        <van-button type="primary" block @click="saveLocation">保存</van-button>
      </div>
    </van-popup>
    </AppState>
  </div>
</template>

<style scoped>
.page { padding: 12px; }
.toolbar { display: flex; gap: 8px; margin: 10px 0; }
.form { padding: 16px; }
.select { width: 100%; padding: 8px; margin: 8px 0; border: 1px solid #dcdee0; border-radius: 4px; }
.pc-empty { text-align: center; color: #969799; padding: 24px 0; }
</style>
