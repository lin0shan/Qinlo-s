"""发票管理 API"""

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.core.inventory.schemas import InvoiceCheck, InvoiceCreate, InvoiceUpdate
from app.core.inventory.services import invoice_service
from app.database import get_db

router = APIRouter(prefix="/api/v1/inventory", tags=["进销存-发票"])


@router.post("/invoices", status_code=201)
def create_invoice(data: InvoiceCreate, db: Session = Depends(get_db)):
    """创建发票（可关联采购单）"""
    invoice = invoice_service.create_invoice(db, data)
    return {"id": invoice.id, "message": "发票创建成功"}


@router.get("/invoices")
def list_invoices(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
):
    """发票列表（含差异计算）"""
    items, total = invoice_service.list_invoices(db, page, page_size)
    return {"items": items, "total": total, "page": page, "page_size": page_size}


@router.get("/invoices/{invoice_id}")
def get_invoice(invoice_id: int, db: Session = Depends(get_db)):
    """发票详情（含关联采购单 + 差异）"""
    detail = invoice_service.get_invoice(db, invoice_id)
    if not detail:
        raise HTTPException(404, detail="发票不存在")
    return detail


@router.put("/invoices/{invoice_id}")
def update_invoice(invoice_id: int, data: InvoiceUpdate, db: Session = Depends(get_db)):
    """编辑发票（仅待核对状态可编辑）"""
    try:
        invoice = invoice_service.update_invoice(db, invoice_id, data)
    except ValueError as e:
        raise HTTPException(400, detail=str(e))
    if not invoice:
        raise HTTPException(404, detail="发票不存在")
    return {"id": invoice.id, "message": "发票已更新"}


@router.post("/invoices/{invoice_id}/check")
def check_invoice(invoice_id: int, data: InvoiceCheck = InvoiceCheck(), db: Session = Depends(get_db)):
    """发票核对（计算差异并更新状态，差异需填写原因）"""
    try:
        result = invoice_service.check_invoice(db, invoice_id, data.diff_reason)
    except ValueError as e:
        raise HTTPException(400, detail=str(e))
    if not result:
        raise HTTPException(404, detail="发票不存在")
    if result.get("need_reason"):
        raise HTTPException(400, detail="差异 > 0.01，请填写差异原因")
    return result
