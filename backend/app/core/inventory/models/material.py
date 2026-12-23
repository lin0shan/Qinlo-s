"""进销存数据模型

Material: 材料主数据（不含批次，批次独立表 InventoryBatch）
InventoryBatch: 批次库存表（同一材料多批次入库隔离管理）
InventoryLog: 库存流水（记录每次出入库操作，含批次追溯）
"""

from datetime import datetime

from sqlalchemy import Column, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import relationship

from app.database import Base


class Material(Base):
    """材料/商品主数据（不含批次信息）"""

    __tablename__ = "material"

    id = Column(Integer, primary_key=True, autoincrement=True)
    code = Column(String(50), unique=True, nullable=False, comment="物料编码（大类前缀+流水号，业务唯一键）")
    barcode = Column(String(100), default="", index=True, comment="物料条码（索引，非主键）")
    name = Column(String(200), nullable=False, comment="名称")
    spec = Column(String(100), default="", comment="规格")
    industry_attr1 = Column(String(100), default="", comment="行业特征1（显示名称由 INDUSTRY_FIELD_LABELS 映射）")
    industry_attr2 = Column(String(100), default="", comment="行业特征2（显示名称由 INDUSTRY_FIELD_LABELS 映射）")
    category = Column(String(50), default="", comment="分类（可配置：型材/标准件/辅料 等）")
    unit = Column(String(20), nullable=False, default="个", comment="单位")
    sale_price = Column(Float, default=0, comment="售价（可选，非纯加工场景可能不填）")
    safety_stock = Column(Integer, default=0, comment="安全库存预警阈值")
    remark = Column(Text, default="", comment="备注")
    created_at = Column(DateTime, default=datetime.now)
    updated_at = Column(DateTime, default=datetime.now, onupdate=datetime.now)

    # 关联批次
    batches = relationship("InventoryBatch", back_populates="material", lazy="dynamic")


class InventoryBatch(Base):
    """批次库存表（同一材料多批次入库隔离管理）

    出库时按 created_at 排序消耗（FIFO 先进先出）。
    """

    __tablename__ = "inventory_batch"

    id = Column(Integer, primary_key=True, autoincrement=True)
    material_id = Column(Integer, ForeignKey("material.id"), nullable=False, index=True, comment="关联材料")
    lot_no = Column(String(100), nullable=False, comment="批次号")
    qty = Column(Integer, nullable=False, default=0, comment="当前批次剩余数量")
    cost_price = Column(Float, nullable=False, default=0, comment="本批次成本单价")
    manufacturer = Column(String(200), default="", comment="本批次生产厂家")
    expiry_date = Column(DateTime, nullable=True, comment="本批次保质期（可选）")
    location_id = Column(Integer, ForeignKey("location.id"), nullable=True, index=True, comment="所在库位")
    created_at = Column(DateTime, default=datetime.now, comment="入库时间（FIFO 排序依据）")

    material = relationship("Material", back_populates="batches")


class InventoryLog(Base):
    """库存流水（记录每次出入库操作，含批次追溯）"""

    __tablename__ = "inventory_log"

    id = Column(Integer, primary_key=True, autoincrement=True)
    material_id = Column(Integer, ForeignKey("material.id"), nullable=False, index=True, comment="材料")
    batch_id = Column(Integer, ForeignKey("inventory_batch.id"), nullable=True, comment="关联批次（可空）")
    lot_no = Column(String(100), default="", comment="批次号（冗余字段，便于流水追溯）")
    change_type = Column(String(20), nullable=False, comment="类型：采购入库/领料出库/销售出库/盘盈/盘亏")
    qty = Column(Integer, nullable=False, comment="变动数量（正=入，负=出）")
    ref_type = Column(String(50), default="", comment="关联单据类型")
    ref_id = Column(Integer, default=0, comment="关联单据 ID")
    created_at = Column(DateTime, default=datetime.now)
