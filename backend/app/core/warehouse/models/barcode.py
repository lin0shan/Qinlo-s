"""条码规则模型。"""
from datetime import datetime

from sqlalchemy import Column, DateTime, Integer, String

from app.database import Base


class BarcodeRule(Base):
    """条码规则配置"""

    __tablename__ = "barcode_rule"

    id = Column(Integer, primary_key=True, autoincrement=True)
    code = Column(String(50), unique=True, nullable=False, comment="规则编码")
    prefix = Column(String(20), default="", comment="前缀")
    length = Column(Integer, default=8, comment="条码长度")
    check_digit = Column(Integer, default=0, comment="是否启用校验位：0 否、1 是")
    enabled = Column(Integer, default=1, comment="是否启用")
    created_at = Column(DateTime, default=datetime.now)
