"""供应商令牌订单协同 API。

外部端点位于 /supplier/token/*，中间件放行后由端点内部校验令牌与订单归属。
"""
from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.orm import Session

from app.core.procurement import schemas
from app.core.procurement.helpers import get_actor
from app.core.procurement.services import collaboration_service
from app.database import get_db

router = APIRouter(prefix="/api/v1/procurement", tags=["采购协同-供应商"])


@router.post("/orders/{order_id}/token", status_code=201)
def issue_order_token(order_id: int, request: Request, db: Session = Depends(get_db)):
    """内部：发放订单令牌"""
    get_actor(request)
    try:
        record = collaboration_service.issue_order_token(db, order_id)
    except ValueError as exc:
        raise HTTPException(400, detail=str(exc)) from exc
    return {
        "token": record.token,
        "url": f"/supplier/order/{record.token}",
        "api_url": f"/api/v1/procurement/supplier/token/{record.token}",
        "expires_at": record.expires_at.isoformat(),
    }


@router.get("/supplier/token/{token}")
def supplier_order_view(token: str, db: Session = Depends(get_db)):
    """外部：供应商查看订单"""
    try:
        return collaboration_service.supplier_order_view(db, token)
    except ValueError as exc:
        raise HTTPException(401, detail=str(exc)) from exc


@router.post("/supplier/token/{token}/accept")
def supplier_accept(token: str, db: Session = Depends(get_db)):
    """外部：供应商接单"""
    try:
        return collaboration_service.supplier_accept(db, token)
    except ValueError as exc:
        raise HTTPException(400, detail=str(exc)) from exc


@router.post("/supplier/token/{token}/print")
def supplier_print(token: str, db: Session = Depends(get_db)):
    """外部：供应商打印标签"""
    try:
        return collaboration_service.supplier_print_label(db, token)
    except ValueError as exc:
        raise HTTPException(400, detail=str(exc)) from exc


@router.post("/supplier/token/{token}/ship")
def supplier_ship(token: str, db: Session = Depends(get_db)):
    """外部：供应商发货登记"""
    try:
        return collaboration_service.supplier_ship(db, token)
    except ValueError as exc:
        raise HTTPException(400, detail=str(exc)) from exc


@router.post("/supplier/token/{token}/change-requests", status_code=201)
def supplier_change_request(
    token: str,
    data: schemas.ChangeRequestIn,
    db: Session = Depends(get_db),
):
    """外部：供应商提交变更请求"""
    try:
        return collaboration_service.supplier_submit_change(db, token, data)
    except ValueError as exc:
        raise HTTPException(400, detail=str(exc)) from exc

