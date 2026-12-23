<script setup lang="ts">
import type { PageLoadState } from '../composables/usePageState'

/**
 * 统一页面状态占位：loading / error / empty / ready
 * ready 状态透传默认插槽，其余状态展示一致的骨架与重试入口。
 */
withDefaults(defineProps<{
  state: PageLoadState
  error?: string
  loadingText?: string
  emptyText?: string
}>(), {
  error: '',
  loadingText: '加载中…',
  emptyText: '暂无数据',
})

defineEmits<{ (e: 'retry'): void }>()
</script>

<template>
  <div v-if="state === 'loading'" class="app-state">
    <van-loading size="24" color="var(--color-primary)" vertical>{{ loadingText }}</van-loading>
  </div>
  <div v-else-if="state === 'error'" class="app-state app-state-error">
    <van-icon name="warning-o" size="28" />
    <div>{{ error || '加载失败' }}</div>
    <van-button size="small" type="primary" plain @click="$emit('retry')">重试</van-button>
  </div>
  <div v-else-if="state === 'empty'" class="app-state">
    <van-empty :description="emptyText" />
  </div>
  <slot v-else />
</template>
