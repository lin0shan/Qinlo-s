<script setup lang="ts">
import { computed } from 'vue'

/**
 * 线性状态进度条（P1 状态可视化）
 * 展示状态机当前所处阶段：已完成为绿色、当前为蓝色、后续为灰色。
 */
const props = defineProps<{
  steps: string[]
  current?: string
  currentIndex?: number
}>()

const activeIndex = computed(() => {
  if (typeof props.currentIndex === 'number') return props.currentIndex
  return props.steps.findIndex(s => s === props.current)
})
const percent = computed(() => {
  if (activeIndex.value < 0) return 0
  return Math.round(((activeIndex.value + 1) / props.steps.length) * 100)
})
</script>

<template>
  <div v-if="steps.length > 0" class="status-progress">
    <div class="progress-track">
      <div class="progress-fill" :style="{ width: `${percent}%` }" />
    </div>
    <div class="progress-steps">
      <span
        v-for="(step, idx) in steps"
        :key="idx"
        class="progress-step"
        :class="{ done: idx < activeIndex, active: idx === activeIndex }"
      >
        {{ step }}
      </span>
    </div>
  </div>
</template>

<style scoped>
.status-progress { padding: 4px 0 10px; }
.progress-track { height: 4px; background: var(--color-border); border-radius: 2px; overflow: hidden; }
.progress-fill { height: 100%; background: var(--color-primary); transition: width 0.25s; }
.progress-steps { display: flex; justify-content: space-between; gap: 4px; margin-top: 6px; }
.progress-step { font-size: var(--font-xs); color: var(--color-text-3); white-space: nowrap; }
.progress-step.done { color: var(--color-success); }
.progress-step.active { color: var(--color-primary); font-weight: 600; }
</style>
