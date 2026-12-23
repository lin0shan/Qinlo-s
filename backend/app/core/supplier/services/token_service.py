"""供应商令牌服务

负责令牌的生成、校验、撤销，以及供应商身份上下文构建。
身份来源（令牌 / 后期登录）在此抽象，业务层只依赖 SupplierContext。
"""
import secrets
from dataclasses import dataclass
from datetime import datetime, timedelta

from sqlalchemy.orm import Session

from app.core.supplier.models.supplier_token import SupplierToken
from app.logging import get_logger

logger = get_logger("operations")

TOKEN_TTL_DAYS = 7


@dataclass
class SupplierContext:
    """供应商身份上下文（令牌与登录渠道共用）"""
    supplier_id: int
    doc_type: str
    doc_id: int
    source: str  # token | account（后期登录渠道）


def create_token(db: Session, supplier_id: int, doc_type: str, doc_id: int) -> SupplierToken:
    """为单据生成令牌（一单一令牌，7 天有效）"""
    token = secrets.token_urlsafe(32)
    record = SupplierToken(
        token=token,
        supplier_id=supplier_id,
        doc_type=doc_type,
        doc_id=doc_id,
        expires_at=datetime.now() + timedelta(days=TOKEN_TTL_DAYS),
        revoked=0,
    )
    db.add(record)
    db.commit()
    db.refresh(record)
    logger.info("supplier_token_created", supplier_id=supplier_id, doc_type=doc_type, doc_id=doc_id)
    return record


def verify_token(db: Session, token: str) -> SupplierContext | None:
    """校验令牌，返回供应商身份上下文；无效返回 None"""
    record = db.query(SupplierToken).filter(SupplierToken.token == token).first()
    if record is None:
        return None
    if record.revoked:
        return None
    if record.expires_at < datetime.now():
        return None
    return SupplierContext(
        supplier_id=record.supplier_id,
        doc_type=record.doc_type,
        doc_id=record.doc_id,
        source="token",
    )


def revoke_token(db: Session, token: str) -> bool:
    """撤销令牌"""
    record = db.query(SupplierToken).filter(SupplierToken.token == token).first()
    if record is None:
        return False
    record.revoked = 1
    db.commit()
    logger.info("supplier_token_revoked", supplier_id=record.supplier_id)
    return True


def mark_sent(db: Session, token: str) -> bool:
    """采购人员标记已发送"""
    record = db.query(SupplierToken).filter(SupplierToken.token == token).first()
    if record is None:
        return False
    record.sent_at = datetime.now()
    db.commit()
    return True
