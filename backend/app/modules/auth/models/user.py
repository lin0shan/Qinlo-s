"""用户模型"""
from datetime import datetime

from sqlalchemy import Column, DateTime, Integer, String

from app.database import Base


class User(Base):
    """系统用户"""

    __tablename__ = "user"

    id = Column(Integer, primary_key=True, autoincrement=True)
    username = Column(String(50), unique=True, nullable=False, comment="用户名")
    password_hash = Column(String(200), nullable=False, comment="密码哈希（bcrypt）")
    display_name = Column(String(100), default="", comment="显示名称")
    role = Column(String(20), default="查看者", comment="角色：管理员/操作员/查看者")
    org_id = Column(Integer, nullable=True, index=True, comment="所属组织")
    status = Column(String(10), default="启用", comment="状态：启用/禁用")
    created_at = Column(DateTime, default=datetime.now)
