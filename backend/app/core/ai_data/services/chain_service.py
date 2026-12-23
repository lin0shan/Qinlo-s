"""AI 数据链服务

提供状态变更记录、催办记录，以及按时间维度的聚合查询与报告数据出口。
所有查询均为只读，供后续规则引擎或 AI 消费，不在 MVP 阶段做智能决策。
"""
from datetime import datetime, timedelta

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core.ai_data.models.data_chain import EntityStatusLog, FollowUpRecord
from app.core.inventory.models.material import InventoryLog
from app.core.inventory.models.purchase import PurchaseItem, PurchaseOrder


def record_status_change(
    db: Session,
    entity_type: str,
    entity_id: int,
    to_status: str,
    from_status: str | None = None,
    operator: str = "",
) -> EntityStatusLog:
    """记录一次状态变更"""
    log = EntityStatusLog(
        entity_type=entity_type,
        entity_id=entity_id,
        from_status=from_status,
        to_status=to_status,
        operator=operator,
    )
    db.add(log)
    db.commit()
    db.refresh(log)
    return log


def add_follow_up(
    db: Session,
    doc_type: str,
    doc_id: int,
    method: str = "",
    contact: str = "",
    reply: str = "",
    operator: str = "",
) -> FollowUpRecord:
    """登记一次催办"""
    record = FollowUpRecord(
        doc_type=doc_type,
        doc_id=doc_id,
        method=method,
        contact=contact,
        reply=reply,
        operator=operator,
    )
    db.add(record)
    db.commit()
    db.refresh(record)
    return record


def get_consumption_rate(db: Session, material_id: int, days: int = 30) -> dict:
    """物料消耗速率：指定天数内的出库总量与日均"""
    since = datetime.now() - timedelta(days=days)
    total = (
        db.query(func.coalesce(func.sum(func.abs(InventoryLog.qty)), 0))
        .filter(
            InventoryLog.material_id == material_id,
            InventoryLog.qty < 0,
            InventoryLog.created_at >= since,
        )
        .scalar()
    )
    total = total or 0
    return {
        "material_id": material_id,
        "days": days,
        "total_out": abs(total),
        "daily_avg": round(abs(total) / days, 2),
    }


def get_in_transit_qty(db: Session, material_id: int) -> int:
    """在途量：未入库采购单中该物料的数量"""
    qty = (
        db.query(func.coalesce(func.sum(PurchaseItem.qty), 0))
        .select_from(PurchaseOrder)
        .join(PurchaseItem, PurchaseItem.purchase_order_id == PurchaseOrder.id)
        .filter(
            PurchaseItem.material_id == material_id,
            PurchaseOrder.status == "待入库",
        )
        .scalar()
    )
    return qty or 0


def get_overdue_orders(db: Session, days: int = 0) -> list[dict]:
    """逾期订单：承诺交期早于今天且尚未入库"""
    cutoff = datetime.now() - timedelta(days=days)
    orders = (
        db.query(PurchaseOrder)
        .filter(
            PurchaseOrder.promised_date.isnot(None),
            PurchaseOrder.promised_date <= cutoff,
            PurchaseOrder.status != "已入库",
        )
        .all()
    )
    return [
        {
            "id": o.id,
            "code": o.code,
            "supplier_id": o.supplier_id,
            "promised_date": o.promised_date.isoformat() if o.promised_date else None,
            "status": o.status,
        }
        for o in orders
    ]


def get_chain_completeness(db: Session, start: datetime, end: datetime) -> dict:
    """链路完整性：时间范围内各单据数量，用于阶段报告"""
    return {
        "start": start.isoformat(),
        "end": end.isoformat(),
        "purchase_orders": db.query(func.count(PurchaseOrder.id))
            .filter(PurchaseOrder.created_at.between(start, end)).scalar() or 0,
        "inbound_logs": db.query(func.count(InventoryLog.id))
            .filter(InventoryLog.created_at.between(start, end), InventoryLog.qty > 0).scalar() or 0,
        "status_changes": db.query(func.count(EntityStatusLog.id))
            .filter(EntityStatusLog.created_at.between(start, end)).scalar() or 0,
        "follow_ups": db.query(func.count(FollowUpRecord.id))
            .filter(FollowUpRecord.created_at.between(start, end)).scalar() or 0,
    }
