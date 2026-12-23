"""盘点与库位调拨数据模型。"""
from datetime import datetime

from sqlalchemy import Column, DateTime, ForeignKey, Integer, String, Text

from app.database import Base


class StockCount(Base):
    """盘点单"""

    __tablename__ = "stock_count"

    id = Column(Integer, primary_key=True, autoincrement=True)
    code = Column(String(50), unique=True, nullable=False, comment="盘点单编号")
    warehouse_id = Column(Integer, ForeignKey("warehouse.id"), nullable=True, index=True, comment="仓库")
    status = Column(String(20), default="待盘点", nullable=False, index=True, comment="待盘点/盘点中/已完成")
    operator = Column(String(100), default="", comment="创建人")
    remark = Column(Text, default="", comment="备注")
    created_at = Column(DateTime, default=datetime.now)
    finished_at = Column(DateTime, nullable=True, comment="完成时间")


class StockCountItem(Base):
    """盘点明细与差异"""

    __tablename__ = "stock_count_item"

    id = Column(Integer, primary_key=True, autoincrement=True)
    count_id = Column(Integer, ForeignKey("stock_count.id"), nullable=False, index=True, comment="盘点单")
    material_id = Column(Integer, ForeignKey("material.id"), nullable=False, index=True, comment="物料")
    location_id = Column(Integer, ForeignKey("location.id"), nullable=True, comment="库位")
    book_qty = Column(Integer, default=0, nullable=False, comment="账面数量")
    actual_qty = Column(Integer, default=0, nullable=False, comment="实盘数量")
    diff_qty = Column(Integer, default=0, nullable=False, comment="差异数量")
    remark = Column(Text, default="", comment="备注")


class StockTransfer(Base):
    """库位调拨单"""

    __tablename__ = "stock_transfer"

    id = Column(Integer, primary_key=True, autoincrement=True)
    code = Column(String(50), unique=True, nullable=False, comment="调拨单编号")
    material_id = Column(Integer, ForeignKey("material.id"), nullable=False, index=True, comment="物料")
    from_location_id = Column(Integer, ForeignKey("location.id"), nullable=False, index=True, comment="来源库位")
    to_location_id = Column(Integer, ForeignKey("location.id"), nullable=False, index=True, comment="目标库位")
    qty = Column(Integer, nullable=False, comment="调拨数量")
    operator = Column(String(100), default="", comment="操作人")
    status = Column(String(20), default="已完成", nullable=False, comment="已完成")
    created_at = Column(DateTime, default=datetime.now)
