/**
 * 审批实例筛选（P1 审批闭环）
 *
 * 统一提供「待我审批 / 我发起的 / 全部」范围、单据类型与关键词过滤，
 * 供审批工作台与首页待审批区复用。
 */
import { computed, ref } from 'vue'

export interface ApprovalStep {
  id: number; step_no: number; approver_id: number | null; approver_source: string
  status: string; comment: string; acted_at: string | null
}
export interface ApprovalDoc {
  id: number; doc_type: string; doc_id: number; status: string; current_step: number
  applicant_id: number; org_id: number | null; amount: number
  created_at: string | null; finished_at: string | null; steps: ApprovalStep[]
}
export interface ApprovalUser {
  id: number; username: string; display_name: string; role: string
}

export type ApprovalScope = 'mine' | 'applicant' | 'all'

export function docTypeName(type: string): string {
  return { purchase_request: '采购请购单', payment_request: '付款申请单' }[type] || type
}

export function currentApproverId(inst: ApprovalDoc): number | null {
  return inst.steps.find(s => s.step_no === inst.current_step && s.status === '待审批')?.approver_id ?? null
}

export function canActOn(inst: ApprovalDoc, userId: number | null): boolean {
  return userId !== null && currentApproverId(inst) === userId
}

export function useApprovalFilter(
  instances: import('vue').Ref<ApprovalDoc[]>,
  users: import('vue').Ref<ApprovalUser[]>,
  currentUserId: import('vue').Ref<number | null>,
  options: { defaultScope?: ApprovalScope } = {},
) {
  const scope = ref<ApprovalScope>(options.defaultScope ?? 'mine')
  const docType = ref('')
  const keyword = ref('')

  function userName(id: number | null) {
    return users.value.find(u => u.id === id)?.display_name || (id ? `ID${id}` : '—')
  }

  /** 各范围计数（在单据类型与关键词筛选后统计，便于与列表一致） */
  const counts = computed(() => {
    const kw = keyword.value.trim().toLowerCase()
    const base = instances.value.filter(inst => {
      if (docType.value && inst.doc_type !== docType.value) return false
      if (!kw) return true
      return (
        docTypeName(inst.doc_type).toLowerCase().includes(kw)
        || String(inst.doc_id).includes(kw)
        || userName(inst.applicant_id).toLowerCase().includes(kw)
      )
    })
    return {
      mine: base.filter(i => canActOn(i, currentUserId.value)).length,
      applicant: base.filter(i => i.applicant_id === currentUserId.value).length,
      all: base.length,
    }
  })

  const filtered = computed(() => {
    const inScope = instances.value.filter(inst => {
      if (scope.value === 'mine') return canActOn(inst, currentUserId.value)
      if (scope.value === 'applicant') return inst.applicant_id === currentUserId.value
      return true
    })
    const kw = keyword.value.trim().toLowerCase()
    return inScope.filter(inst => {
      if (docType.value && inst.doc_type !== docType.value) return false
      if (!kw) return true
      return (
        docTypeName(inst.doc_type).toLowerCase().includes(kw)
        || String(inst.doc_id).includes(kw)
        || userName(inst.applicant_id).toLowerCase().includes(kw)
      )
    })
  })

  return { scope, docType, keyword, counts, filtered, userName }
}
