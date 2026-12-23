"""恢复服务

按文件名恢复，恢复前自动备份当前状态（backup_type=pre_restore）。
"""

import zipfile
from pathlib import Path

from sqlalchemy.orm import Session

from app.config import settings
from app.core.backup.services import backup_service
from app.database import engine
from app.logging import get_logger

logger = get_logger("operations")


def restore_backup(db: Session, file_name: str, password: str | None = None) -> dict:
    """恢复备份

    流程：
    1. 恢复前自动备份当前状态（pre_restore）
    2. 解压 zip 文件，替换 .db 和 uploads/

    Args:
        db: 数据库会话
        file_name: 备份文件名
        password: 解密密码（加密备份需要）

    Returns:
        {pre_restore_file, message}
    """
    backup_path = settings.BACKUP_DIR / file_name
    if not backup_path.exists():
        raise FileNotFoundError(f"备份文件 {file_name} 不存在")

    # 恢复前自动备份
    pre_restore = backup_service.create_backup(db, backup_type="pre_restore")

    # 替换数据库文件前释放请求会话与连接池（Windows 下文件被占用会导致替换失败）
    db.close()
    engine.dispose()

    try:
        use_password = password or settings.BACKUP_PASSWORD or None

        with zipfile.ZipFile(backup_path, "r") as zf:
            if use_password:
                zf.setpassword(use_password.encode("utf-8"))

            # 解压数据库文件
            db_path = backup_service._get_db_path()
            db_path.parent.mkdir(parents=True, exist_ok=True)

            # 先解压到临时目录，再替换
            import tempfile
            with tempfile.TemporaryDirectory() as tmp_dir:
                zf.extractall(tmp_dir)

                # 替换数据库文件（归档名与备份服务保持一致）
                extracted_db = Path(tmp_dir) / Path(backup_service.DB_ARCHIVE_NAME)
                if extracted_db.exists():
                    db_path.unlink(missing_ok=True)
                    # 清理 WAL 残留，避免旧日志污染恢复后的数据库
                    Path(str(db_path) + "-wal").unlink(missing_ok=True)
                    Path(str(db_path) + "-shm").unlink(missing_ok=True)
                    db_path.parent.mkdir(parents=True, exist_ok=True)
                    db_path.write_bytes(extracted_db.read_bytes())

                # 替换 JWT 签名密钥并同步内存值，保证恢复后新签发 token 与备份口径一致
                extracted_secret = Path(tmp_dir) / Path(backup_service.JWT_SECRET_ARCHIVE_NAME)
                if extracted_secret.exists():
                    secret_file = settings.JWT_SECRET_FILE
                    secret_file.parent.mkdir(parents=True, exist_ok=True)
                    secret_file.write_bytes(extracted_secret.read_bytes())
                    settings.JWT_SECRET_KEY = secret_file.read_text(encoding="utf-8").strip()

                # 替换 uploads 目录
                extracted_uploads = Path(tmp_dir) / "uploads"
                if extracted_uploads.exists():
                    if settings.UPLOADS_DIR.exists():
                        import shutil
                        shutil.rmtree(settings.UPLOADS_DIR)
                    settings.UPLOADS_DIR.mkdir(parents=True, exist_ok=True)
                    import shutil
                    shutil.copytree(extracted_uploads, settings.UPLOADS_DIR, dirs_exist_ok=True)

        # 释放可能指向旧库文件的连接，确保后续请求连接到恢复后的数据库
        engine.dispose()
        logger.info("backup_restored", file_name=file_name, pre_restore=pre_restore.file_name)
        return {
            "pre_restore_file": pre_restore.file_name,
            "message": "恢复成功，数据库已切换，无需重启",
        }
    except Exception as e:
        logger.error("restore_failed", file_name=file_name, error=str(e))
        raise
