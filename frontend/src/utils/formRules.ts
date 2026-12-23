/**
 * 表单校验规则与首个错误聚焦（P2 底座）
 *
 * 统一关键表单的必填、数值与手机号校验，并在 Vant @failed 时自动滚动聚焦首个错误字段。
 */

export interface FormRule {
  required?: boolean
  message?: string
  pattern?: RegExp
  validator?: (value: unknown) => boolean | string
  trigger?: 'onChange' | 'onBlur' | 'onSubmit'
}

export type FormRuleMap = Record<string, FormRule[]>

export interface FormFailedInfo {
  errors: Array<{ name: string; message: string }>
  name?: string
}

/** 必填规则 */
export function requiredRule(message: string, trigger: 'onChange' | 'onBlur' = 'onChange'): FormRule {
  return { required: true, message, trigger }
}

/** 数值校验规则：空值交由必填规则处理 */
export function numberRule(
  message: string,
  options: { min?: number; max?: number; integer?: boolean } = {},
): FormRule {
  return {
    validator: (value) => {
      const text = String(value ?? '').trim()
      if (!text) return true
      if (options.integer && !/^-?\d+$/.test(text)) return false
      if (!options.integer && !/^-?\d+(\.\d+)?$/.test(text)) return false
      const num = Number(text)
      if (options.min !== undefined && num < options.min) return false
      if (options.max !== undefined && num > options.max) return false
      return true
    },
    message,
    trigger: 'onChange',
  }
}

/** 手机号校验规则 */
export const phoneRule: FormRule = {
  pattern: /^1[3-9]\d{9}$/,
  message: '请输入正确的 11 位手机号',
  trigger: 'onBlur',
}

/** 滚动聚焦首个校验失败字段 */
export function focusFirstError(
  formRef: { value?: { scrollToField?: (name: string) => void } | null },
  failed: FormFailedInfo,
) {
  const first = failed.errors?.[0]?.name || failed.name
  if (first) formRef.value?.scrollToField?.(first)
}
