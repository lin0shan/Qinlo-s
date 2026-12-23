"""会员数据模型

Member: 会员（含姓名、手机号、积分、累计消费）
MemberPointsLog: 积分变更记录
"""

from datetime import datetime

from sqlalchemy import Column, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import relationship

from app.database import Base


class Member(Base):
    """会员"""

    __tablename__ = "member"

    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String(100), nullable=False, comment="姓名")
    phone = Column(String(20), unique=True, nullable=False, comment="手机号（唯一标识）")
    gender = Column(String(10), default="", comment="性别")
    birthday = Column(String(20), default="", comment="生日")
    tags = Column(String(200), default="", comment="标签（逗号分隔）")
    total_spent = Column(Float, default=0, comment="累计消费金额")
    points = Column(Integer, default=0, comment="总积分")
    remark = Column(Text, default="", comment="备注")
    created_at = Column(DateTime, default=datetime.now)
    updated_at = Column(DateTime, default=datetime.now, onupdate=datetime.now)

    points_logs = relationship("MemberPointsLog", back_populates="member", lazy="dynamic")


class MemberPointsLog(Base):
    """积分变更记录"""

    __tablename__ = "member_points_log"

    id = Column(Integer, primary_key=True, autoincrement=True)
    member_id = Column(Integer, ForeignKey("member.id"), nullable=False, index=True, comment="会员ID")
    change_type = Column(String(50), nullable=False, comment="变更类型：消费/兑换/调整")
    points = Column(Integer, nullable=False, comment="积分变动（正=增加，负=减少）")
    remark = Column(Text, default="", comment="备注")
    created_at = Column(DateTime, default=datetime.now)

    member = relationship("Member", back_populates="points_logs")
