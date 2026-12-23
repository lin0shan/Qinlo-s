"""备份数据模型

BackupRecord: 备份记录（含文件名、大小、类型、加密标记）
"""

from datetime import datetime

from sqlalchemy import Boolean, Column, DateTime, Integer, String

from app.database import Base


class BackupRecord(Base):
    """备份记录"""

    __tablename__ = "backup_record"

    id = Column(Integer, primary_key=True, autoincrement=True)
    file_name = Column(String(500), nullable=False, comment="备份文件名")
    file_size = Column(Integer, default=0, comment="文件大小（字节）")
    backup_type = Column(String(20), default="manual", comment="类型：manual/auto/pre_restore")
    encrypted = Column(Boolean, default=False, comment="是否加密")
    created_at = Column(DateTime, default=datetime.now)
