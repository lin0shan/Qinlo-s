"""运行日志模块（核心）

前端仅暴露操作日志（operations.log），
系统日志和错误日志仅后端文件。
"""

from app.module_registry import register_module


@register_module
class LoggerModule:
    name = "logger"
    display_name = "运行日志"
    description = "操作日志查看、筛选、搜索、导出"
    models = []
    routers = ["logger_router"]
    frontend_routes = [
        {"path": "/logger", "component": "LoggerView"},
    ]
    feature_flag = ""
    depends_on = []
    is_core = True
