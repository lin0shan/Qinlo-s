"""库存预警数据模型。"""
from datetime import datetime

from sqlalchemy import Column, DateTime, Float, ForeignKey, Integer, String, Text

from app.database import Base


class AlertRule(Base):
    """预警规则"""

    __tablename__ = "alert_rule"

    id = Column(Integer, primary_key=True, autoincrement=True)
    code = Column(String(50), unique=True, nullable=False, comment="规则编码")
    rule_type = Column(String(20), nullable=False, index=True, comment="安全库存/缺料/呆滞")
    threshold = Column(Float, default=0, comment="阈值（数量或比例）")
    days = Column(Integer, default=0, comment="规则天数（缺料预测/呆滞判断）")
    enabled = Column(Integer, default=1, comment="是否启用")
    created_at = Column(DateTime, default=datetime.now)


class AlertEvent(Base):
    """预警事件"""

    __tablename__ = "alert_event"

    id = Column(Integer, primary_key=True, autoincrement=True)
    rule_type = Column(String(20), nullable=False, index=True, comment="预警类型")
    material_id = Column(Integer, ForeignKey("material.id"), nullable=False, index=True, comment="物料")
    level = Column(String(20), default="普通", comment="预警级别")
    message = Column(Text, default="", comment="预警内容")
    status = Column(String(20), default="待处理", nullable=False, index=True, comment="待处理/已处理/已忽略")
    created_at = Column(DateTime, default=datetime.now, index=True)
    handled_at = Column(DateTime, nullable=True, comment="处理时间")


class AlertPush(Base):
    """预警推送记录"""

    __tablename__ = "alert_push"

    id = Column(Integer, primary_key=True, autoincrement=True)
    event_id = Column(Integer, ForeignKey("alert_event.id"), nullable=False, index=True, comment="预警事件")
    channel = Column(String(20), default="站内", comment="渠道：站内/邮件/企业微信")
    receiver = Column(String(100), default="", comment="接收人")
    status = Column(String(20), default="已推送", comment="已推送/失败")
    error = Column(Text, default="", comment="失败原因")
    created_at = Column(DateTime, default=datetime.now)
