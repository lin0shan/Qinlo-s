import type { RouteRecordRaw } from 'vue-router'

/**
 * 路由配置
 *
 * 核心模块路由在骨架阶段指向占位视图，后续 Phase 逐步替换为实际视图。
 * meta.tab = true 的路由出现在底部 TabBar / 侧边栏导航。
 * meta.icon 使用 Vant 图标名。
 */
const routes: RouteRecordRaw[] = [
  {
    path: '/',
    name: 'Home',
    component: () => import('../views/core/home/HomeView.vue'),
    meta: { title: '首页', icon: 'wap-home-o', group: '进销存与看板', tab: true, mobileTab: true },
  },
  // ── 进销存 ──
  {
    path: '/inventory',
    name: 'Inventory',
    component: () => import('../views/core/inventory/MaterialsView.vue'),
    meta: { title: '进销存', icon: 'home-o', group: '进销存与看板', tab: true },
  },
  {
    path: '/inventory/purchases',
    name: 'Purchases',
    component: () => import('../views/core/inventory/PurchasesView.vue'),
    meta: { title: '采购管理', icon: 'orders-o' },
  },
  {
    path: '/inventory/invoices',
    name: 'Invoices',
    component: () => import('../views/core/inventory/InvoicesView.vue'),
    meta: { title: '发票核对', icon: 'balance-o' },
  },
  {
    path: '/inventory/logs',
    name: 'InventoryLogs',
    component: () => import('../views/core/inventory/InventoryLogsView.vue'),
    meta: { title: '库存流水', icon: 'exchange' },
  },
  {
    path: '/inventory/cost-report',
    name: 'CostReport',
    component: () => import('../views/core/inventory/CostReportView.vue'),
    meta: { title: '成本看板', icon: 'chart-trending-o' },
  },
  // ── 任务看板 ──
  {
    path: '/kanban',
    name: 'Kanban',
    component: () => import('../views/core/kanban/ProcessBoardView.vue'),
    meta: { title: '任务看板', icon: 'todo-list-o', group: '进销存与看板', tab: true },
  },
  {
    path: '/kanban/work-order/:id',
    name: 'WorkOrderDetail',
    component: () => import('../views/core/kanban/WorkOrderDetailView.vue'),
    meta: { title: '工单详情', icon: 'description' },
  },
  // ── 采购请购与订单协同（系统一）──
  {
    path: '/procurement/requests',
    name: 'PurchaseRequests',
    component: () => import('../views/core/procurement/PurchaseRequestsView.vue'),
    meta: { title: '采购请购', icon: 'cart-o', group: '采购协同', tab: true, mobileTab: true },
  },
  {
    path: '/procurement/plans',
    name: 'PurchasePlans',
    component: () => import('../views/core/procurement/PurchasePlansView.vue'),
    meta: { title: '采购计划', icon: 'orders-o', group: '采购协同', tab: true },
  },
  {
    path: '/procurement/orders',
    name: 'OrderCollaboration',
    component: () => import('../views/core/procurement/OrderCollaborationView.vue'),
    meta: { title: '订单协同', icon: 'logistics' },
  },
  {
    path: '/procurement/stats',
    name: 'ProcurementStats',
    component: () => import('../views/core/procurement/ProcurementStatsView.vue'),
    meta: { title: '采购统计', icon: 'chart-trending-o' },
  },
  {
    path: '/supplier/order/:token',
    name: 'SupplierOrder',
    component: () => import('../views/core/procurement/SupplierOrderView.vue'),
    meta: { title: '供应商订单协同' },
  },
  // ── 扫码入库与库存预警（系统二）──
  {
    path: '/warehouse/locations',
    name: 'WarehouseLocations',
    component: () => import('../views/core/warehouse/WarehouseLocationsView.vue'),
    meta: { title: '仓库库位', icon: 'cluster-o', group: '仓储协同', tab: true },
  },
  {
    path: '/warehouse/barcodes',
    name: 'BarcodeLabels',
    component: () => import('../views/core/warehouse/BarcodeLabelsView.vue'),
    meta: { title: '条码标签', icon: 'records-o', group: '仓储协同', tab: true },
  },
  {
    path: '/warehouse/scan-inbound',
    name: 'ScanInbound',
    component: () => import('../views/core/warehouse/ScanInboundView.vue'),
    meta: { title: '扫码入库', icon: 'scan', group: '仓储协同', tab: true, mobileTab: true },
  },
  {
    path: '/warehouse/stock',
    name: 'StockQuery',
    component: () => import('../views/core/warehouse/StockQueryView.vue'),
    meta: { title: '库存盘点', icon: 'orders-o', group: '仓储协同', tab: true },
  },
  {
    path: '/warehouse/alerts',
    name: 'WarehouseAlerts',
    component: () => import('../views/core/warehouse/AlertsView.vue'),
    meta: { title: '库存预警', icon: 'warning-o', group: '仓储协同', tab: true },
  },
  {
    path: '/warehouse/reports',
    name: 'WarehouseReports',
    component: () => import('../views/core/warehouse/WarehouseReportsView.vue'),
    meta: { title: '库存报表', icon: 'chart-trending-o', group: '仓储协同', tab: true },
  },
  // ── 对账结算（系统三）──
  {
    path: '/settlement/statements',
    name: 'Statements',
    component: () => import('../views/core/settlement/StatementsView.vue'),
    meta: { title: '供应商对账', icon: 'balance-o', group: '对账结算', tab: true },
  },
  {
    path: '/settlement/payments',
    name: 'Payments',
    component: () => import('../views/core/settlement/PaymentsView.vue'),
    meta: { title: '对账结算', icon: 'gold-coin-o', group: '对账结算', tab: true },
  },
  // ── 组织与审批 ──
  {
    path: '/approval/organizations',
    name: 'Organizations',
    component: () => import('../views/core/approval/OrganizationsView.vue'),
    meta: { title: '组织架构', icon: 'cluster-o', group: '组织与审批', tab: true },
  },
  {
    path: '/approval/instances',
    name: 'ApprovalInstances',
    component: () => import('../views/core/approval/ApprovalInstancesView.vue'),
    meta: { title: '审批工作台', icon: 'passed', group: '组织与审批', tab: true, mobileTab: true },
  },
  // ── 运行日志 ──
  {
    path: '/logger',
    name: 'Logger',
    component: () => import('../views/core/logger/LoggerView.vue'),
    meta: { title: '运行日志', icon: 'records-o', group: '系统管理', tab: true },
  },
  // ── 备份恢复 ──
  {
    path: '/backup',
    name: 'Backup',
    component: () => import('../views/core/backup/BackupView.vue'),
    meta: { title: '备份恢复', icon: 'after-sale', group: '系统管理', tab: true },
  },
  // ── 会员系统 ──
  {
    path: '/members',
    name: 'Members',
    component: () => import('../views/modules/member/MembersView.vue'),
    meta: { title: '会员管理', icon: 'friends-o' },
  },
  {
    path: '/members/detail',
    name: 'MemberDetail',
    component: () => import('../views/modules/member/MemberDetailView.vue'),
    meta: { title: '会员详情', icon: 'user-o' },
  },
  // ── 报价分析 ──
  {
    path: '/quote/list',
    name: 'Quotes',
    component: () => import('../views/modules/quote/QuotesView.vue'),
    meta: { title: '报价管理', icon: 'gold-coin-o' },
  },
  {
    path: '/quote/bom',
    name: 'BomTemplates',
    component: () => import('../views/modules/quote/BomTemplatesView.vue'),
    meta: { title: 'BOM模板', icon: 'cluster-o' },
  },
  {
    path: '/quote/report',
    name: 'QuoteReport',
    component: () => import('../views/modules/quote/QuoteReportView.vue'),
    meta: { title: '报价分析', icon: 'chart-trending-o' },
  },
  // ── 合同管理 ──
  {
    path: '/contracts',
    name: 'Contracts',
    component: () => import('../views/modules/contract/ContractsView.vue'),
    meta: { title: '合同管理', icon: 'balance-o', group: '进销存与看板', tab: true },
  },
  // ── 移动端功能聚合页 ──
  {
    path: '/more',
    name: 'More',
    component: () => import('../views/core/home/MoreView.vue'),
    meta: { title: '更多', icon: 'apps-o' },
  },
  // ── 权限管理 ──
  {
    path: '/auth/login',
    name: 'Login',
    component: () => import('../views/modules/auth/LoginView.vue'),
    meta: { title: '登录', icon: 'manager-o' },
  },
  {
    path: '/auth/users',
    name: 'UserManagement',
    component: () => import('../views/modules/auth/UserManagementView.vue'),
    meta: { title: '用户管理', icon: 'friends-o', group: '系统管理', tab: true },
  },
]

export default routes