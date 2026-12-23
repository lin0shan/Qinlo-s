"""对账单 API

内部端点：生成/列表/详情/调整项/差异处理/锁定/发送（需认证）。
外部端点：供应商令牌链接查看与确认（白名单放行，端点内校验令牌）。
"""
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.core.settlement import schemas
from app.core.settlement.models.reconciliation import ReconciliationStatement
from app.core.settlement.services import statement_service
from app.core.supplier.services import token_service
from app.database import get_db

router = APIRouter(prefix="/api/v1/settlement", tags=["对账与结算-对账单"])


@router.post("/statements/generate", status_code=201)
def generate_statements(data: schemas.StatementGenerateIn, db: Session = Depends(get_db)):
    """按月生成对账单（按供应商分组）"""
    return statement_service.generate_statements(db, data)


@router.get("/statements")
def list_statements(
    period: str | None = None,
    supplier_id: int | None = None,
    status: str | None = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
):
    """对账单列表"""
    items, total = statement_service.list_statements(db, period, supplier_id, status, page, page_size)
    return {"items": items, "total": total, "page": page, "page_size": page_size}


@router.get("/statements/{statement_id}")
def get_statement(statement_id: int, db: Session = Depends(get_db)):
    """对账单详情"""
    detail = statement_service.get_statement(db, statement_id)
    if not detail:
        raise HTTPException(404, detail="对账单不存在")
    return detail


@router.put("/statements/{statement_id}")
def update_statement(statement_id: int, data: schemas.StatementUpdateIn, db: Session = Depends(get_db)):
    """编辑对账单备注（锁定后拒绝）"""
    try:
        result = statement_service.update_statement(db, statement_id, data)
    except ValueError as e:
        raise HTTPException(400, detail=str(e))
    if not result:
        raise HTTPException(404, detail="对账单不存在")
    return result


@router.post("/statements/{statement_id}/adjustments", status_code=201)
def add_adjustment(statement_id: int, data: schemas.AdjustmentIn, db: Session = Depends(get_db)):
    """添加退货/扣款调整项"""
    try:
        result = statement_service.add_adjustment(db, statement_id, data)
    except ValueError as e:
        raise HTTPException(400, detail=str(e))
    if not result:
        raise HTTPException(404, detail="对账单不存在")
    return result


@router.post("/statements/{statement_id}/diff")
def handle_diff(statement_id: int, data: schemas.DiffHandleIn, db: Session = Depends(get_db)):
    """差异处理（录入发票金额与差异原因）"""
    try:
        result = statement_service.handle_diff(db, statement_id, data)
    except ValueError as e:
        raise HTTPException(400, detail=str(e))
    if not result:
        raise HTTPException(404, detail="对账单不存在")
    if result.get("need_reason"):
        raise HTTPException(400, detail=f"差异 {result['diff']} 超过 0.01 元，请填写差异原因")
    return result


@router.post("/statements/{statement_id}/lock")
def lock_statement(statement_id: int, db: Session = Depends(get_db)):
    """锁定对账单（锁定后不可修改）"""
    try:
        result = statement_service.lock_statement(db, statement_id)
    except ValueError as e:
        raise HTTPException(400, detail=str(e))
    if not result:
        raise HTTPException(404, detail="对账单不存在")
    return result


@router.post("/statements/{statement_id}/send")
def send_statement(statement_id: int, db: Session = Depends(get_db)):
    """发放令牌并标记已发送，返回微信链接"""
    statement = db.query(ReconciliationStatement).filter(ReconciliationStatement.id == statement_id).first()
    if not statement:
        raise HTTPException(404, detail="对账单不存在")
    try:
        result = statement_service.mark_sent(db, statement_id)
    except ValueError as e:
        raise HTTPException(400, detail=str(e))
    record = token_service.create_token(db, statement.supplier_id, "reconciliation_statement", statement.id)
    return {
        "statement": result,
        "token": record.token,
        "url": f"/api/v1/settlement/supplier/token/{record.token}",
        "expires_at": record.expires_at.isoformat(),
    }


# ===== 外部端点：供应商令牌链接（白名单放行，端点内校验令牌） =====

@router.get("/supplier/token/{token}")
def supplier_view_statement(token: str, db: Session = Depends(get_db)):
    """供应商通过令牌查看对账单（只读）"""
    ctx = token_service.verify_token(db, token)
    if ctx is None:
        raise HTTPException(401, detail="令牌无效、已过期或已撤销")
    if ctx.doc_type != "reconciliation_statement":
        raise HTTPException(403, detail="令牌不属于对账单")
    detail = statement_service.get_statement(db, ctx.doc_id)
    if not detail:
        raise HTTPException(404, detail="对账单不存在")
    # 供应商仅可见本供应商单据
    if detail["supplier_id"] != ctx.supplier_id:
        raise HTTPException(403, detail="无权访问该对账单")
    return detail


@router.post("/supplier/token/{token}/confirm")
def supplier_confirm_statement(token: str, db: Session = Depends(get_db)):
    """供应商通过令牌确认对账单（状态回写）"""
    ctx = token_service.verify_token(db, token)
    if ctx is None:
        raise HTTPException(401, detail="令牌无效、已过期或已撤销")
    if ctx.doc_type != "reconciliation_statement":
        raise HTTPException(403, detail="令牌不属于对账单")
    statement = db.query(ReconciliationStatement).filter(ReconciliationStatement.id == ctx.doc_id).first()
    if not statement:
        raise HTTPException(404, detail="对账单不存在")
    if statement.supplier_id != ctx.supplier_id:
        raise HTTPException(403, detail="无权确认该对账单")
    try:
        return statement_service.supplier_confirm(db, statement.id)
    except ValueError as e:
        raise HTTPException(400, detail=str(e))
