"""组织与审批流（核心基础设施）

组织树 + 规则驱动的两级审批（部门负责人 → 总经理），
付款与请购共用一套审批引擎。
"""
from app.module_registry import register_module


@register_module
class ApprovalModule:
    name = "approval"
    display_name = "组织与审批"
    description = "组织管理、审批规则、审批实例与步骤流转"
    models = ["Organization", "ApprovalRule", "ApprovalInstance", "ApprovalStep"]
    routers = ["approval_router"]
    frontend_routes = [
        {"path": "/approval/organizations", "component": "OrganizationsView"},
        {"path": "/approval/instances", "component": "ApprovalInstancesView"},
    ]
    feature_flag = ""
    depends_on = []
    is_core = True
