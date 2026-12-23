"""库存流水与批次管理业务逻辑

采购入库：创建 InventoryBatch 记录 + 写入 InventoryLog 流水
出库消耗：按 InventoryBatch.created_at 排序，FIFO 先进先出
"""

from datetime import datetime

from sqlalchemy.orm import Session

from app.core.inventory.models.material import InventoryBatch, InventoryLog, Material
from app.logging import get_logger

logger = get_logger("operations")


def create_batch(
    db: Session,
    material_id: int,
    lot_no: str,
    qty: int,
    cost_price: float,
    manufacturer: str = "",
    expiry_date: datetime | None = None,
    location_id: int | None = None,
    ref_type: str = "采购入库",
    ref_id: int = 0,
) -> InventoryBatch:
    """采购入库：创建批次记录 + 写入库存流水

    Args:
        material_id: 材料 ID
        lot_no: 批次号
        qty: 入库数量
        cost_price: 本批次成本单价
        manufacturer: 生产厂家
        expiry_date: 保质期
        location_id: 库位
        ref_type: 关联单据类型
        ref_id: 关联单据 ID

    Returns:
        创建的 InventoryBatch 记录
    """
    batch = InventoryBatch(
        material_id=material_id,
        lot_no=lot_no,
        qty=qty,
        cost_price=cost_price,
        manufacturer=manufacturer,
        expiry_date=expiry_date,
        location_id=location_id,
    )
    db.add(batch)
    db.flush()

    # 写入库存流水
    log = InventoryLog(
        material_id=material_id,
        batch_id=batch.id,
        lot_no=lot_no,
        change_type=ref_type,
        qty=qty,
        ref_type=ref_type,
        ref_id=ref_id,
    )
    db.add(log)
    db.flush()

    logger.info("batch_created", material_id=material_id, lot_no=lot_no, qty=qty, batch_id=batch.id)
    return batch


def consume_fifo(
    db: Session,
    material_id: int,
    qty: int,
    ref_type: str = "领料出库",
    ref_id: int = 0,
) -> list[dict]:
    """FIFO 出库消耗：按 created_at 排序消耗批次

    Args:
        material_id: 材料 ID
        qty: 需消耗数量（正数）
        ref_type: 关联单据类型
        ref_id: 关联单据 ID

    Returns:
        消耗明细列表 [{batch_id, lot_no, qty, cost_price}]

    Raises:
        ValueError: 库存不足
    """
    if qty <= 0:
        raise ValueError("消耗数量必须为正数")

    # 查询可用批次（按 FIFO 排序）
    batches = (
        db.query(InventoryBatch)
        .filter(InventoryBatch.material_id == material_id, InventoryBatch.qty > 0)
        .order_by(InventoryBatch.created_at)
        .all()
    )

    total_available = sum(b.qty for b in batches)
    if total_available < qty:
        raise ValueError(f"库存不足：需要 {qty}，当前 {total_available}")

    consumed = []
    remaining = qty

    for batch in batches:
        if remaining <= 0:
            break

        take = min(batch.qty, remaining)
        batch.qty -= take
        remaining -= take

        # 写入库存流水
        log = InventoryLog(
            material_id=material_id,
            batch_id=batch.id,
            lot_no=batch.lot_no,
            change_type=ref_type,
            qty=-take,
            ref_type=ref_type,
            ref_id=ref_id,
        )
        db.add(log)

        consumed.append({
            "batch_id": batch.id,
            "lot_no": batch.lot_no,
            "qty": take,
            "cost_price": batch.cost_price,
        })

    db.flush()
    logger.info("fifo_consumed", material_id=material_id, qty=qty, batches=len(consumed))
    return consumed


def get_inventory_logs(
    db: Session,
    material_id: int | None = None,
    change_type: str | None = None,
    page: int = 1,
    page_size: int = 50,
) -> tuple[list[dict], int]:
    """库存流水查询"""
    q = db.query(InventoryLog)
    if material_id:
        q = q.filter(InventoryLog.material_id == material_id)
    if change_type:
        q = q.filter(InventoryLog.change_type == change_type)

    total = q.count()
    logs = q.order_by(InventoryLog.created_at.desc()).offset((page - 1) * page_size).limit(page_size).all()

    # 批量查材料名称
    material_ids = list({log.material_id for log in logs})
    materials = db.query(Material).filter(Material.id.in_(material_ids)).all() if material_ids else []
    material_map = {m.id: m.name for m in materials}

    result = []
    for log in logs:
        result.append({
            "id": log.id,
            "material_id": log.material_id,
            "material_name": material_map.get(log.material_id, ""),
            "batch_id": log.batch_id,
            "lot_no": log.lot_no,
            "change_type": log.change_type,
            "qty": log.qty,
            "ref_type": log.ref_type,
            "ref_id": log.ref_id,
            "created_at": log.created_at.isoformat() if log.created_at else None,
        })
    return result, total


def get_batch_list(db: Session, material_id: int) -> list[dict]:
    """获取材料的批次列表（仅含剩余数量 > 0 的批次）"""
    batches = (
        db.query(InventoryBatch)
        .filter(InventoryBatch.material_id == material_id, InventoryBatch.qty > 0)
        .order_by(InventoryBatch.created_at)
        .all()
    )
    return [
        {
            "id": b.id,
            "lot_no": b.lot_no,
            "qty": b.qty,
            "cost_price": b.cost_price,
            "manufacturer": b.manufacturer,
            "expiry_date": b.expiry_date.isoformat() if b.expiry_date else None,
            "created_at": b.created_at.isoformat() if b.created_at else None,
        }
        for b in batches
    ]
