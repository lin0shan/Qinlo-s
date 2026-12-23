"""请购单数据模型。

请购单由需求部门经办人创建，提交后走统一审批引擎；审批通过后方可生成采购计划单。
"""
from datetime import datetime

from sqlalchemy import Column, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import relationship

from app.database import Base


class PurchaseRequest(Base):
    """请购单"""

    __tablename__ = "purchase_request"

    id = Column(Integer, primary_key=True, autoincrement=True)
    code = Column(String(50), unique=True, nullable=False, comment="请购单编号")
    title = Column(String(200), nullable=False, comment="请购标题")
    applicant_id = Column(Integer, ForeignKey("user.id"), nullable=False, index=True, comment="申请人")
    org_id = Column(Integer, ForeignKey("organization.id"), nullable=True, index=True, comment="申请组织")
    status = Column(String(20), default="审批中", nullable=False, index=True, comment="审批中/已通过/已驳回")
    total_amount = Column(Float, nullable=False, default=0, comment="请购金额")
    needed_date = Column(DateTime, nullable=True, comment="需求日期")
    remark = Column(Text, default="", comment="备注")
    reject_reason = Column(Text, default="", comment="驳回原因")
    created_at = Column(DateTime, default=datetime.now)

    applicant = relationship("User", lazy="joined")
    items = relationship(
        "PurchaseRequestItem",
        back_populates="request",
        lazy="joined",
        cascade="all, delete-orphan",
    )


class PurchaseRequestItem(Base):
    """请购明细"""

    __tablename__ = "purchase_request_item"

    id = Column(Integer, primary_key=True, autoincrement=True)
    request_id = Column(Integer, ForeignKey("purchase_request.id"), nullable=False, index=True, comment="请购单")
    material_id = Column(Integer, ForeignKey("material.id"), nullable=False, index=True, comment="物料")
    spec = Column(String(100), default="", comment="请购规格（空表示沿用物料主数据规格）")
    qty = Column(Integer, nullable=False, comment="请购数量")
    unit_price = Column(Float, nullable=False, default=0, comment="参考单价")
    amount = Column(Float, nullable=False, default=0, comment="金额")
    needed_date = Column(DateTime, nullable=True, comment="明细需求日期")
    remark = Column(Text, default="", comment="备注")

    request = relationship("PurchaseRequest", back_populates="items")
    material = relationship("Material", lazy="joined")
