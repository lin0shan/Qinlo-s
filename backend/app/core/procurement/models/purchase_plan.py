"""采购计划单数据模型。

采购计划单由已批准请购单生成，同类物料合并后统一下发为采购单。
"""
from datetime import datetime

from sqlalchemy import Column, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import relationship

from app.database import Base


class PurchasePlan(Base):
    """采购计划单"""

    __tablename__ = "purchase_plan"

    id = Column(Integer, primary_key=True, autoincrement=True)
    code = Column(String(50), unique=True, nullable=False, comment="计划单编号")
    supplier_id = Column(Integer, ForeignKey("supplier.id"), nullable=True, index=True, comment="供应商")
    status = Column(String(20), default="待下发", nullable=False, index=True, comment="待下发/已下发/已关闭")
    total_amount = Column(Float, nullable=False, default=0, comment="计划金额")
    source_request_ids = Column(Text, default="", comment="来源请购单 ID，逗号分隔")
    promised_date = Column(DateTime, nullable=True, comment="计划交期")
    purchase_order_id = Column(Integer, nullable=True, index=True, comment="下发生成的采购单 ID")
    remark = Column(Text, default="", comment="备注")
    created_at = Column(DateTime, default=datetime.now)

    supplier = relationship("Supplier", lazy="joined")
    items = relationship(
        "PurchasePlanItem",
        back_populates="plan",
        lazy="joined",
        cascade="all, delete-orphan",
    )


class PurchasePlanItem(Base):
    """采购计划明细"""

    __tablename__ = "purchase_plan_item"

    id = Column(Integer, primary_key=True, autoincrement=True)
    plan_id = Column(Integer, ForeignKey("purchase_plan.id"), nullable=False, index=True, comment="计划单")
    material_id = Column(Integer, ForeignKey("material.id"), nullable=False, index=True, comment="物料")
    qty = Column(Integer, nullable=False, comment="计划数量")
    unit_price = Column(Float, nullable=False, default=0, comment="参考单价")
    amount = Column(Float, nullable=False, default=0, comment="金额")
    source_request_ids = Column(Text, default="", comment="来源请购单 ID，逗号分隔")
    remark = Column(Text, default="", comment="备注")

    plan = relationship("PurchasePlan", back_populates="items")
    material = relationship("Material", lazy="joined")
