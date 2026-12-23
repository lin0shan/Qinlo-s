"""实时库存、盘点与库位调拨服务。"""
from collections import defaultdict
from datetime import date, datetime

from sqlalchemy.orm import Session

from app.core.ai_data.models.data_chain import EntityStatusLog
from app.core.inventory.models.material import InventoryBatch, InventoryLog, Material
from app.core.inventory.models.warehouse import Location, Warehouse
from app.core.inventory.services import inventory_service
from app.core.warehouse.models.stock import StockCount, StockCountItem, StockTransfer
from app.core.warehouse.schemas import StockCountCreate, StockCountRecordIn, TransferIn
from app.core.warehouse.services import warehouse_service
from app.logging import get_logger

logger = get_logger("operations")


def _generate_count_code(db: Session) -> str:
    """生成盘点单编号：SCYYYYMMDDxxx"""
    prefix = f"SC{date.today().strftime('%Y%m%d')}"
    latest = (
        db.query(StockCount)
        .filter(StockCount.code.like(f"{prefix}%"))
        .order_by(StockCount.code.desc())
        .first()
    )
    seq = int(latest.code[10:]) + 1 if latest and latest.code else 1
    return f"{prefix}{seq:03d}"


def _generate_transfer_code(db: Session) -> str:
    """生成调拨单编号：TRYYYYMMDDxxx"""
    prefix = f"TR{date.today().strftime('%Y%m%d')}"
    latest = (
        db.query(StockTransfer)
        .filter(StockTransfer.code.like(f"{prefix}%"))
        .order_by(StockTransfer.code.desc())
        .first()
    )
    seq = int(latest.code[10:]) + 1 if latest and latest.code else 1
    return f"{prefix}{seq:03d}"


def query_stock(
    db: Session,
    material_id: int | None = None,
    warehouse_id: int | None = None,
    location_id: int | None = None,
) -> dict:
    """按物料、仓库、库位、批次查询实时库存"""
    q = db.query(InventoryBatch).filter(InventoryBatch.qty > 0)
    if material_id:
        q = q.filter(InventoryBatch.material_id == material_id)
    if location_id:
        q = q.filter(InventoryBatch.location_id == location_id)

    batches = q.order_by(InventoryBatch.created_at).all()
    rows = []
    total_qty = 0
    for batch in batches:
        location = db.query(Location).filter(Location.id == batch.location_id).first() if batch.location_id else None
        if warehouse_id:
            if not location or location.warehouse_id != warehouse_id:
                continue
        material = db.query(Material).filter(Material.id == batch.material_id).first()
        rows.append({
            "batch_id": batch.id,
            "material_id": batch.material_id,
            "material_code": material.code if material else "",
            "material_name": material.name if material else "",
            "lot_no": batch.lot_no,
            "qty": batch.qty,
            "cost_price": batch.cost_price,
            "location_id": batch.location_id,
            "location_code": location.code if location else "",
            "warehouse_id": location.warehouse_id if location else None,
            "created_at": batch.created_at.isoformat() if batch.created_at else None,
        })
        total_qty += batch.qty
    return {"items": rows, "total_qty": total_qty, "total": len(rows)}


def get_logs(
    db: Session,
    material_id: int | None = None,
    change_type: str | None = None,
    page: int = 1,
    page_size: int = 50,
) -> tuple[list[dict], int]:
    """库存流水查询（复用现有服务）"""
    return inventory_service.get_inventory_logs(db, material_id, change_type, page, page_size)


def create_count(db: Session, data: StockCountCreate, operator: str) -> dict:
    """创建盘点单并按当前批次生成账面数量"""
    if data.warehouse_id and not db.query(Warehouse).filter(Warehouse.id == data.warehouse_id).first():
        raise ValueError("仓库不存在")
    count = StockCount(
        code=_generate_count_code(db),
        warehouse_id=data.warehouse_id,
        status="待盘点",
        operator=operator,
        remark=data.remark,
    )
    db.add(count)
    db.flush()

    grouped: dict[tuple[int, int | None], int] = defaultdict(int)
    for batch in db.query(InventoryBatch).filter(InventoryBatch.qty > 0).all():
        grouped[(batch.material_id, batch.location_id)] += batch.qty

    for (material_id, location_id), qty in grouped.items():
        db.add(StockCountItem(
            count_id=count.id,
            material_id=material_id,
            location_id=location_id,
            book_qty=qty,
            actual_qty=0,
            diff_qty=0,
        ))

    db.add(EntityStatusLog(
        entity_type="stock_count",
        entity_id=count.id,
        from_status=None,
        to_status="待盘点",
        operator=operator,
    ))
    db.commit()
    db.refresh(count)
    return get_count(db, count.id)


def record_count(db: Session, count_id: int, data: StockCountRecordIn) -> dict:
    """录入实盘数量"""
    count = db.query(StockCount).filter(StockCount.id == count_id).first()
    if not count:
        raise ValueError("盘点单不存在")
    if count.status == "已完成":
        raise ValueError("盘点单已完成，无法录入")
    location = warehouse_service.get_location_by_code(db, data.location_code) if data.location_code else None
    if data.location_code and not location:
        raise ValueError(f"库位 {data.location_code} 不存在")

    item = (
        db.query(StockCountItem)
        .filter(
            StockCountItem.count_id == count_id,
            StockCountItem.material_id == data.material_id,
            StockCountItem.location_id == (location.id if location else None),
        )
        .first()
    )
    if not item:
        item = StockCountItem(
            count_id=count_id,
            material_id=data.material_id,
            location_id=location.id if location else None,
            book_qty=0,
        )
        db.add(item)
        db.flush()
    item.actual_qty = data.actual_qty
    item.diff_qty = data.actual_qty - item.book_qty
    item.remark = data.remark
    count.status = "盘点中"
    db.commit()
    return get_count(db, count.id)


def finish_count(db: Session, count_id: int, operator: str) -> dict:
    """完成盘点并按差异写库存流水"""
    count = db.query(StockCount).filter(StockCount.id == count_id).first()
    if not count:
        raise ValueError("盘点单不存在")
    if count.status == "已完成":
        raise ValueError("盘点单已完成")
    items = db.query(StockCountItem).filter(StockCountItem.count_id == count_id).all()
    if not items:
        raise ValueError("盘点单无明细")

    for item in items:
        diff = item.diff_qty
        if diff > 0:
            inventory_service.create_batch(
                db,
                material_id=item.material_id,
                lot_no=f"COUNT{count.code}-{item.id}",
                qty=diff,
                cost_price=0,
                location_id=item.location_id,
                ref_type="盘盈",
                ref_id=count.id,
            )
        elif diff < 0:
            inventory_service.consume_fifo(
                db,
                material_id=item.material_id,
                qty=abs(diff),
                ref_type="盘亏",
                ref_id=count.id,
            )

    old_status = count.status
    count.status = "已完成"
    count.finished_at = datetime.now()
    db.add(EntityStatusLog(
        entity_type="stock_count",
        entity_id=count.id,
        from_status=old_status,
        to_status="已完成",
        operator=operator,
    ))
    db.commit()
    db.refresh(count)
    return get_count(db, count.id)


def transfer(db: Session, data: TransferIn, operator: str) -> dict:
    """库位调拨：减少来源批次并在目标库位建立同批次库存"""
    if data.from_location_code == data.to_location_code:
        raise ValueError("来源库位与目标库位不能相同")
    from_location = warehouse_service.get_location_by_code(db, data.from_location_code)
    to_location = warehouse_service.get_location_by_code(db, data.to_location_code)
    if not from_location or not to_location:
        raise ValueError("库位不存在")

    batches = (
        db.query(InventoryBatch)
        .filter(
            InventoryBatch.material_id == data.material_id,
            InventoryBatch.location_id == from_location.id,
            InventoryBatch.qty > 0,
        )
        .order_by(InventoryBatch.created_at)
        .all()
    )
    available = sum(batch.qty for batch in batches)
    if available < data.qty:
        raise ValueError(f"来源库位库存不足：可用 {available}，需要 {data.qty}")

    transfer_record = StockTransfer(
        code=_generate_transfer_code(db),
        material_id=data.material_id,
        from_location_id=from_location.id,
        to_location_id=to_location.id,
        qty=data.qty,
        operator=operator,
        status="已完成",
    )
    db.add(transfer_record)
    db.flush()

    remaining = data.qty
    for batch in batches:
        if remaining <= 0:
            break
        take = min(batch.qty, remaining)
        batch.qty -= take
        remaining -= take
        db.add(InventoryLog(
            material_id=data.material_id,
            batch_id=batch.id,
            lot_no=batch.lot_no,
            change_type="库位调拨出",
            qty=-take,
            ref_type="库位调拨",
            ref_id=transfer_record.id,
        ))
        inventory_service.create_batch(
            db,
            material_id=data.material_id,
            lot_no=batch.lot_no,
            qty=take,
            cost_price=batch.cost_price,
            location_id=to_location.id,
            ref_type="库位调拨入",
            ref_id=transfer_record.id,
        )

    db.add(EntityStatusLog(
        entity_type="stock_transfer",
        entity_id=transfer_record.id,
        from_status=None,
        to_status="已完成",
        operator=operator,
    ))
    db.commit()
    db.refresh(transfer_record)
    return {
        "id": transfer_record.id,
        "code": transfer_record.code,
        "material_id": transfer_record.material_id,
        "qty": transfer_record.qty,
        "status": transfer_record.status,
    }


def get_count(db: Session, count_id: int) -> dict | None:
    """盘点单详情"""
    count = db.query(StockCount).filter(StockCount.id == count_id).first()
    if not count:
        return None
    items = db.query(StockCountItem).filter(StockCountItem.count_id == count_id).all()
    warehouse = db.query(Warehouse).filter(Warehouse.id == count.warehouse_id).first() if count.warehouse_id else None
    return {
        "id": count.id,
        "code": count.code,
        "warehouse_id": count.warehouse_id,
        "warehouse_name": warehouse.name if warehouse else "",
        "status": count.status,
        "operator": count.operator,
        "remark": count.remark,
        "created_at": count.created_at.isoformat() if count.created_at else None,
        "finished_at": count.finished_at.isoformat() if count.finished_at else None,
        "items": [
            {
                "id": item.id,
                "material_id": item.material_id,
                "location_id": item.location_id,
                "book_qty": item.book_qty,
                "actual_qty": item.actual_qty,
                "diff_qty": item.diff_qty,
                "remark": item.remark,
            }
            for item in items
        ],
    }


def list_counts(db: Session, page: int = 1, page_size: int = 20) -> tuple[list[dict], int]:
    """盘点单列表"""
    q = db.query(StockCount)
    total = q.count()
    items = (
        q.order_by(StockCount.created_at.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )
    return [get_count(db, item.id) for item in items], total


def list_transfers(db: Session) -> list[dict]:
    """调拨单列表"""
    return [
        {
            "id": item.id,
            "code": item.code,
            "material_id": item.material_id,
            "from_location_id": item.from_location_id,
            "to_location_id": item.to_location_id,
            "qty": item.qty,
            "operator": item.operator,
            "status": item.status,
            "created_at": item.created_at.isoformat() if item.created_at else None,
        }
        for item in db.query(StockTransfer).order_by(StockTransfer.created_at.desc()).all()
    ]
