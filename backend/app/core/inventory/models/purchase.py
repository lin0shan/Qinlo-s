"""采购单数据模型

PurchaseOrder: 采购单（含编号、供应商、总金额、状态、关联发票）
PurchaseItem: 采购明细（含批次号、材料、数量、单价）
"""

from datetime import datetime

from sqlalchemy import Column, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import relationship

from app.database import Base


class PurchaseOrder(Base):
    __tablename__ = "purchase_order"

    id = Column(Integer, primary_key=True, autoincrement=True)
    code = Column(String(50), unique=True, nullable=False, comment="采购单编号（自动生成）")
    supplier_id = Column(Integer, ForeignKey("supplier.id"), nullable=True, comment="供应商")
    total_amount = Column(Float, nullable=False, default=0, comment="总金额")
    status = Column(String(20), nullable=False, default="待入库", comment="状态：待入库/已入库/待核对/已核对")
    invoice_id = Column(Integer, ForeignKey("invoice.id"), nullable=True, comment="关联发票")
    promised_date = Column(DateTime, nullable=True, comment="承诺交期（自动催办用）")
    actual_date = Column(DateTime, nullable=True, comment="实际到货日（及时率统计用）")
    plan_id = Column(Integer, nullable=True, index=True, comment="来源采购计划单")
    collab_status = Column(String(20), default="待下发", nullable=False, index=True, comment="协同状态：待下发/已下发/已接单/生产中/已发货/部分到货/已到货/已取消")
    version = Column(Integer, default=1, nullable=False, comment="订单版本")
    supplier_confirmed_at = Column(DateTime, nullable=True, comment="供应商接单时间")
    supplier_shipped_at = Column(DateTime, nullable=True, comment="供应商发货时间")
    label_printed_at = Column(DateTime, nullable=True, comment="标签打印时间")
    remark = Column(Text, default="", comment="备注")
    created_at = Column(DateTime, default=datetime.now)

    supplier = relationship("Supplier", lazy="joined")
    items = relationship("PurchaseItem", back_populates="order", lazy="joined", cascade="all, delete-orphan")


class PurchaseItem(Base):
    __tablename__ = "purchase_item"

    id = Column(Integer, primary_key=True, autoincrement=True)
    purchase_order_id = Column(Integer, ForeignKey("purchase_order.id"), nullable=False, index=True)
    material_id = Column(Integer, ForeignKey("material.id"), nullable=False, comment="材料")
    lot_no = Column(String(100), default="", comment="批次号")
    qty = Column(Integer, nullable=False, comment="数量")
    unit_price = Column(Float, nullable=False, comment="单价")
    amount = Column(Float, nullable=False, default=0, comment="金额")

    order = relationship("PurchaseOrder", back_populates="items")
    material = relationship("Material", lazy="joined")
