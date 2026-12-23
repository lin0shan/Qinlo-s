"""组织模型

总经理为根组织，生产/采购/财务三个部门平级挂在根下。
每部门 1 经办人 + 1 负责人，负责人由 manager_user_id 指定。
"""
from datetime import datetime

from sqlalchemy import Column, DateTime, ForeignKey, Integer, String

from app.database import Base


class Organization(Base):
    """组织"""

    __tablename__ = "organization"

    id = Column(Integer, primary_key=True, autoincrement=True)
    code = Column(String(50), unique=True, nullable=False, comment="组织编码")
    name = Column(String(100), nullable=False, comment="组织名称")
    parent_id = Column(Integer, ForeignKey("organization.id"), nullable=True, index=True, comment="上级组织，空为根")
    level = Column(Integer, default=0, comment="层级：0 总经理、1 部门")
    manager_user_id = Column(Integer, nullable=True, comment="本组织负责人")
    sort_order = Column(Integer, default=0, comment="同级排序")
    status = Column(String(10), default="启用", comment="启用/停用")
    created_at = Column(DateTime, default=datetime.now)
