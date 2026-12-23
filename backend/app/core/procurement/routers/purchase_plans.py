"""采购计划单 API。"""
from fastapi import APIRouter, Depends, HTTPException, Query, Request
from sqlalchemy.orm import Session

from app.core.procurement import schemas
from app.core.procurement.helpers import actor_label, get_actor
from app.core.procurement.services import plan_service
from app.database import get_db

router = APIRouter(prefix="/api/v1/procurement", tags=["采购协同-计划"])


@router.post("/plans/generate-from-requests", status_code=201)
def generate_plan(data: schemas.PurchasePlanCreate, db: Session = Depends(get_db)):
    """从已批准请购单生成采购计划单"""
    try:
        return plan_service.create_from_requests(db, data)
    except ValueError as exc:
        raise HTTPException(400, detail=str(exc)) from exc


@router.get("/plans")
def list_plans(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
):
    """采购计划单列表"""
    items, total = plan_service.list_plans(db, page, page_size)
    return {"items": items, "total": total, "page": page, "page_size": page_size}


@router.get("/plans/{plan_id}")
def get_plan(plan_id: int, db: Session = Depends(get_db)):
    """采购计划单详情"""
    detail = plan_service.get_plan(db, plan_id)
    if not detail:
        raise HTTPException(404, detail="采购计划单不存在")
    return detail


@router.post("/plans/{plan_id}/issue")
def issue_plan(plan_id: int, request: Request, db: Session = Depends(get_db)):
    """计划单下发生成采购单"""
    actor_label(get_actor(request))
    try:
        return plan_service.issue_plan(db, plan_id)
    except ValueError as exc:
        raise HTTPException(400, detail=str(exc)) from exc
