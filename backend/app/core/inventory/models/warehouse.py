"""仓库与库位模型

库位编码用于扫码上架，与物料编码、单据码共同构成扫码入库的三类码。
"""
from datetime import datetime

from sqlalchemy import Column, DateTime, ForeignKey, Integer, String

from app.database import Base


class Warehouse(Base):
    """仓库"""
    __tablename__ = "warehouse"

    id = Column(Integer, primary_key=True, autoincrement=True)
    code = Column(String(50), unique=True, nullable=False, comment="仓库编码")
    name = Column(String(100), nullable=False, comment="仓库名称")
    address = Column(String(200), default="", comment="地址")
    created_at = Column(DateTime, default=datetime.now)


class Location(Base):
    """库位（仓库-区域-货架-层位的扁平编码，如 A-01-03-02）"""
    __tablename__ = "location"

    id = Column(Integer, primary_key=True, autoincrement=True)
    warehouse_id = Column(Integer, ForeignKey("warehouse.id"), nullable=False, index=True, comment="所属仓库")
    code = Column(String(50), unique=True, nullable=False, comment="库位编码")
    capacity = Column(Integer, default=0, comment="容量")
    created_at = Column(DateTime, default=datetime.now)
