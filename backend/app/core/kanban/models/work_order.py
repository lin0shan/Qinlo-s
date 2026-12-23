"""工单数据模型

WorkOrder: 工单/任务（含编号、标题、客户、报价、交付日期、状态）
"""

from datetime import datetime

from sqlalchemy import Column, DateTime, Float, Integer, String, Text
from sqlalchemy.orm import relationship

from app.database import Base


class WorkOrder(Base):
    """工单/任务"""

    __tablename__ = "work_order"

    id = Column(Integer, primary_key=True, autoincrement=True)
    code = Column(String(50), unique=True, nullable=False, comment="工单编号（自动生成）")
    title = Column(String(200), nullable=False, comment="标题")
    customer = Column(String(100), default="", comment="客户名称")
    customer_phone = Column(String(30), default="", comment="客户电话")
    attachment_urls = Column(Text, default="", comment="附件URL（JSON数组字符串）")
    requirement = Column(Text, default="", comment="要求描述")
    quote = Column(Float, default=0, comment="报价")
    deadline = Column(DateTime, nullable=True, comment="交付日期")
    status = Column(String(20), nullable=False, default="待开工", comment="状态：待开工/进行中/已完工/已交付")
    created_at = Column(DateTime, default=datetime.now)

    steps = relationship("TaskStep", back_populates="work_order", lazy="joined",
                         cascade="all, delete-orphan", order_by="TaskStep.seq")
