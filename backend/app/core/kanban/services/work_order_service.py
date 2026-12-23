"""工单业务逻辑

含工单 CRUD + 状态联动（3.7）：
- 首步骤开工时 → 工单状态自动更新为"进行中"
- 所有步骤完工时 → 工单状态自动更新为"已完工"
"""

from datetime import date

from sqlalchemy.orm import Session

from app.core.kanban.models.task_step import TaskStep
from app.core.kanban.models.work_order import WorkOrder
from app.core.kanban.schemas import WorkOrderCreate, WorkOrderUpdate
from app.logging import get_logger

logger = get_logger("operations")


def _generate_order_code(db: Session) -> str:
    """生成工单编号：WOYYYYMMDDxxx（3位序号）"""
    today_str = date.today().strftime("%Y%m%d")
    prefix = f"WO{today_str}"
    latest = (
        db.query(WorkOrder)
        .filter(WorkOrder.code.like(f"{prefix}%"))
        .order_by(WorkOrder.code.desc())
        .first()
    )
    seq = int(latest.code[10:]) + 1 if latest and latest.code else 1
    return f"{prefix}{seq:03d}"


def create_work_order(db: Session, data: WorkOrderCreate) -> WorkOrder:
    """创建工单"""
    try:
        code = _generate_order_code(db)
        order = WorkOrder(
            code=code,
            title=data.title,
            customer=data.customer,
            customer_phone=data.customer_phone,
            attachment_urls=data.attachment_urls,
            requirement=data.requirement,
            quote=data.quote,
            deadline=data.deadline,
            status="待开工",
        )
        db.add(order)
        db.commit()
        db.refresh(order)
        logger.info("work_order_created", order_id=order.id, code=code)
        return order
    except Exception:
        db.rollback()
        raise


def list_work_orders(db: Session, status: str | None = None, page: int = 1, page_size: int = 20):
    """工单分页列表"""
    q = db.query(WorkOrder)
    if status:
        q = q.filter(WorkOrder.status == status)
    total = q.count()
    items = (
        q.order_by(WorkOrder.created_at.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )
    return items, total


def get_work_order(db: Session, order_id: int) -> WorkOrder | None:
    """工单详情（含步骤）"""
    return db.query(WorkOrder).filter(WorkOrder.id == order_id).first()


def update_work_order(db: Session, order_id: int, data: WorkOrderUpdate) -> WorkOrder | None:
    """更新工单"""
    order = db.query(WorkOrder).filter(WorkOrder.id == order_id).first()
    if not order:
        return None
    try:
        update_data = data.model_dump(exclude_unset=True)
        for key, value in update_data.items():
            setattr(order, key, value)
        db.commit()
        db.refresh(order)
        logger.info("work_order_updated", order_id=order_id)
        return order
    except Exception:
        db.rollback()
        raise


def delete_work_order(db: Session, order_id: int) -> bool:
    """删除工单（级联删除步骤和照片）"""
    order = db.query(WorkOrder).filter(WorkOrder.id == order_id).first()
    if not order:
        return False
    try:
        db.delete(order)
        db.commit()
        logger.info("work_order_deleted", order_id=order_id)
        return True
    except Exception:
        db.rollback()
        raise


def update_status_on_step_start(db: Session, work_order_id: int):
    """工单状态联动：首步骤开工时 → 工单状态改为"进行中"""
    order = db.query(WorkOrder).filter(WorkOrder.id == work_order_id).first()
    if order and order.status == "待开工":
        order.status = "进行中"
        db.flush()


def update_status_on_step_complete(db: Session, work_order_id: int):
    """工单状态联动：所有步骤完工时 → 工单状态改为"已完工"""
    order = db.query(WorkOrder).filter(WorkOrder.id == work_order_id).first()
    if not order:
        return
    steps = db.query(TaskStep).filter(TaskStep.work_order_id == work_order_id).all()
    if steps and all(s.status == "完工" for s in steps):
        order.status = "已完工"
        db.flush()
