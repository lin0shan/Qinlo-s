"""步骤管理 + 流转 API"""

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.core.kanban.schemas import TaskStepCreate, TaskStepUpdate
from app.core.kanban.services import step_service
from app.database import get_db

router = APIRouter(prefix="/api/v1/kanban", tags=["任务看板-步骤"])


@router.post("/work-orders/{wo_id}/steps", status_code=201)
def create_step(wo_id: int, data: TaskStepCreate, db: Session = Depends(get_db)):
    """创建步骤"""
    step = step_service.create_step(db, wo_id, data)
    return {"id": step.id, "message": "步骤创建成功"}


@router.get("/work-orders/{wo_id}/steps")
def list_steps(wo_id: int, db: Session = Depends(get_db)):
    """步骤列表"""
    steps = step_service.list_steps(db, wo_id)
    return [
        {
            "id": s.id,
            "seq": s.seq,
            "type": s.type,
            "name": s.name,
            "status": s.status,
            "assignee": s.assignee,
            "start_time": s.start_time.isoformat() if s.start_time else None,
            "end_time": s.end_time.isoformat() if s.end_time else None,
            "labor_minutes": s.labor_minutes,
            "photo_count": s.photo_count,
        }
        for s in steps
    ]


@router.put("/steps/{step_id}")
def update_step(step_id: int, data: TaskStepUpdate, db: Session = Depends(get_db)):
    """编辑步骤"""
    try:
        step = step_service.update_step(db, step_id, data)
    except HTTPException:
        raise
    if not step:
        raise HTTPException(404, detail="步骤不存在")
    return {"message": "更新成功"}


@router.delete("/steps/{step_id}")
def delete_step(step_id: int, db: Session = Depends(get_db)):
    """删除步骤"""
    try:
        success = step_service.delete_step(db, step_id)
    except HTTPException:
        raise
    if not success:
        raise HTTPException(404, detail="步骤不存在")
    return {"message": "删除成功"}


@router.post("/steps/{step_id}/start")
def start_step(step_id: int, db: Session = Depends(get_db)):
    """开工（记录 start_time，状态→进行中）"""
    try:
        step = step_service.start_step(db, step_id)
    except HTTPException:
        raise
    return {"id": step.id, "status": step.status, "message": "已开工"}


@router.post("/steps/{step_id}/complete")
def complete_step(step_id: int, db: Session = Depends(get_db)):
    """完工（记录 end_time + 计算工时，状态→完工）"""
    try:
        step = step_service.complete_step(db, step_id)
    except HTTPException:
        raise
    return {
        "id": step.id,
        "status": step.status,
        "labor_minutes": step.labor_minutes,
        "message": "已完工",
    }
