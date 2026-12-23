"""AI 数据链模型

状态变更历史与催办记录，为智能提醒、自动催办、阶段报告提供事件数据。
"""
from datetime import datetime

from sqlalchemy import Column, DateTime, Integer, String, Text

from app.database import Base


class EntityStatusLog(Base):
    """状态变更历史"""
    __tablename__ = "entity_status_log"

    id = Column(Integer, primary_key=True, autoincrement=True)
    entity_type = Column(String(50), nullable=False, index=True, comment="实体类型")
    entity_id = Column(Integer, nullable=False, index=True, comment="实体 ID")
    from_status = Column(String(50), nullable=True, comment="前状态")
    to_status = Column(String(50), nullable=False, comment="后状态")
    operator = Column(String(50), default="", comment="操作人")
    created_at = Column(DateTime, default=datetime.now, index=True)


class FollowUpRecord(Base):
    """催办记录"""
    __tablename__ = "follow_up_record"

    id = Column(Integer, primary_key=True, autoincrement=True)
    doc_type = Column(String(50), nullable=False, index=True, comment="单据类型")
    doc_id = Column(Integer, nullable=False, index=True, comment="单据 ID")
    method = Column(String(50), default="", comment="催办方式")
    contact = Column(String(100), default="", comment="对接人")
    reply = Column(Text, default="", comment="供应商回复")
    operator = Column(String(50), default="", comment="操作人")
    created_at = Column(DateTime, default=datetime.now)
