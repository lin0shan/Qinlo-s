"""采购订单协同服务。

订单协同状态与采购单原 status 分离，不改变入库、对账与结算链路。
"""
from datetime import datetime

from sqlalchemy.orm import Session

from app.core.ai_data.models.data_chain import EntityStatusLog
from app.core.inventory.models.purchase import PurchaseOrder
from app.core.procurement.models.order_collab import (
    OrderChangeLog,
    OrderChangeRequest,
    OrderDelivery,
    OrderReminder,
)
from app.logging import get_logger

logger = get_logger("operations")

TRANSITIONS: dict[str, set[str]] = {
    "待下发": {"已下发", "已取消"},
    "已下发": {"已接单", "已取消"},
    "已接单": {"生产中", "已发货", "已取消"},
    "生产中": {"已发货", "已取消"},
    "已发货": {"部分到货", "已到货"},
    "部分到货": {"部分到货", "已到货"},
    "已到货": set(),
    "已取消": set(),
}

TERMINAL_STATUSES = {"已到货", "已取消"}


def add_log(
    db: Session,
    order_id: int,
    change_type: str,
    old_value: str,
    new_value: str,
    reason: str,
    operator: str,
    field_name: str = "",
) -> OrderChangeLog:
    """写入订单变更日志（不提交事务）"""
    log = OrderChangeLog(
        order_id=order_id,
        change_type=change_type,
        field_name=field_name,
        old_value=str(old_value or ""),
        new_value=str(new_value or ""),
        reason=reason,
        operator=operator,
    )
    db.add(log)
    return log


def _warning_level(order: PurchaseOrder) -> str:
    """按承诺交期计算预警等级"""
    if not order.promised_date or order.collab_status in TERMINAL_STATUSES:
        return ""
    today = datetime.now().date()
    due_date = order.promised_date.date()
    if today > due_date:
        return "逾期"
    days_left = (due_date - today).days
    if days_left <= 7:
        return "临期"
    return ""


def order_to_dict(db: Session, order: PurchaseOrder) -> dict:
    """订单协同详情转字典"""
    deliveries = (
        db.query(OrderDelivery)
        .filter(OrderDelivery.order_id == order.id)
        .order_by(OrderDelivery.created_at)
        .all()
    )
    change_requests = (
        db.query(OrderChangeRequest)
        .filter(OrderChangeRequest.order_id == order.id)
        .order_by(OrderChangeRequest.created_at.desc())
        .all()
    )
    logs = (
        db.query(OrderChangeLog)
        .filter(OrderChangeLog.order_id == order.id)
        .order_by(OrderChangeLog.created_at.desc())
        .limit(50)
        .all()
    )
    return {
        "id": order.id,
        "code": order.code,
        "supplier_id": order.supplier_id,
        "supplier_name": order.supplier.name if order.supplier else "",
        "warehouse_status": order.status,
        "collab_status": order.collab_status,
        "version": order.version,
        "total_amount": order.total_amount,
        "promised_date": order.promised_date.isoformat() if order.promised_date else None,
        "supplier_confirmed_at": order.supplier_confirmed_at.isoformat() if order.supplier_confirmed_at else None,
        "supplier_shipped_at": order.supplier_shipped_at.isoformat() if order.supplier_shipped_at else None,
        "label_printed_at": order.label_printed_at.isoformat() if order.label_printed_at else None,
        "warning_level": _warning_level(order),
        "remark": order.remark,
        "items": [
            {
                "id": item.id,
                "material_id": item.material_id,
                "material_name": item.material.name if item.material else "",
                "qty": item.qty,
                "unit_price": item.unit_price,
                "amount": item.amount,
            }
            for item in order.items
        ],
        "deliveries": [
            {
                "id": item.id,
                "delivery_no": item.delivery_no,
                "qty": item.qty,
                "delivered_at": item.delivered_at.isoformat() if item.delivered_at else None,
                "remark": item.remark,
                "operator": item.operator,
            }
            for item in deliveries
        ],
        "change_requests": [
            {
                "id": item.id,
                "request_type": item.request_type,
                "material_id": item.material_id,
                "requested_qty": item.requested_qty,
                "requested_date": item.requested_date.isoformat() if item.requested_date else None,
                "reason": item.reason,
                "status": item.status,
                "created_at": item.created_at.isoformat() if item.created_at else None,
            }
            for item in change_requests
        ],
        "logs": [
            {
                "id": item.id,
                "change_type": item.change_type,
                "field_name": item.field_name,
                "old_value": item.old_value,
                "new_value": item.new_value,
                "reason": item.reason,
                "operator": item.operator,
                "created_at": item.created_at.isoformat() if item.created_at else None,
            }
            for item in logs
        ],
        "created_at": order.created_at.isoformat() if order.created_at else None,
    }


def change_status(
    db: Session,
    order_id: int,
    to_status: str,
    operator: str,
    reason: str = "",
) -> PurchaseOrder:
    """订单协同状态流转，禁止逆向流转"""
    order = db.query(PurchaseOrder).filter(PurchaseOrder.id == order_id).first()
    if not order:
        raise ValueError("采购单不存在")
    current = order.collab_status
    if to_status not in TRANSITIONS.get(current, set()):
        raise ValueError(f"订单状态不可从 {current} 流转为 {to_status}")
    order.collab_status = to_status
    add_log(db, order_id, "状态", current, to_status, reason, operator, "collab_status")
    db.add(EntityStatusLog(
        entity_type="purchase_order",
        entity_id=order.id,
        from_status=current,
        to_status=to_status,
        operator=operator,
    ))
    db.commit()
    db.refresh(order)
    logger.info("order_status_changed", order_id=order_id, from_status=current, to_status=to_status)
    return order


def list_orders(
    db: Session,
    collab_status: str | None = None,
    page: int = 1,
    page_size: int = 20,
) -> tuple[list[dict], int]:
    """订单协同分页列表"""
    q = db.query(PurchaseOrder)
    if collab_status:
        q = q.filter(PurchaseOrder.collab_status == collab_status)
    total = q.count()
    items = (
        q.order_by(PurchaseOrder.created_at.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )
    return [
        {
            "id": item.id,
            "code": item.code,
            "supplier_name": item.supplier.name if item.supplier else "",
            "collab_status": item.collab_status,
            "version": item.version,
            "total_amount": item.total_amount,
            "promised_date": item.promised_date.isoformat() if item.promised_date else None,
            "warning_level": _warning_level(item),
        }
        for item in items
    ], total


def get_order(db: Session, order_id: int) -> dict | None:
    """订单协同详情"""
    order = db.query(PurchaseOrder).filter(PurchaseOrder.id == order_id).first()
    return order_to_dict(db, order) if order else None


def list_reminders(db: Session, page: int = 1, page_size: int = 20) -> tuple[list[dict], int]:
    """催货台账分页列表"""
    q = db.query(OrderReminder)
    total = q.count()
    items = (
        q.order_by(OrderReminder.created_at.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )
    return [
        {
            "id": item.id,
            "order_id": item.order_id,
            "order_code": item.order.code if item.order else "",
            "supplier_name": item.order.supplier.name if item.order and item.order.supplier else "",
            "method": item.method,
            "contact": item.contact,
            "content": item.content,
            "due_date": item.due_date.isoformat() if item.due_date else None,
            "status": item.status,
            "operator": item.operator,
            "created_at": item.created_at.isoformat() if item.created_at else None,
        }
        for item in items
    ], total
