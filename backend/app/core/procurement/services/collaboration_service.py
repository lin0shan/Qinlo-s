"""供应商令牌订单协同服务。

供应商侧只开放查看、接单、打印、发货和变更请求，所有动作均绑定令牌中的供应商身份。
"""
from datetime import datetime

from sqlalchemy.orm import Session

from app.core.inventory.models.purchase import PurchaseOrder
from app.core.procurement.schemas import ChangeRequestIn
from app.core.procurement.services import change_service, order_service
from app.core.supplier.models.supplier_token import SupplierToken
from app.core.supplier.services import token_service
from app.logging import get_logger

logger = get_logger("operations")


def issue_order_token(db: Session, order_id: int) -> SupplierToken:
    """内部：为采购单发放供应商令牌"""
    order = db.query(PurchaseOrder).filter(PurchaseOrder.id == order_id).first()
    if not order:
        raise ValueError("采购单不存在")
    if order.supplier_id is None:
        raise ValueError("采购单未指定供应商，无法发放令牌")
    record = token_service.create_token(db, order.supplier_id, "purchase_order", order_id)
    order_service.add_log(
        db,
        order_id,
        "令牌",
        "",
        "已发放",
        "供应商协同令牌",
        "system",
    )
    db.commit()
    logger.info("order_token_issued", order_id=order_id, token_id=record.id)
    return record


def _verify_order_context(db: Session, token: str) -> tuple[object, PurchaseOrder]:
    """校验令牌并确认订单供应商一致"""
    ctx = token_service.verify_token(db, token)
    if ctx is None:
        raise ValueError("令牌无效、已过期或已撤销")
    if ctx.doc_type != "purchase_order":
        raise ValueError("令牌类型与采购订单不匹配")
    order = db.query(PurchaseOrder).filter(PurchaseOrder.id == ctx.doc_id).first()
    if not order:
        raise ValueError("采购单不存在")
    if order.supplier_id != ctx.supplier_id:
        raise ValueError("供应商与采购单不匹配")
    return ctx, order


def supplier_order_view(db: Session, token: str) -> dict:
    """供应商查看订单（只读）"""
    _, order = _verify_order_context(db, token)
    detail = order_service.get_order(db, order.id)
    return detail


def supplier_accept(db: Session, token: str) -> dict:
    """供应商接单回执"""
    ctx, order = _verify_order_context(db, token)
    order.supplier_confirmed_at = datetime.now()
    order_service.change_status(
        db,
        order.id,
        "已接单",
        f"supplier:{ctx.supplier_id}",
        "供应商接单",
    )
    return supplier_order_view(db, token)


def supplier_print_label(db: Session, token: str) -> dict:
    """供应商打印订单标签"""
    ctx, order = _verify_order_context(db, token)
    if order.collab_status not in ("已下发", "已接单", "生产中"):
        raise ValueError(f"订单状态为{order.collab_status}，无法打印标签")
    order.label_printed_at = datetime.now()
    order_service.add_log(
        db,
        order.id,
        "打印",
        "",
        "标签已打印",
        "供应商打印标签",
        f"supplier:{ctx.supplier_id}",
    )
    db.commit()
    return supplier_order_view(db, token)


def supplier_ship(db: Session, token: str) -> dict:
    """供应商发货登记"""
    ctx, order = _verify_order_context(db, token)
    if order.collab_status not in ("已接单", "生产中"):
        raise ValueError(f"订单状态为{order.collab_status}，无法登记发货")
    order.supplier_shipped_at = datetime.now()
    order_service.change_status(
        db,
        order.id,
        "已发货",
        f"supplier:{ctx.supplier_id}",
        "供应商发货",
    )
    return supplier_order_view(db, token)


def supplier_submit_change(db: Session, token: str, data: ChangeRequestIn) -> dict:
    """供应商提交变更请求，不直接改单"""
    ctx, order = _verify_order_context(db, token)
    request = change_service.submit_change_request(db, order.id, ctx.supplier_id, data)
    return {"id": request.id, "status": request.status, "message": "变更请求已提交，等待采购方处理"}
