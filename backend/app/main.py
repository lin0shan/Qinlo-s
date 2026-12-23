"""FastAPI 应用入口

使用 create_app() 工厂函数创建应用实例，
lifespan 管理启动/关闭生命周期，
CORS 和路由注册从配置读取。
模块路由通过 module_registry 两阶段注册机制管理。
"""

import logging
import shutil
import sys
import time
import traceback
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.config import APP_ROOT, BASE_DIR, settings
from app.database import SessionLocal, init_db
from app.logging import get_logger, init_logging
from app.middleware.auth import AuthMiddleware
from app.middleware.logging import LoggingMiddleware
from app.module_registry import register_modules

# 应用启动时间戳，用于健康检查计算运行时长
_start_time: float = 0.0


def _get_frontend_dist() -> Path:
    """获取前端构建目录（兼容 PyInstaller 打包）"""
    if getattr(sys, 'frozen', False):
        return (APP_ROOT / "frontend" / "dist").resolve()
    else:
        return (BASE_DIR / ".." / "frontend" / "dist").resolve()


@asynccontextmanager
async def lifespan(app: FastAPI):
    """应用生命周期管理：启动时初始化，关闭时清理"""
    global _start_time
    _start_time = time.time()
    err_log = logging.getLogger("errors")
    logger = get_logger("app")

    try:
        init_logging()
        init_db()
        # 两阶段模块注册：收集 -> 校验 -> 注册路由
        register_modules(app)
        # auth 模块启用时确保默认管理员存在（密码仅在首次创建时打印）
        if "auth" in settings.enabled_modules_list:
            from app.modules.auth.services.user_service import ensure_admin_user
            with SessionLocal() as db:
                ensure_admin_user(db)
        if settings.DEPLOY_MODE == "local" and settings.LOCAL_TOKEN:
            print(f"\n  [本地令牌] {settings.LOCAL_TOKEN}\n")
        logger.info("app_started", deploy_mode=settings.DEPLOY_MODE)
    except Exception:
        err_log.error("启动初始化失败", exc_info=True, extra={"traceback": traceback.format_exc()})
        raise

    yield

    # 关闭时清理
    logger.info("app_shutdown")


def create_app() -> FastAPI:
    """创建 FastAPI 应用实例"""
    app = FastAPI(
        title="Qinlo-s",
        description="面向小微制造企业的采购供应链协同系统",
        version="1.0.0",
        docs_url="/docs",
        lifespan=lifespan,
    )

    frontend_dist = _get_frontend_dist()
    is_production = frontend_dist.exists() and frontend_dist.is_dir()

    # CORS：从 settings 读取，生产模式前后端同端口无需跨域
    if not is_production and settings.cors_origins_list:
        app.add_middleware(
            CORSMiddleware,
            allow_origins=settings.cors_origins_list,
            allow_methods=["*"],
            allow_headers=["*"],
        )

    # 自定义中间件
    app.add_middleware(LoggingMiddleware)
    app.add_middleware(AuthMiddleware)

    # 静态文件（上传图片）
    settings.UPLOADS_DIR.mkdir(parents=True, exist_ok=True)
    app.mount("/uploads", StaticFiles(directory=str(settings.UPLOADS_DIR)), name="uploads")

    # 生产模式：托管前端构建产物
    if is_production:
        app.mount("/assets", StaticFiles(directory=str(frontend_dist / "assets")), name="assets")
        index_html = frontend_dist / "index.html"
        if index_html.exists():
            @app.get("/")
            async def serve_frontend():
                return FileResponse(str(index_html))

    # 系统设置（只读快照 + 热更新项）
    @app.get("/api/v1/settings")
    def get_settings():
        return {
            "deploy_mode": settings.DEPLOY_MODE,
            "enabled_modules": settings.enabled_modules_list,
            "industry": settings.INDUSTRY,
            "auth_mode": settings.AUTH_MODE,
            "backup_retention": settings.BACKUP_RETENTION,
            "backup_password_set": bool(settings.BACKUP_PASSWORD),
            "log_level": logging.getLogger().getEffectiveLevel(),
        }

    @app.put("/api/v1/settings")
    def update_settings(payload: dict):
        """热更新备份保留份数与日志级别；模块开关等需冷重启，返回提示。"""
        from app.logging import set_log_level
        updated = []
        if "backup_retention" in payload:
            value = int(payload["backup_retention"])
            if value < 1:
                raise ValueError("备份保留份数必须大于 0")
            settings.BACKUP_RETENTION = value
            updated.append("backup_retention")
        if "backup_password" in payload:
            settings.BACKUP_PASSWORD = str(payload["backup_password"])
            updated.append("backup_password")
        if "log_level" in payload:
            set_log_level(str(payload["log_level"]))
            updated.append("log_level")
        cold_restart_keys = [k for k in payload if k in ("enabled_modules", "industry", "auth_mode")]
        return {
            "updated": updated,
            "need_restart": cold_restart_keys,
        }

    # 健康检查（含磁盘告警）
    @app.get("/api/v1/health")
    def health_check():
        uptime_hours = round((time.time() - _start_time) / 3600, 2) if _start_time else 0
        disk_usage = shutil.disk_usage(str(APP_ROOT))
        disk_free_gb = round(disk_usage.free / (1024 ** 3), 2)
        # 可用空间 < 1GB 时告警
        disk_warning = disk_usage.free < 1 * 1024 ** 3
        return {
            "status": "ok",
            "version": "1.0.0",
            "deploy_mode": settings.DEPLOY_MODE,
            "uptime_hours": uptime_hours,
            "disk_free_gb": disk_free_gb,
            "disk_warning": disk_warning,
            "enabled_modules": settings.enabled_modules_list,
        }

    return app


app = create_app()
