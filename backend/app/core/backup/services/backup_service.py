"""备份服务

打包 .db + uploads/ 为 zip，支持可选加密（zipfile setpassword）。
备份保留策略：按 BACKUP_RETENTION 份数保留，超出自动删除。
"""

import os
import zipfile
from datetime import datetime
from pathlib import Path

from sqlalchemy.orm import Session

from app.config import settings
from app.core.backup.models.backup_record import BackupRecord
from app.logging import get_logger

logger = get_logger("operations")


def _get_db_path() -> Path:
    """获取当前数据库文件路径"""
    db_url = settings.DATABASE_URL
    # sqlite:///path/to/db → path/to/db
    return Path(db_url.replace("sqlite:///", ""))


# 备份包内数据库与 JWT 密钥的归档名（与实际路径一致，便于核对与恢复）
DB_ARCHIVE_NAME = "data/qinlox.db"
JWT_SECRET_ARCHIVE_NAME = "data/.jwt_secret"


def _add_dir_to_zip(zf: zipfile.ZipFile, dir_path: Path, arcname: str):
    """将目录递归添加到 zip"""
    if not dir_path.exists():
        return
    for root, _dirs, files in os.walk(dir_path):
        for file in files:
            file_path = Path(root) / file
            rel_path = file_path.relative_to(dir_path)
            zf.write(file_path, f"{arcname}/{rel_path}")


def create_backup(
    db: Session,
    backup_type: str = "manual",
    password: str | None = None,
) -> BackupRecord:
    """创建备份

    Args:
        db: 数据库会话
        backup_type: 备份类型（manual/auto/pre_restore）
        password: 加密密码（None 则不加密）

    Returns:
        BackupRecord 记录
    """
    settings.BACKUP_DIR.mkdir(parents=True, exist_ok=True)

    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    file_name = f"backup_{backup_type}_{ts}.zip"
    backup_path = settings.BACKUP_DIR / file_name

    # 使用密码加密
    use_password = password or settings.BACKUP_PASSWORD or None

    try:
        with zipfile.ZipFile(backup_path, "w", zipfile.ZIP_DEFLATED) as zf:
            if use_password:
                zf.setpassword(use_password.encode("utf-8"))

            # 添加数据库文件
            db_path = _get_db_path()
            if db_path.exists():
                zf.write(db_path, DB_ARCHIVE_NAME)

            # 添加 JWT 签名密钥，保证备份恢复后登录态与签名口径一致
            secret_file = settings.JWT_SECRET_FILE
            if secret_file.exists():
                zf.write(secret_file, JWT_SECRET_ARCHIVE_NAME)

            # 添加 uploads 目录
            _add_dir_to_zip(zf, settings.UPLOADS_DIR, "uploads")

        file_size = backup_path.stat().st_size

        record = BackupRecord(
            file_name=file_name,
            file_size=file_size,
            backup_type=backup_type,
            encrypted=bool(use_password),
        )
        db.add(record)
        db.commit()
        db.refresh(record)

        logger.info("backup_created", file_name=file_name, size=file_size,
                     backup_type=backup_type, encrypted=bool(use_password))
        return record
    except Exception:
        if backup_path.exists():
            backup_path.unlink()
        db.rollback()
        raise


def list_backups(db: Session, page: int = 1, page_size: int = 20):
    """备份列表"""
    q = db.query(BackupRecord)
    total = q.count()
    items = (
        q.order_by(BackupRecord.created_at.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )
    return items, total


def delete_backup(db: Session, backup_id: int) -> bool:
    """删除备份（文件 + 记录）"""
    record = db.query(BackupRecord).filter(BackupRecord.id == backup_id).first()
    if not record:
        return False

    file_path = settings.BACKUP_DIR / record.file_name
    if file_path.exists():
        file_path.unlink()

    db.delete(record)
    db.commit()
    logger.info("backup_deleted", backup_id=backup_id, file_name=record.file_name)
    return True


def apply_retention_policy(db: Session):
    """备份保留策略：按 BACKUP_RETENTION 份数保留，超出自动删除"""
    retention = settings.BACKUP_RETENTION
    records = (
        db.query(BackupRecord)
        .filter(BackupRecord.backup_type != "pre_restore")
        .order_by(BackupRecord.created_at.desc())
        .all()
    )
    if len(records) <= retention:
        return

    for old_record in records[retention:]:
        file_path = settings.BACKUP_DIR / old_record.file_name
        if file_path.exists():
            file_path.unlink()
        db.delete(old_record)

    db.commit()
    logger.info("retention_applied", deleted_count=len(records) - retention)
