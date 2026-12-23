"""合同管理系统模块（可选）

合同 CRUD、附件上传、关联工单/报价单。
到期提醒功能一期留占位符，二期开发。
弱依赖 quote 模块：可独立启用，关联报价功能在 quote 未启用时隐藏。
"""

from app.module_registry import register_module


@register_module
class ContractModule:
    name = "contract"
    display_name = "合同管理"
    description = "合同CRUD、附件上传、关联工单/报价单、到期提醒（二期）"
    models = ["Contract"]
    routers = ["contract_router"]
    frontend_routes = [
        {"path": "/contracts", "component": "ContractsView"},
    ]
    feature_flag = "ENABLE_CONTRACT_MODULE"
    depends_on = []
    is_core = False
