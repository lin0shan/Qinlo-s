"""备份恢复 API"""

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.core.backup.services import backup_service, restore_service, scheduler_service
from app.database import get_db

router = APIRouter(prefix="/api/v1/backup", tags=["备份恢复"])


class BackupCreateRequest(BaseModel):
    password: str | None = None


class RestoreRequest(BaseModel):
    file_name: str
    password: str | None = None


class ScheduleRequest(BaseModel):
    interval_hours: int


@router.post("")
def create_backup(req: BackupCreateRequest, db: Session = Depends(get_db)):
    """手动备份"""
    try:
        record = backup_service.create_backup(db, password=req.password)
        backup_service.apply_retention_policy(db)
        return {"id": record.id, "file_name": record.file_name, "message": "备份成功"}
    except Exception as e:
        raise HTTPException(500, detail=str(e))


@router.get("")
def list_backups(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
):
    """备份列表"""
    items, total = backup_service.list_backups(db, page, page_size)
    return {
        "items": [
            {
                "id": r.id,
                "file_name": r.file_name,
                "file_size": r.file_size,
                "backup_type": r.backup_type,
                "encrypted": r.encrypted,
                "created_at": r.created_at.isoformat() if r.created_at else None,
            }
            for r in items
        ],
        "total": total,
        "page": page,
        "page_size": page_size,
    }


@router.delete("/{backup_id}")
def delete_backup(backup_id: int, db: Session = Depends(get_db)):
    """删除备份"""
    success = backup_service.delete_backup(db, backup_id)
    if not success:
        raise HTTPException(404, detail="备份不存在")
    return {"message": "删除成功"}


@router.post("/restore")
def restore_backup(req: RestoreRequest, db: Session = Depends(get_db)):
    """恢复备份"""
    try:
        result = restore_service.restore_backup(db, req.file_name, req.password)
        return result
    except FileNotFoundError as e:
        raise HTTPException(404, detail=str(e))
    except Exception as e:
        raise HTTPException(500, detail=str(e))


@router.post("/schedule")
def update_schedule(req: ScheduleRequest):
    """配置定时备份"""
    scheduler_service.update_schedule(req.interval_hours)
    return {"message": f"定时备份已设置为每 {req.interval_hours} 小时执行"}


@router.get("/schedule/status")
def get_schedule_status():
    """获取定时备份状态"""
    from app.core.backup.services.scheduler_service import _scheduler
    running = _scheduler and _scheduler.running
    return {"running": bool(running)}
