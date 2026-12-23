"""AI 数据链就绪（核心基础设施）

提供状态变更历史、催办记录与只读聚合查询。
MVP 阶段只留数据，不做智能决策。
"""
from app.module_registry import register_module


@register_module
class AiDataModule:
    name = "ai_data"
    display_name = "数据链就绪"
    description = "状态变更历史、催办记录、时间维度查询与报告数据出口"
    models = ["EntityStatusLog", "FollowUpRecord"]
    routers = ["data_chain_router"]
    frontend_routes = []
    feature_flag = ""
    depends_on = []
    is_core = True
