"""采购单 API"""

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.core.inventory.schemas import PurchaseOrderCreate
from app.core.inventory.services import purchase_service
from app.database import get_db

router = APIRouter(prefix="/api/v1/inventory", tags=["进销存-采购"])


@router.post("/purchases", status_code=201)
def create_purchase_order(data: PurchaseOrderCreate, db: Session = Depends(get_db)):
    """创建采购单（仅创建单据，不入库）"""
    order = purchase_service.create_purchase_order(db, data)
    return {"id": order.id, "code": order.code, "message": "采购单创建成功"}


@router.get("/purchases")
def list_purchase_orders(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
):
    """采购单列表"""
    items, total = purchase_service.list_purchase_orders(db, page, page_size)
    return {"items": items, "total": total, "page": page, "page_size": page_size}


@router.get("/purchases/{order_id}")
def get_purchase_order(order_id: int, db: Session = Depends(get_db)):
    """采购单详情"""
    detail = purchase_service.get_purchase_order(db, order_id)
    if not detail:
        raise HTTPException(404, detail="采购单不存在")
    return detail


@router.post("/purchases/{order_id}/inbound")
def inbound_purchase_order(order_id: int, db: Session = Depends(get_db)):
    """采购入库（创建批次 + 写库存流水）"""
    order = purchase_service.inbound_purchase_order(db, order_id)
    return {"id": order.id, "code": order.code, "status": order.status, "message": "采购入库完成"}
