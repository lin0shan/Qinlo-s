"""完工照片数据模型

TaskPhoto: 步骤完工照片（含压缩后路径、备注）
"""

from datetime import datetime

from sqlalchemy import Column, DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.orm import relationship

from app.database import Base


class TaskPhoto(Base):
    """步骤完工照片"""

    __tablename__ = "task_photo"

    id = Column(Integer, primary_key=True, autoincrement=True)
    task_step_id = Column(Integer, ForeignKey("task_step.id"), nullable=False, index=True, comment="步骤")
    file_path = Column(String(500), nullable=False, comment="压缩后路径")
    remark = Column(Text, default="", comment="备注")
    uploaded_at = Column(DateTime, default=datetime.now)

    step = relationship("TaskStep", back_populates="photos")
