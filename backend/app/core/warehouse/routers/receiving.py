"""扫码入库 API。"""
from fastapi import APIRouter, Depends, HTTPException, Query, Request
from sqlalchemy.orm import Session

from app.core.warehouse import schemas
from app.core.warehouse.helpers import actor_label, get_actor
from app.core.warehouse.services import receiving_service
from app.database import get_db

router = APIRouter(prefix="/api/v1/warehouse", tags=["仓储-扫码入库"])


@router.get("/grns")
def list_grns(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
):
    """入库单列表"""
    items, total = receiving_service.list_grns(db, page, page_size)
    return {"items": items, "total": total, "page": page, "page_size": page_size}


@router.post("/grns", status_code=201)
def create_grn(data: schemas.GRNCreate, request: Request, db: Session = Depends(get_db)):
    """从采购订单创建入库单"""
    try:
        return receiving_service.create_grn(db, data, actor_label(get_actor(request)))
    except ValueError as exc:
        raise HTTPException(400, detail=str(exc)) from exc


@router.get("/grns/{grn_id}")
def get_grn(grn_id: int, db: Session = Depends(get_db)):
    """入库单详情"""
    detail = receiving_service.get_grn(db, grn_id)
    if not detail:
        raise HTTPException(404, detail="入库单不存在")
    return detail


@router.post("/grns/{grn_id}/scan")
def scan_item(grn_id: int, data: schemas.ScanIn, request: Request, db: Session = Depends(get_db)):
    """扫码物料码累加"""
    try:
        return receiving_service.scan_item(db, grn_id, data, actor_label(get_actor(request)))
    except ValueError as exc:
        raise HTTPException(400, detail=str(exc)) from exc


@router.post("/grns/{grn_id}/manual")
def manual_inbound(grn_id: int, data: schemas.ManualInboundIn, request: Request, db: Session = Depends(get_db)):
    """无码物料兜底录入"""
    try:
        return receiving_service.manual_inbound(db, grn_id, data, actor_label(get_actor(request)))
    except ValueError as exc:
        raise HTTPException(400, detail=str(exc)) from exc


@router.post("/grns/{grn_id}/post")
def post_grn(grn_id: int, request: Request, db: Session = Depends(get_db)):
    """审核过账"""
    try:
        return receiving_service.post_grn(db, grn_id, actor_label(get_actor(request)))
    except ValueError as exc:
        raise HTTPException(400, detail=str(exc)) from exc


@router.get("/inbound-exceptions")
def list_exceptions(status: str | None = None, db: Session = Depends(get_db)):
    """入库异常列表"""
    return {"items": receiving_service.list_exceptions(db, status)}


@router.post("/inbound-exceptions/{exception_id}/handle")
def handle_exception(
    exception_id: int,
    data: schemas.ExceptionHandleIn,
    request: Request,
    db: Session = Depends(get_db),
):
    """处理入库异常"""
    try:
        return receiving_service.handle_exception(
            db, exception_id, data.status, actor_label(get_actor(request)), data.note
        )
    except ValueError as exc:
        raise HTTPException(400, detail=str(exc)) from exc
