"""任务看板模块（核心）

工单管理、步骤流转、完工照片、看板视图、导出对账。
"""

from app.module_registry import register_module


@register_module
class KanbanModule:
    name = "kanban"
    display_name = "任务看板"
    description = "工单管理、步骤流转、完工照片、看板视图、导出对账"
    models = ["WorkOrder", "TaskStep", "TaskPhoto"]
    routers = ["work_orders", "task_steps", "task_photos", "board", "stats"]
    frontend_routes = [
        {"path": "/kanban/board", "component": "ProcessBoardView"},
        {"path": "/kanban/work-order", "component": "WorkOrderDetailView"},
        {"path": "/kanban/photos", "component": "TaskPhotosView"},
    ]
    feature_flag = ""
    depends_on = []
    is_core = True
