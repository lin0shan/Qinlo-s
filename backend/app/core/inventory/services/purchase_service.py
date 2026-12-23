"""采购单业务逻辑

采购单创建与入库分离：
- create_purchase_order: 仅创建单据 + 明细，状态=待入库
- inbound_purchase_order: 采购入库，对每个明细创建批次 + 写库存流水，状态=已入库
"""

from datetime import date, datetime

from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.core.inventory.models.purchase import PurchaseItem, PurchaseOrder
from app.core.inventory.schemas import PurchaseOrderCreate
from app.core.inventory.services import code_service, inventory_service
from app.logging import get_logger

logger = get_logger("operations")


def _generate_order_code(db: Session) -> str:
    """生成采购单编号：POYYYYMMDDxxx（3位序号）"""
    today_str = date.today().strftime("%Y%m%d")
    prefix = f"PO{today_str}"
    latest = (
        db.query(PurchaseOrder)
        .filter(PurchaseOrder.code.like(f"{prefix}%"))
        .order_by(PurchaseOrder.code.desc())
        .first()
    )
    seq = int(latest.code[10:]) + 1 if latest and latest.code else 1
    return f"{prefix}{seq:03d}"


def create_purchase_order(db: Session, data: PurchaseOrderCreate) -> PurchaseOrder:
    """创建采购单（仅创建单据，不入库）

    Args:
        db: 数据库会话
        data: 采购单创建数据

    Returns:
        创建的 PurchaseOrder
    """
    try:
        # 编号生成到落库需串行，避免并发下查最大值+1产生重复编号
        with code_service.code_transaction_lock():
            code = _generate_order_code(db)
            total = sum(item.qty * item.unit_price for item in data.items)
            order = PurchaseOrder(
                code=code,
                supplier_id=data.supplier_id,
                total_amount=total,
                status="待入库",
                remark=data.remark,
            )
            db.add(order)
            db.flush()

            for item_data in data.items:
                amount = item_data.qty * item_data.unit_price
                db.add(PurchaseItem(
                    purchase_order_id=order.id,
                    material_id=item_data.material_id,
                    lot_no=item_data.lot_no,
                    qty=item_data.qty,
                    unit_price=item_data.unit_price,
                    amount=amount,
                ))

            db.commit()
        db.refresh(order)
        logger.info("purchase_order_created", order_id=order.id, code=code, total_amount=total)
        return order
    except Exception:
        db.rollback()
        raise


def list_purchase_orders(db: Session, page: int = 1, page_size: int = 20):
    """采购单分页列表"""
    q = db.query(PurchaseOrder)
    total = q.count()
    items = (
        q.order_by(PurchaseOrder.created_at.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )

    result = []
    for o in items:
        result.append({
            "id": o.id,
            "code": o.code,
            "supplier_id": o.supplier_id,
            "supplier_name": o.supplier.name if o.supplier else "",
            "total_amount": o.total_amount,
            "status": o.status,
            "remark": o.remark,
            "items": [
                {
                    "id": i.id,
                    "material_id": i.material_id,
                    "material_name": i.material.name if i.material else "",
                    "lot_no": i.lot_no,
                    "qty": i.qty,
                    "unit_price": i.unit_price,
                    "amount": i.amount,
                }
                for i in o.items
            ],
            "created_at": o.created_at.isoformat() if o.created_at else None,
        })
    return result, total


def get_purchase_order(db: Session, order_id: int) -> dict | None:
    """采购单详情"""
    o = db.query(PurchaseOrder).filter(PurchaseOrder.id == order_id).first()
    if not o:
        return None
    return {
        "id": o.id,
        "code": o.code,
        "supplier_id": o.supplier_id,
        "supplier_name": o.supplier.name if o.supplier else "",
        "total_amount": o.total_amount,
        "status": o.status,
        "remark": o.remark,
        "items": [
            {
                "id": i.id,
                "material_id": i.material_id,
                "material_name": i.material.name if i.material else "",
                "lot_no": i.lot_no,
                "qty": i.qty,
                "unit_price": i.unit_price,
                "amount": i.amount,
            }
            for i in o.items
        ],
        "created_at": o.created_at.isoformat() if o.created_at else None,
    }


def inbound_purchase_order(db: Session, order_id: int) -> PurchaseOrder:
    """采购入库：对每个明细创建批次 + 写库存流水

    Args:
        db: 数据库会话
        order_id: 采购单 ID

    Returns:
        入库后的 PurchaseOrder

    Raises:
        HTTPException: 采购单不存在或状态非"待入库"
    """
    try:
        order = db.query(PurchaseOrder).filter(PurchaseOrder.id == order_id).first()
        if not order:
            raise HTTPException(404, detail="采购单不存在")
        if order.status != "待入库":
            raise HTTPException(400, detail=f"采购单状态为{order.status}，无法入库")

        for item in order.items:
            inventory_service.create_batch(
                db,
                material_id=item.material_id,
                lot_no=item.lot_no,
                qty=item.qty,
                cost_price=item.unit_price,
                ref_type="采购入库",
                ref_id=order.id,
            )

        order.status = "已入库"
        order.actual_date = datetime.now()
        db.commit()
        db.refresh(order)
        logger.info("purchase_inbound", order_id=order.id, code=order.code, items_count=len(order.items))
        return order
    except Exception:
        db.rollback()
        raise
