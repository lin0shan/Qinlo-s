"""分批到货、交期预警与催货台账服务。"""
from datetime import datetime, timedelta

from sqlalchemy.orm import Session

from app.core.ai_data.models.data_chain import EntityStatusLog, FollowUpRecord
from app.core.inventory.models.purchase import PurchaseItem, PurchaseOrder
from app.core.procurement.models.order_collab import OrderDelivery, OrderReminder
from app.core.procurement.schemas import DeliveryIn, ReminderIn
from app.core.procurement.services import order_service
from app.logging import get_logger

logger = get_logger("operations")


def create_delivery(
    db: Session,
    order_id: int,
    data: DeliveryIn,
    operator: str,
) -> OrderDelivery:
    """登记分批到货并更新协同状态"""
    order = db.query(PurchaseOrder).filter(PurchaseOrder.id == order_id).first()
    if not order:
        raise ValueError("采购单不存在")
    if order.collab_status not in ("已发货", "部分到货", "已到货"):
        raise ValueError(f"订单状态为{order.collab_status}，无法登记到货")

    ordered_qty = db.query(PurchaseItem).filter(PurchaseItem.purchase_order_id == order_id).all()
    total_ordered = sum(item.qty for item in ordered_qty)
    delivered_qty = sum(
        item.qty for item in db.query(OrderDelivery).filter(OrderDelivery.order_id == order_id).all()
    )
    if delivered_qty + data.qty > total_ordered:
        raise ValueError("累计到货数量超过订单数量")

    delivery = OrderDelivery(
        order_id=order_id,
        delivery_no=data.delivery_no,
        qty=data.qty,
        delivered_at=data.delivered_at or datetime.now(),
        remark=data.remark,
        operator=operator,
    )
    db.add(delivery)
    db.flush()

    new_status = "已到货" if delivered_qty + data.qty == total_ordered else "部分到货"
    if order.collab_status != new_status:
        old_status = order.collab_status
        order.collab_status = new_status
        order.actual_date = delivery.delivered_at
        order_service.add_log(
            db,
            order_id,
            "状态",
            old_status,
            new_status,
            f"到货 {data.qty}",
            operator,
            "collab_status",
        )
        db.add(EntityStatusLog(
            entity_type="purchase_order",
            entity_id=order.id,
            from_status=old_status,
            to_status=new_status,
            operator=operator,
        ))
    db.commit()
    db.refresh(delivery)
    logger.info("order_delivery_created", delivery_id=delivery.id, order_id=order_id, qty=data.qty)
    return delivery


def list_warnings(db: Session, warn_days: int = 7) -> list[dict]:
    """交期预警列表：逾期与临近到期订单"""
    threshold = datetime.now().date() + timedelta(days=warn_days)
    orders = (
        db.query(PurchaseOrder)
        .filter(
            PurchaseOrder.promised_date.isnot(None),
            PurchaseOrder.collab_status.notin_(order_service.TERMINAL_STATUSES),
        )
        .all()
    )
    result = []
    for order in orders:
        due_date = order.promised_date.date()
        if due_date > threshold:
            continue
        days_left = (due_date - datetime.now().date()).days
        result.append({
            "order_id": order.id,
            "order_code": order.code,
            "supplier_name": order.supplier.name if order.supplier else "",
            "collab_status": order.collab_status,
            "promised_date": order.promised_date.isoformat(),
            "days_left": days_left,
            "level": "逾期" if days_left < 0 else "临期",
        })
    return sorted(result, key=lambda item: item["days_left"])


def create_reminder(
    db: Session,
    order_id: int,
    data: ReminderIn,
    operator: str,
) -> OrderReminder:
    """创建催货记录，同时写入 AI 数据链催办记录"""
    order = db.query(PurchaseOrder).filter(PurchaseOrder.id == order_id).first()
    if not order:
        raise ValueError("采购单不存在")
    reminder = OrderReminder(
        order_id=order_id,
        method=data.method,
        contact=data.contact,
        content=data.content,
        due_date=data.due_date,
        status="待处理",
        operator=operator,
    )
    db.add(reminder)
    db.add(FollowUpRecord(
        doc_type="purchase_order",
        doc_id=order_id,
        method=data.method,
        contact=data.contact,
        reply="",
        operator=operator,
    ))
    order_service.add_log(
        db,
        order_id,
        "催货",
        "",
        data.method,
        data.content,
        operator,
        "reminder",
    )
    db.commit()
    db.refresh(reminder)
    logger.info("order_reminder_created", reminder_id=reminder.id, order_id=order_id)
    return reminder
