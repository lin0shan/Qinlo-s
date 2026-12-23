"""统计 API

总任务数/已完成数/进行中数/工时汇总
"""

from fastapi import APIRouter, Depends
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core.kanban.models.task_step import TaskStep
from app.core.kanban.models.work_order import WorkOrder
from app.database import get_db

router = APIRouter(prefix="/api/v1/kanban", tags=["任务看板-统计"])


@router.get("/stats")
def get_stats(db: Session = Depends(get_db)):
    """统计：总任务数/已完成数/进行中数/工时汇总"""
    total = db.query(func.count(WorkOrder.id)).scalar() or 0
    completed = db.query(func.count(WorkOrder.id)).filter(WorkOrder.status == "已完工").scalar() or 0
    in_progress = db.query(func.count(WorkOrder.id)).filter(WorkOrder.status == "进行中").scalar() or 0
    delivered = db.query(func.count(WorkOrder.id)).filter(WorkOrder.status == "已交付").scalar() or 0

    total_labor_minutes = db.query(func.sum(TaskStep.labor_minutes)).scalar() or 0

    return {
        "total": total,
        "completed": completed,
        "in_progress": in_progress,
        "delivered": delivered,
        "total_labor_minutes": total_labor_minutes,
        "total_labor_hours": round(total_labor_minutes / 60, 1),
    }
