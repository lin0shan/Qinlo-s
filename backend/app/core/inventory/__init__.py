"""进销存模块（核心）

管库存、对发票、控成本、批次管理。
"""

from app.module_registry import register_module


@register_module
class InventoryModule:
    name = "inventory"
    display_name = "进销存"
    description = "材料管理、采购入库、批次管理、发票核对、成本控制"
    models = ["Material", "InventoryBatch", "InventoryLog", "Supplier",
              "PurchaseOrder", "PurchaseItem", "Invoice"]
    routers = ["materials", "purchases", "invoices", "inventory_logs", "suppliers", "cost"]
    frontend_routes = [
        {"path": "/inventory/materials", "component": "MaterialsView"},
        {"path": "/inventory/purchases", "component": "PurchasesView"},
        {"path": "/inventory/invoices", "component": "InvoicesView"},
        {"path": "/inventory/logs", "component": "InventoryLogsView"},
        {"path": "/inventory/cost-report", "component": "CostReportView"},
    ]
    feature_flag = ""
    depends_on = []
    is_core = True
