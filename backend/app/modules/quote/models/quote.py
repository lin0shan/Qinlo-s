"""报价单数据模型

Quote: 报价单（含客户、需求、明细、状态流转）
"""

from datetime import datetime

from sqlalchemy import JSON, Column, DateTime, Float, Integer, String, Text

from app.database import Base


class Quote(Base):
    """报价单"""

    __tablename__ = "quote"

    id = Column(Integer, primary_key=True, autoincrement=True)
    code = Column(String(50), unique=True, nullable=False, comment="报价编号（QO+日期+序号）")
    customer = Column(String(100), default="", comment="客户名称")
    requirement = Column(Text, default="", comment="需求描述")
    items = Column(JSON, nullable=False, default=list, comment="报价明细（name/spec/qty/unit_price/amount）")
    total_amount = Column(Float, default=0, comment="总金额")
    status = Column(String(20), nullable=False, default="草稿", comment="状态：草稿/已发送/已确认/已拒绝/已转化")
    bom_template_id = Column(Integer, nullable=True, comment="关联BOM模板ID")
    work_order_id = Column(Integer, nullable=True, comment="转化后关联工单ID")
    created_at = Column(DateTime, default=datetime.now)
    updated_at = Column(DateTime, default=datetime.now, onupdate=datetime.now)
