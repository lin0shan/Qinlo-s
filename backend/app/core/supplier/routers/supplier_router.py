"""供应商协同 API

内部端点：发放/撤销令牌、标记已发送（需内部认证）。
外部端点：令牌链接访问（白名单，无需登录），只提供只读数据与回执写入。
"""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.core.supplier.services import token_service
from app.database import get_db

router = APIRouter(prefix="/api/v1/supplier", tags=["供应商协同"])


class TokenIssueRequest(BaseModel):
    supplier_id: int
    doc_type: str
    doc_id: int


@router.post("/tokens", status_code=201)
def issue_token(data: TokenIssueRequest, db: Session = Depends(get_db)):
    """内部：为单据发放令牌（采购人员复制后微信发送）"""
    record = token_service.create_token(db, data.supplier_id, data.doc_type, data.doc_id)
    return {
        "token": record.token,
        "url": f"/api/v1/supplier/token/{record.token}",
        "expires_at": record.expires_at.isoformat(),
    }


@router.post("/tokens/{token}/sent")
def mark_sent(token: str, db: Session = Depends(get_db)):
    """内部：标记已通过微信发送"""
    if not token_service.mark_sent(db, token):
        raise HTTPException(404, detail="令牌不存在")
    return {"message": "已标记发送"}


@router.delete("/tokens/{token}")
def revoke_token(token: str, db: Session = Depends(get_db)):
    """内部：撤销令牌"""
    if not token_service.revoke_token(db, token):
        raise HTTPException(404, detail="令牌不存在")
    return {"message": "令牌已撤销"}


@router.get("/token/{token}")
def access_by_token(token: str, db: Session = Depends(get_db)):
    """外部：令牌链接访问，返回供应商身份上下文（白名单路径）"""
    ctx = token_service.verify_token(db, token)
    if ctx is None:
        raise HTTPException(401, detail="令牌无效、已过期或已撤销")
    return {
        "supplier_id": ctx.supplier_id,
        "doc_type": ctx.doc_type,
        "doc_id": ctx.doc_id,
        "source": ctx.source,
    }
