"""采购请购与订单协同模块。

阶段 2 基础设施模块，始终注册；复用物料、供应商、采购单、审批与供应商令牌服务。
"""
from app.module_registry import register_module


@register_module
class ProcurementModule:
    name = "procurement"
    display_name = "采购请购与订单协同"
    description = "请购审批、采购计划、订单状态机、供应商令牌协同与交期统计"
    routers = [
        "purchase_requests",
        "purchase_plans",
        "orders",
        "supplier_order",
        "stats",
    ]
    is_core = True
