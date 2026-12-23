"""订单协同数据模型。

订单正文变更只能通过变更请求流转；变更日志保留双端操作痕迹。
"""
from datetime import datetime

from sqlalchemy import Column, DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.orm import relationship

from app.database import Base


class OrderChangeLog(Base):
    """订单变更日志"""

    __tablename__ = "order_change_log"

    id = Column(Integer, primary_key=True, autoincrement=True)
    order_id = Column(Integer, ForeignKey("purchase_order.id"), nullable=False, index=True, comment="采购单")
    change_type = Column(String(50), nullable=False, comment="变更类型：状态/数量/交期/打印/请求")
    field_name = Column(String(50), default="", comment="变更字段")
    old_value = Column(String(200), default="", comment="变更前值")
    new_value = Column(String(200), default="", comment="变更后值")
    reason = Column(Text, default="", comment="变更原因")
    operator = Column(String(100), default="", comment="操作人")
    created_at = Column(DateTime, default=datetime.now, index=True)

    order = relationship("PurchaseOrder", lazy="joined")


class OrderChangeRequest(Base):
    """订单变更请求（供应商不直接改单）"""

    __tablename__ = "order_change_request"

    id = Column(Integer, primary_key=True, autoincrement=True)
    order_id = Column(Integer, ForeignKey("purchase_order.id"), nullable=False, index=True, comment="采购单")
    supplier_id = Column(Integer, ForeignKey("supplier.id"), nullable=False, index=True, comment="提交供应商")
    request_type = Column(String(50), nullable=False, comment="数量/交期")
    material_id = Column(Integer, ForeignKey("material.id"), nullable=True, comment="变更物料")
    original_qty = Column(Integer, nullable=True, comment="原数量")
    requested_qty = Column(Integer, nullable=True, comment="申请数量")
    original_date = Column(DateTime, nullable=True, comment="原交期")
    requested_date = Column(DateTime, nullable=True, comment="申请交期")
    reason = Column(Text, default="", comment="申请原因")
    status = Column(String(20), default="待处理", nullable=False, index=True, comment="待处理/已接受/已拒绝")
    handled_by = Column(String(100), default="", comment="处理人")
    handled_at = Column(DateTime, nullable=True, comment="处理时间")
    created_at = Column(DateTime, default=datetime.now)

    order = relationship("PurchaseOrder", lazy="joined")
    supplier = relationship("Supplier", lazy="joined")
    material = relationship("Material", lazy="joined")


class OrderDelivery(Base):
    """订单分批到货记录"""

    __tablename__ = "order_delivery"

    id = Column(Integer, primary_key=True, autoincrement=True)
    order_id = Column(Integer, ForeignKey("purchase_order.id"), nullable=False, index=True, comment="采购单")
    delivery_no = Column(String(50), default="", comment="送货批次")
    qty = Column(Integer, nullable=False, comment="到货数量")
    delivered_at = Column(DateTime, nullable=True, comment="到货时间")
    remark = Column(Text, default="", comment="备注")
    operator = Column(String(100), default="", comment="登记人")
    created_at = Column(DateTime, default=datetime.now)

    order = relationship("PurchaseOrder", lazy="joined")


class OrderReminder(Base):
    """催货台账"""

    __tablename__ = "order_reminder"

    id = Column(Integer, primary_key=True, autoincrement=True)
    order_id = Column(Integer, ForeignKey("purchase_order.id"), nullable=False, index=True, comment="采购单")
    method = Column(String(50), default="电话", comment="催货方式")
    contact = Column(String(100), default="", comment="对接人")
    content = Column(Text, default="", comment="催货内容")
    due_date = Column(DateTime, nullable=True, comment="承诺回复日期")
    status = Column(String(20), default="待处理", comment="待处理/已完成")
    operator = Column(String(100), default="", comment="操作人")
    created_at = Column(DateTime, default=datetime.now, index=True)

    order = relationship("PurchaseOrder", lazy="joined")
