"""扫码入库数据模型。

GRN 入库单从采购订单继承明细；扫码记录以 client_op_id 去重，支撑离线重放不丢不重。
"""
from datetime import datetime

from sqlalchemy import Column, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import relationship

from app.database import Base


class GoodsReceiptNote(Base):
    """入库单 GRN"""

    __tablename__ = "goods_receipt_note"

    id = Column(Integer, primary_key=True, autoincrement=True)
    code = Column(String(50), unique=True, nullable=False, comment="入库单编号")
    purchase_order_id = Column(Integer, ForeignKey("purchase_order.id"), nullable=False, index=True, comment="采购订单")
    supplier_id = Column(Integer, ForeignKey("supplier.id"), nullable=True, index=True, comment="供应商")
    warehouse_id = Column(Integer, ForeignKey("warehouse.id"), nullable=True, index=True, comment="仓库")
    status = Column(String(20), default="待扫码", nullable=False, index=True, comment="待扫码/部分入库/已入库/已过账/已取消")
    operator = Column(String(100), default="", comment="创建人")
    remark = Column(Text, default="", comment="备注")
    created_at = Column(DateTime, default=datetime.now)
    posted_at = Column(DateTime, nullable=True, comment="过账时间")


class GoodsReceiptItem(Base):
    """入库单明细"""

    __tablename__ = "goods_receipt_item"

    id = Column(Integer, primary_key=True, autoincrement=True)
    grn_id = Column(Integer, ForeignKey("goods_receipt_note.id"), nullable=False, index=True, comment="入库单")
    material_id = Column(Integer, ForeignKey("material.id"), nullable=False, index=True, comment="物料")
    planned_qty = Column(Integer, nullable=False, comment="计划到货数量")
    received_qty = Column(Integer, default=0, nullable=False, comment="已扫数量")
    location_id = Column(Integer, ForeignKey("location.id"), nullable=True, comment="库位")
    lot_no = Column(String(100), default="", comment="批次号")
    unit_price = Column(Float, default=0, comment="采购单价")
    status = Column(String(20), default="待入库", nullable=False, comment="待入库/已入库/异常")
    remark = Column(Text, default="", comment="备注")

    material = relationship("Material", lazy="joined")


class ScanRecord(Base):
    """扫码记录（离线重放幂等）"""

    __tablename__ = "scan_record"

    id = Column(Integer, primary_key=True, autoincrement=True)
    grn_id = Column(Integer, ForeignKey("goods_receipt_note.id"), nullable=False, index=True, comment="入库单")
    client_op_id = Column(String(100), unique=True, nullable=False, comment="客户端操作 ID，离线同步去重")
    material_id = Column(Integer, ForeignKey("material.id"), nullable=False, index=True, comment="物料")
    location_id = Column(Integer, ForeignKey("location.id"), nullable=True, comment="库位")
    qty = Column(Integer, nullable=False, comment="扫码数量")
    source = Column(String(20), default="扫码", comment="扫码/手工")
    raw_payload = Column(String(300), default="", comment="原始扫码内容")
    operator = Column(String(100), default="", comment="操作人")
    created_at = Column(DateTime, default=datetime.now)


class InboundException(Base):
    """入库异常单"""

    __tablename__ = "inbound_exception"

    id = Column(Integer, primary_key=True, autoincrement=True)
    grn_id = Column(Integer, ForeignKey("goods_receipt_note.id"), nullable=False, index=True, comment="入库单")
    material_id = Column(Integer, ForeignKey("material.id"), nullable=True, comment="物料")
    exception_type = Column(String(20), nullable=False, comment="多送/少送/错料/质量")
    qty = Column(Integer, default=0, comment="异常数量")
    reason = Column(Text, default="", comment="异常说明")
    status = Column(String(20), default="待处理", nullable=False, index=True, comment="待处理/已处理/已忽略")
    handled_by = Column(String(100), default="", comment="处理人")
    handled_at = Column(DateTime, nullable=True, comment="处理时间")
    created_at = Column(DateTime, default=datetime.now)
