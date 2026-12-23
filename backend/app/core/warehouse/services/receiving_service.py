"""扫码入库 GRN 业务服务。

支持从采购订单继承明细、扫码累加、错料/多送/少送异常、审核过账与库存流水。
"""
from datetime import date, datetime

from sqlalchemy.orm import Session

from app.core.ai_data.models.data_chain import EntityStatusLog
from app.core.inventory.models.material import Material
from app.core.inventory.models.purchase import PurchaseOrder
from app.core.inventory.models.warehouse import Warehouse
from app.core.inventory.services import inventory_service
from app.core.warehouse.models.receiving import (
    GoodsReceiptItem,
    GoodsReceiptNote,
    InboundException,
    ScanRecord,
)
from app.core.warehouse.schemas import GRNCreate, ManualInboundIn, ScanIn
from app.core.warehouse.services import barcode_service, warehouse_service
from app.logging import get_logger

logger = get_logger("operations")


def _generate_grn_code(db: Session) -> str:
    """生成入库单编号：GRNYYYYMMDDxxx"""
    prefix = f"GRN{date.today().strftime('%Y%m%d')}"
    latest = (
        db.query(GoodsReceiptNote)
        .filter(GoodsReceiptNote.code.like(f"{prefix}%"))
        .order_by(GoodsReceiptNote.code.desc())
        .first()
    )
    seq = int(latest.code[11:]) + 1 if latest and latest.code else 1
    return f"{prefix}{seq:03d}"


def grn_to_dict(db: Session, grn: GoodsReceiptNote) -> dict:
    """入库单转字典"""
    items = db.query(GoodsReceiptItem).filter(GoodsReceiptItem.grn_id == grn.id).all()
    exceptions = db.query(InboundException).filter(InboundException.grn_id == grn.id).all()
    scans = db.query(ScanRecord).filter(ScanRecord.grn_id == grn.id).order_by(ScanRecord.created_at).all()
    warehouse = db.query(Warehouse).filter(Warehouse.id == grn.warehouse_id).first() if grn.warehouse_id else None
    return {
        "id": grn.id,
        "code": grn.code,
        "purchase_order_id": grn.purchase_order_id,
        "supplier_id": grn.supplier_id,
        "warehouse_id": grn.warehouse_id,
        "warehouse_name": warehouse.name if warehouse else "",
        "status": grn.status,
        "operator": grn.operator,
        "remark": grn.remark,
        "posted_at": grn.posted_at.isoformat() if grn.posted_at else None,
        "items": [
            {
                "id": item.id,
                "material_id": item.material_id,
                "material_name": item.material.name if item.material else "",
                "planned_qty": item.planned_qty,
                "received_qty": item.received_qty,
                "location_id": item.location_id,
                "lot_no": item.lot_no,
                "status": item.status,
            }
            for item in items
        ],
        "exceptions": [
            {
                "id": exc.id,
                "exception_type": exc.exception_type,
                "qty": exc.qty,
                "reason": exc.reason,
                "status": exc.status,
            }
            for exc in exceptions
        ],
        "scan_count": len(scans),
        "created_at": grn.created_at.isoformat() if grn.created_at else None,
    }


def create_grn(db: Session, data: GRNCreate, operator: str) -> dict:
    """从采购订单创建 GRN"""
    order = db.query(PurchaseOrder).filter(PurchaseOrder.id == data.purchase_order_id).first()
    if not order:
        raise ValueError("采购订单不存在")
    existing = (
        db.query(GoodsReceiptNote)
        .filter(
            GoodsReceiptNote.purchase_order_id == order.id,
            GoodsReceiptNote.status != "已取消",
        )
        .first()
    )
    if existing:
        raise ValueError(f"采购订单已存在入库单 {existing.code}")

    grn = GoodsReceiptNote(
        code=_generate_grn_code(db),
        purchase_order_id=order.id,
        supplier_id=order.supplier_id,
        warehouse_id=data.warehouse_id,
        status="待扫码",
        operator=operator,
        remark=data.remark,
    )
    db.add(grn)
    db.flush()

    for item in order.items:
        db.add(GoodsReceiptItem(
            grn_id=grn.id,
            material_id=item.material_id,
            planned_qty=item.qty,
            received_qty=0,
            lot_no=item.lot_no,
            unit_price=item.unit_price,
            status="待入库",
        ))

    db.add(EntityStatusLog(
        entity_type="goods_receipt_note",
        entity_id=grn.id,
        from_status=None,
        to_status="待扫码",
        operator=operator,
    ))
    db.commit()
    db.refresh(grn)
    logger.info("grn_created", grn_id=grn.id, code=grn.code, order_id=order.id)
    return grn_to_dict(db, grn)


def _add_exception(
    db: Session,
    grn: GoodsReceiptNote,
    material_id: int | None,
    exception_type: str,
    qty: int,
    reason: str,
) -> InboundException:
    """创建入库异常（不提交事务）"""
    exception = InboundException(
        grn_id=grn.id,
        material_id=material_id,
        exception_type=exception_type,
        qty=qty,
        reason=reason,
        status="待处理",
    )
    db.add(exception)
    return exception


def _apply_scan(
    db: Session,
    grn: GoodsReceiptNote,
    material_id: int,
    qty: int,
    location_code: str | None,
    client_op_id: str,
    raw_payload: str,
    source: str,
    operator: str,
) -> dict:
    """扫码或手工录入的公共逻辑"""
    duplicate = db.query(ScanRecord).filter(ScanRecord.client_op_id == client_op_id).first()
    if duplicate:
        return {"duplicate": True, "scan_id": duplicate.id, "message": "该操作已同步，已忽略重复提交"}

    material = db.query(Material).filter(Material.id == material_id).first()
    if not material:
        raise ValueError("物料不存在")
    location = warehouse_service.get_location_by_code(db, location_code) if location_code else None
    if location_code and not location:
        raise ValueError(f"库位 {location_code} 不存在")

    item = (
        db.query(GoodsReceiptItem)
        .filter(GoodsReceiptItem.grn_id == grn.id, GoodsReceiptItem.material_id == material_id)
        .first()
    )
    exception_info = None
    if not item:
        _add_exception(db, grn, material_id, "错料", qty, f"物料 {material.code} 不在采购订单明细中")
        exception_info = "错料"
    else:
        new_qty = item.received_qty + qty
        if new_qty > item.planned_qty:
            over_qty = new_qty - item.planned_qty
            _add_exception(db, grn, material_id, "多送", over_qty, f"扫码数量超过计划数量 {over_qty}")
            exception_info = "多送"
        item.received_qty = new_qty
        item.status = "异常" if exception_info else "待入库"
        if location:
            item.location_id = location.id
        if not item.lot_no:
            item.lot_no = f"GRN{grn.code}-{item.id}"

    scan = ScanRecord(
        grn_id=grn.id,
        client_op_id=client_op_id,
        material_id=material_id,
        location_id=location.id if location else None,
        qty=qty,
        source=source,
        raw_payload=raw_payload,
        operator=operator,
    )
    db.add(scan)
    db.flush()

    items = db.query(GoodsReceiptItem).filter(GoodsReceiptItem.grn_id == grn.id).all()
    total_received = sum(i.received_qty for i in items)
    total_planned = sum(i.planned_qty for i in items)
    if total_received > 0:
        grn.status = "已入库" if total_received >= total_planned else "部分入库"

    db.commit()
    logger.info("grn_scan_recorded", grn_id=grn.id, material_id=material_id, qty=qty, duplicate=False)
    return {
        "duplicate": False,
        "scan_id": scan.id,
        "exception": exception_info,
        "received_qty": item.received_qty if item else 0,
        "grn_status": grn.status,
    }


def scan_item(db: Session, grn_id: int, data: ScanIn, operator: str) -> dict:
    """扫码物料码累加到 GRN"""
    grn = db.query(GoodsReceiptNote).filter(GoodsReceiptNote.id == grn_id).first()
    if not grn:
        raise ValueError("入库单不存在")
    if grn.status in ("已过账", "已取消"):
        raise ValueError(f"入库单状态为{grn.status}，无法扫码")
    identified = barcode_service.identify(db, data.payload)
    if identified["kind"] != "物料" or not identified.get("material_id"):
        raise ValueError(f"扫码内容不是有效物料码：{identified['value']}")
    return _apply_scan(
        db,
        grn,
        identified["material_id"],
        data.qty,
        data.location_code,
        data.client_op_id,
        data.payload,
        "扫码",
        operator,
    )


def manual_inbound(db: Session, grn_id: int, data: ManualInboundIn, operator: str) -> dict:
    """无码物料兜底录入"""
    grn = db.query(GoodsReceiptNote).filter(GoodsReceiptNote.id == grn_id).first()
    if not grn:
        raise ValueError("入库单不存在")
    if grn.status in ("已过账", "已取消"):
        raise ValueError(f"入库单状态为{grn.status}，无法录入")
    result = _apply_scan(
        db,
        grn,
        data.material_id,
        data.qty,
        data.location_code,
        data.client_op_id,
        f"MANUAL:{data.material_id}",
        "手工",
        operator,
    )
    item = (
        db.query(GoodsReceiptItem)
        .filter(GoodsReceiptItem.grn_id == grn_id, GoodsReceiptItem.material_id == data.material_id)
        .first()
    )
    if item:
        item.lot_no = data.lot_no or item.lot_no
        if data.remark:
            item.remark = data.remark
        db.commit()
    return result


def post_grn(db: Session, grn_id: int, operator: str) -> dict:
    """审核过账：创建库存批次与流水"""
    grn = db.query(GoodsReceiptNote).filter(GoodsReceiptNote.id == grn_id).first()
    if not grn:
        raise ValueError("入库单不存在")
    if grn.status in ("已过账", "已取消"):
        raise ValueError(f"入库单状态为{grn.status}，无法过账")

    items = db.query(GoodsReceiptItem).filter(GoodsReceiptItem.grn_id == grn.id).all()
    posted = 0
    for item in items:
        if item.status == "已入库" or item.received_qty <= 0:
            continue
        inventory_service.create_batch(
            db,
            material_id=item.material_id,
            lot_no=item.lot_no or f"GRN{grn.code}-{item.id}",
            qty=item.received_qty,
            cost_price=item.unit_price,
            location_id=item.location_id,
            ref_type="采购入库",
            ref_id=grn.id,
        )
        item.status = "已入库"
        posted += 1
        if item.received_qty < item.planned_qty:
            _add_exception(
                db,
                grn,
                item.material_id,
                "少送",
                item.planned_qty - item.received_qty,
                f"计划 {item.planned_qty}，实收 {item.received_qty}",
            )

    if posted == 0:
        raise ValueError("入库单无可过账明细")

    old_status = grn.status
    grn.status = "已过账"
    grn.posted_at = datetime.now()
    order = db.query(PurchaseOrder).filter(PurchaseOrder.id == grn.purchase_order_id).first()
    if order:
        order.status = "已入库"
        # 同步实际到货日，作为按月对账取数依据（与采购入库路径口径一致）
        if order.actual_date is None:
            order.actual_date = grn.posted_at
    db.add(EntityStatusLog(
        entity_type="goods_receipt_note",
        entity_id=grn.id,
        from_status=old_status,
        to_status="已过账",
        operator=operator,
    ))
    db.commit()
    db.refresh(grn)
    logger.info("grn_posted", grn_id=grn.id, posted_items=posted)
    return grn_to_dict(db, grn)


def handle_exception(db: Session, exception_id: int, status: str, operator: str, note: str) -> dict:
    """处理入库异常"""
    if status not in ("已处理", "已忽略"):
        raise ValueError("异常状态仅支持已处理/已忽略")
    exception = db.query(InboundException).filter(InboundException.id == exception_id).first()
    if not exception:
        raise ValueError("异常单不存在")
    if exception.status != "待处理":
        raise ValueError(f"异常单状态为{exception.status}，无法处理")
    exception.status = status
    exception.handled_by = operator
    exception.handled_at = datetime.now()
    if note:
        exception.reason = f"{exception.reason}；处理说明：{note}"
    db.commit()
    db.refresh(exception)
    return {
        "id": exception.id,
        "status": exception.status,
        "exception_type": exception.exception_type,
    }


def list_grns(db: Session, page: int = 1, page_size: int = 20) -> tuple[list[dict], int]:
    """入库单分页列表"""
    q = db.query(GoodsReceiptNote)
    total = q.count()
    items = (
        q.order_by(GoodsReceiptNote.created_at.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )
    return [grn_to_dict(db, item) for item in items], total


def get_grn(db: Session, grn_id: int) -> dict | None:
    """入库单详情"""
    grn = db.query(GoodsReceiptNote).filter(GoodsReceiptNote.id == grn_id).first()
    return grn_to_dict(db, grn) if grn else None


def list_exceptions(db: Session, status: str | None = None) -> list[dict]:
    """入库异常列表"""
    q = db.query(InboundException)
    if status:
        q = q.filter(InboundException.status == status)
    return [
        {
            "id": item.id,
            "grn_id": item.grn_id,
            "material_id": item.material_id,
            "exception_type": item.exception_type,
            "qty": item.qty,
            "reason": item.reason,
            "status": item.status,
            "handled_by": item.handled_by,
            "created_at": item.created_at.isoformat() if item.created_at else None,
        }
        for item in q.order_by(InboundException.created_at.desc()).all()
    ]
