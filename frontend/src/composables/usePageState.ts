/**
 * 页面加载/空态/错误统一状态管理
 *
 * 供 AppState.vue 使用，减少各视图重复手写 loading / error / empty 判断。
 */
import { ref } from 'vue'

export type PageLoadState = 'idle' | 'loading' | 'ready' | 'empty' | 'error'

export function usePageState() {
  const state = ref<PageLoadState>('idle')
  const error = ref('')

  async function run<T>(
    loader: () => Promise<T>,
    options: { isEmpty?: (data: T) => boolean } = {},
  ): Promise<T | null> {
    state.value = 'loading'
    error.value = ''
    try {
      const data = await loader()
      state.value = options.isEmpty?.(data) ? 'empty' : 'ready'
      return data
    } catch (e) {
      error.value = (e as Error)?.message || '加载失败'
      state.value = 'error'
      return null
    }
  }

  function setEmpty(message = '') {
    state.value = 'empty'
    error.value = message
  }

  return { state, error, run, setEmpty }
}
