"""步骤流转业务逻辑

开工(记录 start_time) / 完工(记录 end_time + 计算工时) / 禁止逆向流转
"""

from datetime import datetime

from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.core.kanban.models.task_step import TaskStep
from app.core.kanban.schemas import TaskStepCreate, TaskStepUpdate
from app.core.kanban.services import work_order_service
from app.logging import get_logger

logger = get_logger("operations")


def create_step(db: Session, work_order_id: int, data: TaskStepCreate) -> TaskStep:
    """创建步骤（校验 seq 不可重复）"""
    existing = (
        db.query(TaskStep)
        .filter(TaskStep.work_order_id == work_order_id, TaskStep.seq == data.seq)
        .first()
    )
    if existing:
        raise HTTPException(400, detail=f"步骤顺序 {data.seq} 已存在")

    try:
        step = TaskStep(
            work_order_id=work_order_id,
            seq=data.seq,
            type=data.type,
            name=data.name,
            assignee=data.assignee,
            status="待开工",
        )
        db.add(step)
        db.commit()
        db.refresh(step)
        logger.info("step_created", work_order_id=work_order_id, step_id=step.id, seq=data.seq)
        return step
    except Exception:
        db.rollback()
        raise


def list_steps(db: Session, work_order_id: int) -> list[TaskStep]:
    """步骤列表（按 seq 排序）"""
    return (
        db.query(TaskStep)
        .filter(TaskStep.work_order_id == work_order_id)
        .order_by(TaskStep.seq)
        .all()
    )


def update_step(db: Session, step_id: int, data: TaskStepUpdate) -> TaskStep | None:
    """编辑步骤（已完工的步骤不可编辑 seq/type/name）"""
    step = db.query(TaskStep).filter(TaskStep.id == step_id).first()
    if not step:
        return None
    if step.status == "完工":
        raise HTTPException(400, detail="已完工步骤不可编辑")

    try:
        update_data = data.model_dump(exclude_unset=True)
        # 校验 seq 不可重复
        if "seq" in update_data and update_data["seq"] != step.seq:
            existing = (
                db.query(TaskStep)
                .filter(
                    TaskStep.work_order_id == step.work_order_id,
                    TaskStep.seq == update_data["seq"],
                )
                .first()
            )
            if existing:
                raise HTTPException(400, detail=f"步骤顺序 {update_data['seq']} 已存在")

        for key, value in update_data.items():
            setattr(step, key, value)
        db.commit()
        db.refresh(step)
        logger.info("step_updated", step_id=step_id)
        return step
    except Exception:
        db.rollback()
        raise


def delete_step(db: Session, step_id: int) -> bool:
    """删除步骤（已完工的步骤不可删除）"""
    step = db.query(TaskStep).filter(TaskStep.id == step_id).first()
    if not step:
        return False
    if step.status == "完工":
        raise HTTPException(400, detail="已完工步骤不可删除")

    try:
        db.delete(step)
        db.commit()
        logger.info("step_deleted", step_id=step_id)
        return True
    except Exception:
        db.rollback()
        raise


def start_step(db: Session, step_id: int) -> TaskStep:
    """开工：记录 start_time，状态→进行中

    禁止逆向流转：已完工不可开工
    """
    step = db.query(TaskStep).filter(TaskStep.id == step_id).first()
    if not step:
        raise HTTPException(404, detail="步骤不存在")
    if step.status == "完工":
        raise HTTPException(400, detail="已完工步骤不可开工")
    if step.status == "进行中":
        raise HTTPException(400, detail="步骤已在进行中")

    try:
        step.status = "进行中"
        step.start_time = datetime.now()

        # 工单状态联动：首步骤开工 → 工单状态改"进行中"
        work_order_service.update_status_on_step_start(db, step.work_order_id)

        db.commit()
        db.refresh(step)
        logger.info("step_started", step_id=step_id, work_order_id=step.work_order_id)
        return step
    except Exception:
        db.rollback()
        raise


def complete_step(db: Session, step_id: int) -> TaskStep:
    """完工：记录 end_time，计算 labor_minutes，状态→完工

    禁止逆向流转：完工后不可回退
    """
    step = db.query(TaskStep).filter(TaskStep.id == step_id).first()
    if not step:
        raise HTTPException(404, detail="步骤不存在")
    if step.status == "完工":
        raise HTTPException(400, detail="步骤已完工")
    if step.status == "待开工":
        raise HTTPException(400, detail="步骤尚未开工，无法完工")

    try:
        now = datetime.now()
        step.status = "完工"
        step.end_time = now
        if step.start_time:
            delta = now - step.start_time
            step.labor_minutes = int(delta.total_seconds() / 60)

        # 工单状态联动：所有步骤完工 → 工单状态改"已完工"
        work_order_service.update_status_on_step_complete(db, step.work_order_id)

        db.commit()
        db.refresh(step)
        logger.info("step_completed", step_id=step_id, labor_minutes=step.labor_minutes)
        return step
    except Exception:
        db.rollback()
        raise
