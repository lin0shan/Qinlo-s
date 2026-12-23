"""备份恢复模块（核心）

手动备份、定时备份、按需恢复、备份保留策略、可选加密。
"""

from app.module_registry import register_module


@register_module
class BackupModule:
    name = "backup"
    display_name = "备份恢复"
    description = "手动备份、定时备份、按需恢复、备份保留策略、可选AES加密"
    models = ["BackupRecord"]
    routers = ["backup_router"]
    frontend_routes = [
        {"path": "/backup", "component": "BackupView"},
    ]
    feature_flag = ""
    depends_on = []
    is_core = True
