/**
 * 危险操作分级确认（P2 底座）
 *
 * - low：普通确认（如放款、状态流转）；
 * - medium：红色危险按钮确认（如删除单据、撤销令牌）；
 * - high：需输入确认词才能执行（如删除/恢复备份、清空数据）。
 */
import { showConfirmDialog, showDialog } from 'vant'

export type DangerLevel = 'low' | 'medium' | 'high'

export interface DangerOptions {
  level?: DangerLevel
  title: string
  message: string
  /** 高风险操作要求输入的确认词 */
  confirmText?: string
}

/** 弹出分级确认框，返回用户是否确认 */
export async function confirmDanger(options: DangerOptions): Promise<boolean> {
  const level = options.level ?? 'medium'

  if (level === 'high') {
    const word = options.confirmText || '确认'
    try {
      await showDialog({
        title: options.title,
        allowHtml: true,
        message: `${options.message}<div class="danger-confirm-hint">此操作不可恢复，请输入「${word}」确认：</div><input class="danger-confirm-input" type="text" placeholder="请输入 ${word}" autocomplete="off" />`,
        showCancelButton: true,
        confirmButtonText: '确认执行',
        confirmButtonColor: 'var(--color-danger)',
        closeOnClickOverlay: false,
        beforeClose: action => {
          if (action === 'cancel') return true
          const input = document.querySelector<HTMLInputElement>('.van-dialog .danger-confirm-input')
          return input?.value.trim() === word
        },
      })
      return true
    } catch {
      return false
    }
  }

  try {
    await showConfirmDialog({
      title: options.title,
      message: options.message,
      confirmButtonText: level === 'medium' ? '确认执行' : '确定',
      confirmButtonColor: level === 'medium' ? 'var(--color-danger)' : undefined,
    })
    return true
  } catch {
    return false
  }
}
