"""订单变更请求服务。

供应商只提交变更请求，采购方接受后由系统修改订单正文并增加版本。
"""
from datetime import datetime

from sqlalchemy.orm import Session

from app.core.ai_data.models.data_chain import EntityStatusLog
from app.core.inventory.models.purchase import PurchaseItem, PurchaseOrder
from app.core.procurement.models.order_collab import OrderChangeRequest
from app.core.procurement.schemas import ChangeRequestActionIn, ChangeRequestIn
from app.core.procurement.services import order_service
from app.logging import get_logger

logger = get_logger("operations")


def submit_change_request(
    db: Session,
    order_id: int,
    supplier_id: int,
    data: ChangeRequestIn,
) -> OrderChangeRequest:
    """供应商提交变更请求，不直接修改订单"""
    order = db.query(PurchaseOrder).filter(PurchaseOrder.id == order_id).first()
    if not order:
        raise ValueError("采购单不存在")
    if order.supplier_id != supplier_id:
        raise ValueError("供应商与采购单不匹配")
    if data.request_type not in ("数量", "交期"):
        raise ValueError("变更类型仅支持数量/交期")
    if data.request_type == "数量" and data.material_id is None:
        raise ValueError("数量变更必须指定物料")
    if data.request_type == "数量" and data.requested_qty is None:
        raise ValueError("数量变更必须填写申请数量")
    if data.request_type == "交期" and data.requested_date is None:
        raise ValueError("交期变更必须填写申请交期")

    original_qty = None
    if data.material_id is not None:
        item = (
            db.query(PurchaseItem)
            .filter(PurchaseItem.purchase_order_id == order_id, PurchaseItem.material_id == data.material_id)
            .first()
        )
        original_qty = item.qty if item else None

    request = OrderChangeRequest(
        order_id=order_id,
        supplier_id=supplier_id,
        request_type=data.request_type,
        material_id=data.material_id,
        original_qty=original_qty,
        requested_qty=data.requested_qty,
        original_date=order.promised_date,
        requested_date=data.requested_date,
        reason=data.reason,
        status="待处理",
    )
    db.add(request)
    order_service.add_log(
        db,
        order_id,
        "变更请求",
        "",
        f"{data.request_type}变更",
        data.reason,
        f"supplier:{supplier_id}",
    )
    db.commit()
    db.refresh(request)
    logger.info("order_change_request_submitted", request_id=request.id, order_id=order_id)
    return request


def list_change_requests(db: Session) -> list[dict]:
    """变更请求列表"""
    items = db.query(OrderChangeRequest).order_by(OrderChangeRequest.created_at.desc()).all()
    return [
        {
            "id": item.id,
            "order_id": item.order_id,
            "order_code": item.order.code if item.order else "",
            "supplier_name": item.supplier.name if item.supplier else "",
            "request_type": item.request_type,
            "material_id": item.material_id,
            "original_qty": item.original_qty,
            "requested_qty": item.requested_qty,
            "original_date": item.original_date.isoformat() if item.original_date else None,
            "requested_date": item.requested_date.isoformat() if item.requested_date else None,
            "reason": item.reason,
            "status": item.status,
            "created_at": item.created_at.isoformat() if item.created_at else None,
        }
        for item in items
    ]


def handle_change_request(
    db: Session,
    request_id: int,
    operator: str,
    data: ChangeRequestActionIn,
) -> OrderChangeRequest:
    """采购方处理变更请求，接受后系统回写订单正文"""
    request = db.query(OrderChangeRequest).filter(OrderChangeRequest.id == request_id).first()
    if not request:
        raise ValueError("变更请求不存在")
    if request.status != "待处理":
        raise ValueError(f"变更请求状态为{request.status}，无法处理")

    request.handled_by = operator
    request.handled_at = datetime.now()

    if data.approved:
        order = db.query(PurchaseOrder).filter(PurchaseOrder.id == request.order_id).first()
        if not order:
            raise ValueError("采购单不存在")
        if request.request_type == "数量":
            item = (
                db.query(PurchaseItem)
                .filter(
                    PurchaseItem.purchase_order_id == order.id,
                    PurchaseItem.material_id == request.material_id,
                )
                .first()
            )
            if not item:
                raise ValueError("变更物料不在订单明细中")
            old_qty = item.qty
            item.qty = request.requested_qty
            item.amount = item.qty * item.unit_price
            order.total_amount = sum(line.qty * line.unit_price for line in order.items)
            order_service.add_log(
                db,
                order.id,
                "数量变更",
                old_qty,
                item.qty,
                data.comment,
                operator,
                "qty",
            )
        else:
            old_date = order.promised_date
            order.promised_date = request.requested_date
            order_service.add_log(
                db,
                order.id,
                "交期变更",
                old_date.isoformat() if old_date else "",
                request.requested_date.isoformat() if request.requested_date else "",
                data.comment,
                operator,
                "promised_date",
            )
        order.version += 1
        request.status = "已接受"
        db.add(EntityStatusLog(
            entity_type="purchase_order",
            entity_id=order.id,
            from_status=f"v{order.version - 1}",
            to_status=f"v{order.version}",
            operator=operator,
        ))
    else:
        request.status = "已拒绝"

    db.commit()
    db.refresh(request)
    logger.info("order_change_request_handled", request_id=request.id, status=request.status)
    return request
