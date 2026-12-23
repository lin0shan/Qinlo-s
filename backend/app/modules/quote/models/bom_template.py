"""BOM模板数据模型

BomTemplate: BOM物料清单模板（含组成材料明细、适用行业）
"""

from datetime import datetime

from sqlalchemy import JSON, Column, DateTime, Integer, String

from app.database import Base


class BomTemplate(Base):
    """BOM物料清单模板"""

    __tablename__ = "bom_template"

    id = Column(Integer, primary_key=True, autoincrement=True)
    code = Column(String(50), unique=True, nullable=False, comment="模板编号")
    name = Column(String(200), nullable=False, comment="模板名称")
    items = Column(JSON, nullable=False, default=list, comment="组成明细（material_id/name/qty/spec）")
    industry = Column(String(50), default="", comment="适用行业")
    created_at = Column(DateTime, default=datetime.now)
