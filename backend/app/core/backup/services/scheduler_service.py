"""定时备份调度服务

使用 APScheduler 按间隔自动执行备份。
"""

from apscheduler.schedulers.background import BackgroundScheduler
from sqlalchemy.orm import Session

from app.core.backup.services import backup_service
from app.database import SessionLocal
from app.logging import get_logger

logger = get_logger("app")

_scheduler: BackgroundScheduler | None = None


def _do_auto_backup():
    """执行自动备份"""
    db: Session = SessionLocal()
    try:
        record = backup_service.create_backup(db, backup_type="auto")
        backup_service.apply_retention_policy(db)
        logger.info("auto_backup_done", file_name=record.file_name)
    except Exception as e:
        logger.error("auto_backup_failed", error=str(e))
    finally:
        db.close()


def start_scheduler(interval_hours: int = 24):
    """启动定时备份调度器

    Args:
        interval_hours: 备份间隔（小时）
    """
    global _scheduler
    if _scheduler and _scheduler.running:
        return

    _scheduler = BackgroundScheduler()
    _scheduler.add_job(_do_auto_backup, "interval", hours=interval_hours, id="auto_backup")
    _scheduler.start()
    logger.info("backup_scheduler_started", interval_hours=interval_hours)


def stop_scheduler():
    """停止定时备份调度器"""
    global _scheduler
    if _scheduler and _scheduler.running:
        _scheduler.shutdown()
        logger.info("backup_scheduler_stopped")


def update_schedule(interval_hours: int):
    """更新备份计划"""
    global _scheduler
    if not _scheduler or not _scheduler.running:
        start_scheduler(interval_hours)
        return

    _scheduler.remove_job("auto_backup")
    _scheduler.add_job(_do_auto_backup, "interval", hours=interval_hours, id="auto_backup")
    logger.info("backup_schedule_updated", interval_hours=interval_hours)
