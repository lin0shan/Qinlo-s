"""合同数据模型

Contract: 合同（含甲乙双方、金额、期限、关联工单、附件）
"""
from datetime import datetime

from sqlalchemy import Column, DateTime, Float, ForeignKey, Integer, String, Text

from app.database import Base


class Contract(Base):
    """合同"""

    __tablename__ = "contract"

    id = Column(Integer, primary_key=True, autoincrement=True)
    code = Column(String(50), unique=True, nullable=False, comment="合同编号")
    party_a = Column(String(200), nullable=False, comment="甲方")
    party_b = Column(String(200), nullable=False, comment="乙方")
    amount = Column(Float, default=0, comment="合同金额")
    start_date = Column(DateTime, nullable=False, comment="开始日期")
    end_date = Column(DateTime, nullable=False, comment="结束日期")
    work_order_id = Column(Integer, ForeignKey("work_order.id"), nullable=True, comment="关联工单ID")
    status = Column(String(20), default="草稿", comment="状态：草稿/生效中/已完成/已终止")
    file_path = Column(String(500), default="", comment="合同文件路径")
    remark = Column(Text, default="", comment="备注")
    created_at = Column(DateTime, default=datetime.now)
    updated_at = Column(DateTime, default=datetime.now, onupdate=datetime.now)
