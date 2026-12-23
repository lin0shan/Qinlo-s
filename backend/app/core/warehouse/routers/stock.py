"""实时库存、盘点与调拨 API。"""
from fastapi import APIRouter, Depends, HTTPException, Query, Request
from sqlalchemy.orm import Session

from app.core.warehouse import schemas
from app.core.warehouse.helpers import actor_label, get_actor
from app.core.warehouse.services import stock_service
from app.database import get_db

router = APIRouter(prefix="/api/v1/warehouse", tags=["仓储-库存"])


@router.get("/stock")
def query_stock(
    material_id: int | None = None,
    warehouse_id: int | None = None,
    location_id: int | None = None,
    db: Session = Depends(get_db),
):
    """实时库存查询"""
    return stock_service.query_stock(db, material_id, warehouse_id, location_id)


@router.get("/stock-logs")
def list_stock_logs(
    material_id: int | None = None,
    change_type: str | None = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=100),
    db: Session = Depends(get_db),
):
    """库存流水"""
    items, total = stock_service.get_logs(db, material_id, change_type, page, page_size)
    return {"items": items, "total": total, "page": page, "page_size": page_size}


@router.get("/stock-counts")
def list_counts(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
):
    """盘点单列表"""
    items, total = stock_service.list_counts(db, page, page_size)
    return {"items": items, "total": total, "page": page, "page_size": page_size}


@router.post("/stock-counts", status_code=201)
def create_count(data: schemas.StockCountCreate, request: Request, db: Session = Depends(get_db)):
    """创建盘点单"""
    try:
        return stock_service.create_count(db, data, actor_label(get_actor(request)))
    except ValueError as exc:
        raise HTTPException(400, detail=str(exc)) from exc


@router.get("/stock-counts/{count_id}")
def get_count(count_id: int, db: Session = Depends(get_db)):
    """盘点单详情"""
    detail = stock_service.get_count(db, count_id)
    if not detail:
        raise HTTPException(404, detail="盘点单不存在")
    return detail


@router.post("/stock-counts/{count_id}/record")
def record_count(count_id: int, data: schemas.StockCountRecordIn, db: Session = Depends(get_db)):
    """录入实盘数量"""
    try:
        return stock_service.record_count(db, count_id, data)
    except ValueError as exc:
        raise HTTPException(400, detail=str(exc)) from exc


@router.post("/stock-counts/{count_id}/finish")
def finish_count(count_id: int, request: Request, db: Session = Depends(get_db)):
    """完成盘点并写差异流水"""
    try:
        return stock_service.finish_count(db, count_id, actor_label(get_actor(request)))
    except ValueError as exc:
        raise HTTPException(400, detail=str(exc)) from exc


@router.get("/stock-transfers")
def list_transfers(db: Session = Depends(get_db)):
    """调拨单列表"""
    return {"items": stock_service.list_transfers(db)}


@router.post("/stock-transfers", status_code=201)
def create_transfer(data: schemas.TransferIn, request: Request, db: Session = Depends(get_db)):
    """库位调拨"""
    try:
        return stock_service.transfer(db, data, actor_label(get_actor(request)))
    except ValueError as exc:
        raise HTTPException(400, detail=str(exc)) from exc
