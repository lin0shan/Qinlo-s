"""付款申请 API（两级审批：部门负责人 → 总经理）"""
from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response
from sqlalchemy.orm import Session

from app.core.settlement import schemas
from app.core.settlement.services import payment_service, report_service
from app.database import get_db

router = APIRouter(prefix="/api/v1/settlement", tags=["对账与结算-付款"])


@router.post("/payments", status_code=201)
def create_payment(statement_id: int, data: schemas.PaymentCreateIn, request: Request, db: Session = Depends(get_db)):
    """从已锁定对账单生成付款申请（申请人取当前登录用户）"""
    user = getattr(request.state, "user", None)
    if not user:
        raise HTTPException(401, detail="未登录")
    try:
        result = payment_service.create_payment(
            db, statement_id, data,
            applicant_id=user["user_id"], org_id=user["org_id"],
        )
    except ValueError as e:
        raise HTTPException(400, detail=str(e))
    if not result:
        raise HTTPException(404, detail="对账单不存在")
    return result


@router.get("/payments")
def list_payments(
    status: str | None = None,
    supplier_id: int | None = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
):
    """付款申请列表"""
    items, total = payment_service.list_payments(db, status, supplier_id, page, page_size)
    return {"items": items, "total": total, "page": page, "page_size": page_size}


@router.get("/payments/{payment_id}")
def get_payment(payment_id: int, db: Session = Depends(get_db)):
    """付款申请详情"""
    detail = payment_service.get_payment(db, payment_id)
    if not detail:
        raise HTTPException(404, detail="付款申请不存在")
    return detail


@router.post("/payments/{payment_id}/approve")
def approve_payment(payment_id: int, data: schemas.PaymentApproveIn, request: Request, db: Session = Depends(get_db)):
    """审批动作（当前用户须为该级审批人）"""
    user = getattr(request.state, "user", None)
    if not user:
        raise HTTPException(401, detail="未登录")
    approver_id = user["user_id"]
    try:
        result = payment_service.approve_payment(db, payment_id, data, approver_id=approver_id)
    except ValueError as e:
        raise HTTPException(400, detail=str(e))
    if not result:
        raise HTTPException(404, detail="付款申请不存在")
    return result


@router.post("/payments/{payment_id}/execute")
def execute_payment(payment_id: int, data: schemas.PaymentExecuteIn, db: Session = Depends(get_db)):
    """付款执行登记"""
    try:
        result = payment_service.execute_payment(db, payment_id, data)
    except ValueError as e:
        raise HTTPException(400, detail=str(e))
    if not result:
        raise HTTPException(404, detail="付款申请不存在")
    return result


# ===== 应付台账与差异分析报表 =====

@router.get("/reports/payable-ledger")
def payable_ledger(period: str | None = None, db: Session = Depends(get_db)):
    """应付台账"""
    return {"items": report_service.payable_ledger(db, period)}


@router.get("/reports/difference-analysis")
def difference_analysis(period: str | None = None, db: Session = Depends(get_db)):
    """对账差异分析"""
    return {"items": report_service.difference_analysis(db, period)}


@router.get("/reports/export")
def export_report(period: str | None = None, db: Session = Depends(get_db)):
    """导出应付台账与差异分析 Excel"""
    content = report_service.export_ledger(db, period)
    return Response(
        content=content,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": "attachment; filename=settlement_report.xlsx"},
    )
