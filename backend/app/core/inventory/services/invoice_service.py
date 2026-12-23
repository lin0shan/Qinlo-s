"""发票业务逻辑

创建发票时可关联采购单（批量更新 purchase_order.invoice_id）。
核对逻辑在 2B.2 中实现（check_invoice）。
"""


from sqlalchemy.orm import Session

from app.core.inventory.models.invoice import Invoice
from app.core.inventory.models.purchase import PurchaseOrder
from app.core.inventory.schemas import InvoiceCreate, InvoiceUpdate
from app.logging import get_logger

logger = get_logger("operations")

# 差异阈值：|差异| > 此值视为核对异常
DIFF_THRESHOLD = 0.01


def create_invoice(db: Session, data: InvoiceCreate) -> Invoice:
    """创建发票 + 关联采购单

    Args:
        db: 数据库会话
        data: 发票创建数据（含 purchase_order_ids）

    Returns:
        创建的 Invoice
    """
    try:
        invoice = Invoice(
            invoice_no=data.invoice_no,
            supplier_id=data.supplier_id,
            invoice_date=data.invoice_date,
            tax_amount=data.tax_amount,
            total_with_tax=data.total_with_tax,
            status="待核对",
            remark=data.remark,
        )
        db.add(invoice)
        db.flush()

        # 关联采购单
        if data.purchase_order_ids:
            orders = (
                db.query(PurchaseOrder)
                .filter(PurchaseOrder.id.in_(data.purchase_order_ids))
                .all()
            )
            for order in orders:
                order.invoice_id = invoice.id

        db.commit()
        db.refresh(invoice)
        logger.info("invoice_created", invoice_id=invoice.id, invoice_no=data.invoice_no,
                     linked_orders=len(data.purchase_order_ids))
        return invoice
    except Exception:
        db.rollback()
        raise


def list_invoices(db: Session, page: int = 1, page_size: int = 20):
    """发票分页列表（含差异计算）"""
    q = db.query(Invoice)
    total = q.count()
    items = (
        q.order_by(Invoice.created_at.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )

    result = []
    for inv in items:
        orders = (
            db.query(PurchaseOrder)
            .filter(PurchaseOrder.invoice_id == inv.id)
            .all()
        )
        orders_total = sum(o.total_amount for o in orders)
        diff = inv.total_with_tax - orders_total

        result.append({
            "id": inv.id,
            "invoice_no": inv.invoice_no,
            "supplier_id": inv.supplier_id,
            "supplier_name": inv.supplier.name if inv.supplier else "",
            "invoice_date": inv.invoice_date.isoformat() if inv.invoice_date else None,
            "tax_amount": inv.tax_amount,
            "total_with_tax": inv.total_with_tax,
            "status": inv.status,
            "remark": inv.remark,
            "diff": round(diff, 2),
            "purchase_orders": [
                {"id": o.id, "code": o.code, "total_amount": o.total_amount, "status": o.status}
                for o in orders
            ],
            "created_at": inv.created_at.isoformat() if inv.created_at else None,
        })
    return result, total


def get_invoice(db: Session, invoice_id: int) -> dict | None:
    """发票详情（含关联采购单 + 差异计算）"""
    inv = db.query(Invoice).filter(Invoice.id == invoice_id).first()
    if not inv:
        return None

    orders = (
        db.query(PurchaseOrder)
        .filter(PurchaseOrder.invoice_id == inv.id)
        .all()
    )
    orders_total = sum(o.total_amount for o in orders)
    diff = inv.total_with_tax - orders_total

    return {
        "id": inv.id,
        "invoice_no": inv.invoice_no,
        "supplier_id": inv.supplier_id,
        "supplier_name": inv.supplier.name if inv.supplier else "",
        "invoice_date": inv.invoice_date.isoformat() if inv.invoice_date else None,
        "tax_amount": inv.tax_amount,
        "total_with_tax": inv.total_with_tax,
        "status": inv.status,
        "remark": inv.remark,
        "diff": round(diff, 2),
        "purchase_orders": [
            {"id": o.id, "code": o.code, "total_amount": o.total_amount, "status": o.status}
            for o in orders
        ],
        "created_at": inv.created_at.isoformat() if inv.created_at else None,
    }


def check_invoice(db: Session, invoice_id: int, diff_reason: str = "") -> dict | None:
    """发票核对：计算差异并更新状态

    差异 = 发票.total_with_tax - SUM(关联采购单.total_amount)
    |差异| <= 0.01 → 状态改"已核对"（无差异）
    |差异| > 0.01 → 需提供差异原因，标记"已核对"（有差异）

    Returns:
        含差异值和核对结果的字典，发票不存在返回 None
    """
    try:
        inv = db.query(Invoice).filter(Invoice.id == invoice_id).first()
        if not inv:
            return None

        if inv.status == "已核对":
            raise ValueError("发票已核对，不可重复核对")

        orders = (
            db.query(PurchaseOrder)
            .filter(PurchaseOrder.invoice_id == inv.id)
            .all()
        )
        orders_total = sum(o.total_amount for o in orders)
        diff = inv.total_with_tax - orders_total

        # 差异 > 阈值时检查是否提供了原因
        if abs(diff) > DIFF_THRESHOLD and not diff_reason.strip():
            return {
                "id": inv.id,
                "invoice_no": inv.invoice_no,
                "total_with_tax": inv.total_with_tax,
                "orders_total": round(orders_total, 2),
                "diff": round(diff, 2),
                "status": inv.status,
                "need_reason": True,
            }

        inv.status = "已核对"
        if abs(diff) > DIFF_THRESHOLD:
            inv.diff_reason = diff_reason.strip()

        db.commit()
        db.refresh(inv)

        result = {
            "id": inv.id,
            "invoice_no": inv.invoice_no,
            "total_with_tax": inv.total_with_tax,
            "orders_total": round(orders_total, 2),
            "diff": round(diff, 2),
            "status": inv.status,
            "diff_reason": inv.diff_reason,
        }
        logger.info("invoice_checked", invoice_id=inv.id, diff=round(diff, 2), status=inv.status)
        return result
    except Exception:
        db.rollback()
        raise


def update_invoice(db: Session, invoice_id: int, data: InvoiceUpdate) -> Invoice | None:
    """编辑发票：更新发票信息 + 重新关联采购单

    仅"待核对"状态的发票可编辑。
    """
    try:
        inv = db.query(Invoice).filter(Invoice.id == invoice_id).first()
        if not inv:
            return None

        if inv.status == "已核对":
            raise ValueError("发票已核对，不可编辑")

        if data.invoice_no is not None:
            inv.invoice_no = data.invoice_no
        if data.supplier_id is not None:
            inv.supplier_id = data.supplier_id
        if data.invoice_date is not None:
            inv.invoice_date = data.invoice_date
        if data.tax_amount is not None:
            inv.tax_amount = data.tax_amount
        if data.total_with_tax is not None:
            inv.total_with_tax = data.total_with_tax
        if data.remark is not None:
            inv.remark = data.remark
        if data.purchase_order_ids is not None:
            # 清除旧关联
            db.query(PurchaseOrder).filter(PurchaseOrder.invoice_id == inv.id).update(
                {PurchaseOrder.invoice_id: None}
            )
            # 建立新关联
            if data.purchase_order_ids:
                db.query(PurchaseOrder).filter(
                    PurchaseOrder.id.in_(data.purchase_order_ids)
                ).update({PurchaseOrder.invoice_id: inv.id}, synchronize_session=False)

        db.commit()
        db.refresh(inv)
        logger.info("invoice_updated", invoice_id=inv.id)
        return inv
    except Exception:
        db.rollback()
        raise
