"""供应商令牌模型

一单一令牌，绑定供应商与单据，7 天有效，可撤销。
"""
from datetime import datetime

from sqlalchemy import Column, DateTime, Integer, String

from app.database import Base


class SupplierToken(Base):
    """供应商访问令牌"""
    __tablename__ = "supplier_token"

    id = Column(Integer, primary_key=True, autoincrement=True)
    token = Column(String(64), nullable=False, unique=True, index=True, comment="随机令牌")
    supplier_id = Column(Integer, nullable=False, comment="供应商 ID")
    doc_type = Column(String(50), nullable=False, comment="单据类型（如 purchase_plan）")
    doc_id = Column(Integer, nullable=False, comment="单据 ID")
    expires_at = Column(DateTime, nullable=False, comment="过期时间")
    revoked = Column(Integer, default=0, comment="是否撤销：0 否 1 是")
    sent_at = Column(DateTime, nullable=True, comment="采购人员标记已发送时间")
    created_at = Column(DateTime, default=datetime.now)
