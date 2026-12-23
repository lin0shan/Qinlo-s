"""会员系统模块（可选）

会员建档、积分管理、消费记录、消费排行。
"""

from app.module_registry import register_module


@register_module
class MemberModule:
    name = "member"
    display_name = "会员系统"
    description = "会员建档、积分管理、消费记录、消费排行"
    models = ["Member", "MemberPointsLog"]
    routers = ["member_router"]
    frontend_routes = [
        {"path": "/members", "component": "MembersView"},
        {"path": "/members/detail", "component": "MemberDetailView"},
    ]
    feature_flag = "ENABLE_MEMBER_MODULE"
    depends_on = ["inventory"]
    is_core = False
