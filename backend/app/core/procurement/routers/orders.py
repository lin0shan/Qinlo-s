"""订单状态机、变更请求、到货与催货 API。"""
from fastapi import APIRouter, Depends, HTTPException, Query, Request
from sqlalchemy.orm import Session

from app.core.procurement import schemas
from app.core.procurement.helpers import actor_label, get_actor
from app.core.procurement.services import change_service, delivery_service, order_service
from app.database import get_db

router = APIRouter(prefix="/api/v1/procurement", tags=["采购协同-订单"])


@router.get("/orders/warnings")
def list_warnings(warn_days: int = Query(7, ge=0, le=90), db: Session = Depends(get_db)):
    """交期预警列表"""
    return {"items": delivery_service.list_warnings(db, warn_days)}


@router.get("/orders/reminders")
def list_reminders(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
):
    """催货台账"""
    items, total = order_service.list_reminders(db, page, page_size)
    return {"items": items, "total": total, "page": page, "page_size": page_size}


@router.get("/orders/change-requests")
def list_change_requests(db: Session = Depends(get_db)):
    """变更请求列表"""
    return {"items": change_service.list_change_requests(db)}


@router.post("/orders/change-requests/{request_id}/handle")
def handle_change_request(
    request_id: int,
    data: schemas.ChangeRequestActionIn,
    request: Request,
    db: Session = Depends(get_db),
):
    """采购方处理变更请求"""
    operator = actor_label(get_actor(request))
    try:
        result = change_service.handle_change_request(db, request_id, operator, data)
    except ValueError as exc:
        raise HTTPException(400, detail=str(exc)) from exc
    return {"id": result.id, "status": result.status}


@router.get("/orders")
def list_orders(
    collab_status: str | None = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
):
    """订单协同列表"""
    items, total = order_service.list_orders(db, collab_status, page, page_size)
    return {"items": items, "total": total, "page": page, "page_size": page_size}


@router.get("/orders/{order_id}")
def get_order(order_id: int, db: Session = Depends(get_db)):
    """订单协同详情"""
    detail = order_service.get_order(db, order_id)
    if not detail:
        raise HTTPException(404, detail="采购单不存在")
    return detail


@router.post("/orders/{order_id}/status")
def change_order_status(
    order_id: int,
    data: schemas.OrderStatusIn,
    request: Request,
    db: Session = Depends(get_db),
):
    """订单状态流转"""
    operator = actor_label(get_actor(request))
    try:
        order = order_service.change_status(db, order_id, data.status, operator, data.reason)
    except ValueError as exc:
        raise HTTPException(400, detail=str(exc)) from exc
    return {"id": order.id, "collab_status": order.collab_status, "version": order.version}


@router.post("/orders/{order_id}/deliveries", status_code=201)
def create_delivery(
    order_id: int,
    data: schemas.DeliveryIn,
    request: Request,
    db: Session = Depends(get_db),
):
    """登记分批到货"""
    operator = actor_label(get_actor(request))
    try:
        delivery = delivery_service.create_delivery(db, order_id, data, operator)
    except ValueError as exc:
        raise HTTPException(400, detail=str(exc)) from exc
    return {"id": delivery.id, "qty": delivery.qty, "message": "到货登记成功"}


@router.post("/orders/{order_id}/reminders", status_code=201)
def create_reminder(
    order_id: int,
    data: schemas.ReminderIn,
    request: Request,
    db: Session = Depends(get_db),
):
    """新增催货记录"""
    operator = actor_label(get_actor(request))
    try:
        reminder = delivery_service.create_reminder(db, order_id, data, operator)
    except ValueError as exc:
        raise HTTPException(400, detail=str(exc)) from exc
    return {"id": reminder.id, "message": "催货记录已保存"}
