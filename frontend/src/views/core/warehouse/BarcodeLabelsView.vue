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

interface Rule { id: number; code: string; prefix: string; length: number; check_digit: number; enabled: number }
interface Material { id: number; code: string; name: string }
interface Label { svg: string; barcode: string; material_code: string; material_name: string }

const rules = ref<Rule[]>([])
const materials = ref<Material[]>([])
const materialId = ref(0)
const label = ref<Label | null>(null)
const ruleForm = ref({ code: '', prefix: 'MAT', length: 8, check_digit: 0 })
const identifyPayload = ref('')
const identifyResult = ref<{ kind: string; value: string } | null>(null)

async function fetchAll() {
  await runPage(async () => {
    const [ruleData, materialData] = await Promise.all([
      apiJson<{ items: Rule[] }>(`${API}/barcode-rules`, { silent: true }),
      apiJson<{ items: Material[] }>('/api/v1/inventory/materials?page=1&page_size=100', { silent: true }),
    ])
    rules.value = ruleData.items || []
    materials.value = materialData.items || []
    if (!materialId.value && materials.value.length) materialId.value = materials.value[0].id
    return materialData
  }, { isEmpty: data => !data?.items?.length })
}

async function saveRule() {
  const data = await submitJson(`${API}/barcode-rules`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(ruleForm.value),
    successMessage: '规则已保存',
  })
  if (isQueuedResult(data) || !data) return
  await fetchAll()
}

async function build() {
  if (!materialId.value) return
  label.value = await apiJson<Label>(`${API}/barcodes/label/${materialId.value}`, { silent: true })
}

async function identify() {
  identifyResult.value = await apiJson<{ kind: string; value: string }>(
    `${API}/barcodes/identify?payload=${encodeURIComponent(identifyPayload.value)}`, { silent: true },
  )
}

function printLabel() {
  if (!label.value) return
  const win = window.open('', '_blank')
  if (!win) {
    showToast('请允许弹出窗口后打印')
    return
  }
  win.document.write(`<html><body>${label.value.svg}</body></html>`)
  win.document.close()
  win.print()
}

onMounted(fetchAll)
</script>

<template>
  <div class="page">
    <van-nav-bar title="条码与标签" fixed placeholder />
    <AppState :state="pageState" :error="pageError" empty-text="暂无物料与条码规则" @retry="fetchAll">
    <h4>条码规则</h4>
    <div v-if="isPC" class="pc-table-wrap">
      <table class="pc-table">
        <thead>
          <tr>
            <th style="width:20%">编码</th>
            <th style="width:16%">前缀</th>
            <th style="width:110px" class="pc-num">长度</th>
            <th style="width:110px" class="pc-num">校验位</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="rule in rules" :key="rule.id">
            <td class="ellipsis">{{ rule.code }}</td>
            <td>{{ rule.prefix || '无' }}</td>
            <td class="pc-num">{{ rule.length }}</td>
            <td class="pc-num">{{ rule.check_digit }}</td>
          </tr>
          <tr v-if="rules.length === 0"><td colspan="4" class="pc-empty">暂无条码规则</td></tr>
        </tbody>
      </table>
    </div>
    <div v-else>
      <van-cell v-for="rule in rules" :key="rule.id" :title="rule.code" :label="`前缀 ${rule.prefix || '无'} · 长度 ${rule.length} · 校验位 ${rule.check_digit}`" />
    </div>
    <div class="form">
      <van-field v-model="ruleForm.code" label="编码" placeholder="DEFAULT" />
      <van-field v-model="ruleForm.prefix" label="前缀" />
      <van-field v-model.number="ruleForm.length" label="长度" type="number" />
      <van-button size="small" type="primary" @click="saveRule">新增规则</van-button>
    </div>

    <h4>标签生成</h4>
    <p class="hint">标签内容只包含物料编码，不包含价格、数量与供应商信息。</p>
    <select v-model.number="materialId" class="select">
      <option v-for="item in materials" :key="item.id" :value="item.id">{{ item.code }} {{ item.name }}</option>
    </select>
    <van-button size="small" type="primary" @click="build">生成标签</van-button>
    <van-button v-if="label" size="small" @click="printLabel">打印</van-button>
    <div v-if="label" class="label-box" v-html="label.svg"></div>

    <h4>扫码识别测试</h4>
    <van-field v-model="identifyPayload" label="扫码内容" placeholder="RM000001 或 A-01-01-01" />
    <van-button size="small" @click="identify">识别</van-button>
    <p v-if="identifyResult" class="hint">识别结果：{{ identifyResult.kind }} · {{ identifyResult.value }}</p>
    </AppState>
  </div>
</template>

<style scoped>
.page { padding: 12px; }
.form { padding: 10px 0; }
.select { width: 100%; padding: 8px; margin: 8px 0; border: 1px solid #dcdee0; border-radius: 4px; }
.hint { color: #969799; font-size: 12px; }
.label-box { margin-top: 12px; padding: 8px; background: #fff; overflow-x: auto; }
.pc-empty { text-align: center; color: #969799; padding: 24px 0; }
</style>
