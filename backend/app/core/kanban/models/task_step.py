"""任务步骤数据模型

TaskStep: 任务步骤/工序（含顺序、类型、状态、工时字段）
已完工状态不可逆向流转。
"""


from sqlalchemy import Column, DateTime, ForeignKey, Integer, String, UniqueConstraint
from sqlalchemy.orm import relationship

from app.database import Base


class TaskStep(Base):
    """任务步骤/工序"""

    __tablename__ = "task_step"
    __table_args__ = (
        UniqueConstraint("work_order_id", "seq", name="uq_task_step_wo_seq"),
    )

    id = Column(Integer, primary_key=True, autoincrement=True)
    work_order_id = Column(Integer, ForeignKey("work_order.id"), nullable=False, index=True, comment="工单")
    seq = Column(Integer, nullable=False, comment="步骤顺序（同一工单内不可重复）")
    type = Column(String(50), default="", comment="工序类型（车/铣/刨/磨 或 设计/裁剪/缝制 等）")
    name = Column(String(200), nullable=False, comment="步骤名称")
    status = Column(String(20), nullable=False, default="待开工", comment="状态：待开工/进行中/完工")
    assignee = Column(String(100), default="", comment="负责人")
    start_time = Column(DateTime, nullable=True, comment="开工时间")
    end_time = Column(DateTime, nullable=True, comment="完工时间")
    labor_minutes = Column(Integer, default=0, comment="工时（分钟）")
    photo_count = Column(Integer, default=0, comment="完工照片数")

    work_order = relationship("WorkOrder", back_populates="steps")
    photos = relationship("TaskPhoto", back_populates="step", lazy="dynamic",
                          cascade="all, delete-orphan")
