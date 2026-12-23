"""入库明细、库存周转、审计追踪与评测证据导出服务。"""
import csv
import io
from datetime import datetime

from sqlalchemy.orm import Session

from app.core.ai_data.models.data_chain import EntityStatusLog
from app.core.inventory.models.material import InventoryBatch, InventoryLog, Material
from app.core.inventory.models.warehouse import Location
from app.core.warehouse.models.alert import AlertEvent
from app.core.warehouse.models.receiving import GoodsReceiptNote

AUDIT_ENTITY_TYPES = (
    "goods_receipt_note",
    "stock_count",
    "stock_transfer",
    "alert_event",
)


def inbound_detail(
    db: Session,
    start: datetime | None = None,
    end: datetime | None = None,
    supplier_id: int | None = None,
) -> list[dict]:
    """入库明细表：按库存流水中的采购入库记录汇总"""
    q = (
        db.query(InventoryLog, GoodsReceiptNote)
        .outerjoin(GoodsReceiptNote, InventoryLog.ref_id == GoodsReceiptNote.id)
        .filter(InventoryLog.change_type == "采购入库")
    )
    if start:
        q = q.filter(InventoryLog.created_at >= start)
    if end:
        q = q.filter(InventoryLog.created_at <= end)
    if supplier_id:
        q = q.filter(GoodsReceiptNote.supplier_id == supplier_id)

    result = []
    for log, grn in q.order_by(InventoryLog.created_at.desc()).all():
        material = db.query(Material).filter(Material.id == log.material_id).first()
        location_name = ""
        if grn and grn.warehouse_id:
            location = db.query(Location).filter(Location.warehouse_id == grn.warehouse_id).first()
            location_name = location.code if location else ""
        result.append({
            "grn_code": grn.code if grn else "",
            "material_code": material.code if material else "",
            "material_name": material.name if material else "",
            "lot_no": log.lot_no,
            "qty": log.qty,
            "location_code": location_name,
            "created_at": log.created_at.isoformat() if log.created_at else None,
        })
    return result


def turnover(db: Session) -> dict:
    """库存周转：周转率、周转天数、呆滞占比"""
    inbound: dict[int, int] = {}
    outbound: dict[int, int] = {}
    for log in db.query(InventoryLog).all():
        if log.qty > 0:
            inbound[log.material_id] = inbound.get(log.material_id, 0) + log.qty
        else:
            outbound[log.material_id] = outbound.get(log.material_id, 0) + abs(log.qty)

    stock: dict[int, int] = {}
    for batch in db.query(InventoryBatch).filter(InventoryBatch.qty > 0).all():
        stock[batch.material_id] = stock.get(batch.material_id, 0) + batch.qty

    rows = []
    for material in db.query(Material).all():
        current = stock.get(material.id, 0)
        out_qty = outbound.get(material.id, 0)
        rate = round(out_qty / current, 2) if current else 0.0
        days = round(30 / rate, 2) if rate else 0.0
        rows.append({
            "material_id": material.id,
            "material_code": material.code,
            "material_name": material.name,
            "inbound_qty": inbound.get(material.id, 0),
            "outbound_qty": out_qty,
            "current_qty": current,
            "turnover_rate": rate,
            "turnover_days": days,
            "safety_stock": material.safety_stock,
        })

    slow_events = (
        db.query(AlertEvent)
        .filter(AlertEvent.rule_type == "呆滞")
        .count()
    )
    return {
        "items": rows,
        "slow_event_count": slow_events,
        "slow_ratio": round(slow_events / len(rows) * 100, 2) if rows else 0.0,
    }


def audit_trail(db: Session, page: int = 1, page_size: int = 50) -> tuple[list[dict], int]:
    """仓储操作审计追踪"""
    q = db.query(EntityStatusLog).filter(EntityStatusLog.entity_type.in_(AUDIT_ENTITY_TYPES))
    total = q.count()
    logs = (
        q.order_by(EntityStatusLog.created_at.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )
    return [
        {
            "id": log.id,
            "entity_type": log.entity_type,
            "entity_id": log.entity_id,
            "from_status": log.from_status,
            "to_status": log.to_status,
            "operator": log.operator,
            "created_at": log.created_at.isoformat() if log.created_at else None,
        }
        for log in logs
    ], total


def export_evidence(db: Session, start: datetime | None, end: datetime | None) -> bytes:
    """导出入库明细与预警响应记录 CSV"""
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(["类型", "单号/物料", "批次", "数量", "状态", "时间"])
    for row in inbound_detail(db, start, end):
        writer.writerow([
            "入库",
            f"{row['grn_code']} / {row['material_code']}",
            row["lot_no"],
            row["qty"],
            "已过账",
            row["created_at"],
        ])
    for event in db.query(AlertEvent).all():
        writer.writerow([
            "预警",
            f"{event.rule_type} / material_id={event.material_id}",
            "",
            "",
            event.status,
            event.created_at.isoformat() if event.created_at else "",
        ])
    return buffer.getvalue().encode("utf-8-sig")
