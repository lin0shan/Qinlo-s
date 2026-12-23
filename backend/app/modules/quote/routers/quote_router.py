"""报价单管理 API"""

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.modules.quote.schemas import QuoteCreate, QuoteStatusUpdate, QuoteUpdate
from app.modules.quote.services import convert_service, quote_service

router = APIRouter(prefix="/api/v1/quote", tags=["报价分析"])


@router.get("/quotes")
def list_quotes(
    status: str = Query(None, description="状态筛选"),
    keyword: str = Query(None, description="搜索编号/客户"),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
):
    """报价单列表"""
    items, total = quote_service.list_quotes(db, status, keyword, page, page_size)
    return {"items": items, "total": total, "page": page, "page_size": page_size}


@router.get("/quotes/{quote_id}")
def get_quote(quote_id: int, db: Session = Depends(get_db)):
    """报价单详情"""
    detail = quote_service.get_quote_detail(db, quote_id)
    if not detail:
        raise HTTPException(404, detail="报价单不存在")
    return detail


@router.post("/quotes", status_code=201)
def create_quote(data: QuoteCreate, db: Session = Depends(get_db)):
    """创建报价单"""
    quote = quote_service.create_quote(db, data)
    return {"id": quote.id, "code": quote.code, "message": "报价单创建成功"}


@router.put("/quotes/{quote_id}")
def update_quote(quote_id: int, data: QuoteUpdate, db: Session = Depends(get_db)):
    """更新报价单"""
    try:
        quote = quote_service.update_quote(db, quote_id, data)
        if not quote:
            raise HTTPException(404, detail="报价单不存在")
        return {"message": "更新成功"}
    except ValueError as e:
        raise HTTPException(400, detail=str(e))


@router.delete("/quotes/{quote_id}")
def delete_quote(quote_id: int, db: Session = Depends(get_db)):
    """删除报价单"""
    success = quote_service.delete_quote(db, quote_id)
    if not success:
        raise HTTPException(404, detail="报价单不存在")
    return {"message": "删除成功"}


@router.post("/quotes/{quote_id}/status")
def update_quote_status(quote_id: int, data: QuoteStatusUpdate, db: Session = Depends(get_db)):
    """状态流转"""
    try:
        quote_service.update_status(db, quote_id, data)
        return {"message": "状态更新成功"}
    except ValueError as e:
        raise HTTPException(400, detail=str(e))


@router.post("/quotes/{quote_id}/convert")
def convert_to_work_order(quote_id: int, db: Session = Depends(get_db)):
    """报价转工单"""
    try:
        work_order = convert_service.convert_quote_to_work_order(db, quote_id)
        return {
            "work_order_id": work_order.id,
            "work_order_code": work_order.code,
            "message": "报价已转化为工单",
        }
    except ValueError as e:
        raise HTTPException(400, detail=str(e))
