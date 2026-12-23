"""采购协同统计服务。

统计口径：转化率按单据数量计算；及时率按已到货订单的实际到货日与承诺交期比较。
"""
from datetime import datetime, timedelta

from sqlalchemy.orm import Session

from app.core.inventory.models.purchase import PurchaseOrder
from app.core.procurement.models.order_collab import OrderChangeRequest, OrderReminder
from app.core.procurement.models.purchase_plan import PurchasePlan
from app.core.procurement.models.purchase_request import PurchaseRequest


def _rate(part: int, total: int) -> float:
    """计算百分比，保留两位小数"""
    if total == 0:
        return 0.0
    return round(part * 100 / total, 2)


def get_stats(db: Session) -> dict:
    """采购协同统计"""
    request_total = db.query(PurchaseRequest).count()
    request_approved = db.query(PurchaseRequest).filter(PurchaseRequest.status == "已通过").count()
    plan_total = db.query(PurchasePlan).count()
    order_total = db.query(PurchaseOrder).filter(PurchaseOrder.plan_id.isnot(None)).count()

    delivered = (
        db.query(PurchaseOrder)
        .filter(
            PurchaseOrder.collab_status == "已到货",
            PurchaseOrder.promised_date.isnot(None),
            PurchaseOrder.actual_date.isnot(None),
        )
        .all()
    )
    on_time = sum(1 for order in delivered if order.actual_date <= order.promised_date)

    threshold = datetime.now() + timedelta(days=7)
    warning_count = sum(
        1
        for order in db.query(PurchaseOrder)
        .filter(
            PurchaseOrder.promised_date.isnot(None),
            PurchaseOrder.collab_status.notin_(("已到货", "已取消")),
        )
        .all()
        if order.promised_date <= threshold
    )
    reminder_count = db.query(OrderReminder).count()
    change_request_count = db.query(OrderChangeRequest).count()

    return {
        "request_total": request_total,
        "request_approved": request_approved,
        "plan_total": plan_total,
        "order_total": order_total,
        "request_to_plan_rate": _rate(plan_total, request_approved),
        "plan_to_order_rate": _rate(order_total, plan_total),
        "delivered_total": len(delivered),
        "on_time_total": on_time,
        "on_time_rate": _rate(on_time, len(delivered)),
        "warning_count": warning_count,
        "reminder_count": reminder_count,
        "change_request_count": change_request_count,
        "workload": {
            "purchase_request": request_total,
            "purchase_plan": plan_total,
            "purchase_order": order_total,
            "reminder": reminder_count,
            "change_request": change_request_count,
        },
    }
