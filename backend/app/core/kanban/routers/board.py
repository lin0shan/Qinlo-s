"""看板视图 API

按状态分组返回工单数据（待开工/进行中/已完工三列）
"""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.kanban.models.task_step import TaskStep
from app.core.kanban.models.work_order import WorkOrder
from app.database import get_db

router = APIRouter(prefix="/api/v1/kanban", tags=["任务看板-看板"])


def _order_to_dict(o: WorkOrder, steps: list[TaskStep]) -> dict:
    """工单卡片数据"""
    # 当前步骤：第一个非完工的步骤
    current_step = next((s for s in steps if s.status != "完工"), None)
    total_labor = sum(s.labor_minutes or 0 for s in steps)

    return {
        "id": o.id,
        "code": o.code,
        "title": o.title,
        "customer": o.customer,
        "quote": o.quote,
        "status": o.status,
        "deadline": o.deadline.isoformat() if o.deadline else None,
        "steps_count": len(steps),
        "current_step": current_step.name if current_step else None,
        "current_step_status": current_step.status if current_step else None,
        "total_labor_minutes": total_labor,
    }


@router.get("/board")
def get_board(db: Session = Depends(get_db)):
    """看板视图：按状态分组返回工单"""
    orders = db.query(WorkOrder).order_by(WorkOrder.created_at.desc()).all()
    order_ids = [o.id for o in orders]
    all_steps = (
        db.query(TaskStep)
        .filter(TaskStep.work_order_id.in_(order_ids))
        .order_by(TaskStep.seq)
        .all()
        if order_ids else []
    )

    # 按工单分组
    steps_map: dict[int, list[TaskStep]] = {}
    for s in all_steps:
        steps_map.setdefault(s.work_order_id, []).append(s)

    result = {"待开工": [], "进行中": [], "已完工": [], "已交付": []}
    for o in orders:
        steps = steps_map.get(o.id, [])
        if o.status in result:
            result[o.status].append(_order_to_dict(o, steps))

    return result
