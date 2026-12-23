"""对账与结算（核心模块，系统三）

按月对账、供应商令牌确认、差异处理与锁定、付款申请与账期管理。
"""
from app.module_registry import register_module


@register_module
class SettlementModule:
    name = "settlement"
    display_name = "供应商对账与结算"
    description = "按月对账、令牌确认、差异处理与锁定、付款申请与账期管理"
    models = ["ReconciliationStatement", "ReconciliationItem", "PaymentRequest"]
    routers = ["statements", "payments"]
    frontend_routes = [
        {"path": "/settlement/statements", "component": "StatementsView"},
        {"path": "/settlement/payments", "component": "PaymentsView"},
    ]
    feature_flag = ""
    depends_on = []
    is_core = True
