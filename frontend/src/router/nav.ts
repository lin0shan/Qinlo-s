import type { RouteRecordRaw } from 'vue-router'

/** PC 侧边栏分组顺序与组图标（手风琴：默认只展开当前路由所在组） */
export const GROUP_META: Array<{ name: string; icon: string }> = [
  { name: '进销存与看板', icon: 'home-o' },
  { name: '采购协同', icon: 'cart-o' },
  { name: '仓储协同', icon: 'cluster-o' },
  { name: '对账结算', icon: 'balance-o' },
  { name: '组织与审批', icon: 'passed' },
  { name: '系统管理', icon: 'shield-o' },
]

export interface NavItem {
  name: string
  label: string
  icon: string
  group: string
  mobileTab: boolean
}

/** 移动端底部 TabBar 固定顺序（其余入口收敛到「更多」页） */
export const MOBILE_TAB_ORDER = ['Home', 'PurchaseRequests', 'ScanInbound', 'ApprovalInstances']

export interface NavGroup {
  name: string
  icon: string
  items: NavItem[]
}

/** 从路由表生成导航项（消除与 router/index.ts 的重复维护） */
export function buildNavItems(routes: readonly RouteRecordRaw[]): NavItem[] {
  return routes
    .filter(r => r.meta?.tab && r.name)
    .map(r => ({
      name: r.name as string,
      label: r.meta?.title as string,
      icon: r.meta?.icon as string,
      group: r.meta?.group as string,
      mobileTab: !!r.meta?.mobileTab,
    }))
}

/** 按固定分组顺序组装导航组，未标注分组的路由不进入侧边栏 */
export function buildNavGroups(items: NavItem[]): NavGroup[] {
  return GROUP_META
    .map(g => ({ ...g, items: items.filter(i => i.group === g.name) }))
    .filter(g => g.items.length > 0)
}
