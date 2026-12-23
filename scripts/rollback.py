"""数据库迁移回滚脚本

回滚前自动备份数据库，回滚后验证完整性。

用法：
    python scripts/rollback.py             回滚到上一版本
    python scripts/rollback.py -1           回滚到上一版本
    python scripts/rollback.py 008          回滚到指定版本 008
    python scripts/rollback.py --history    查看迁移历史
"""

import argparse
import shutil
import subprocess
import sys
from datetime import datetime
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent / "backend"
DATA_DIR = BACKEND_DIR / "data"
DB_PATH = DATA_DIR / "liteframe.db"
BACKUP_DIR = DATA_DIR / "rollback_backups"


def backup_database() -> Path:
    """备份当前数据库到 BACKUP_DIR，返回备份文件路径"""
    if not DB_PATH.exists():
        print(f"数据库不存在: {DB_PATH}")
        sys.exit(1)

    BACKUP_DIR.mkdir(parents=True, exist_ok=True)
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    backup_path = BACKUP_DIR / f"liteframe_{timestamp}.db"
    shutil.copy2(DB_PATH, backup_path)
    print(f"已备份: {backup_path}")
    return backup_path


def show_history() -> None:
    """显示迁移历史"""
    result = subprocess.run(
        [sys.executable, "-m", "alembic", "history"],
        cwd=BACKEND_DIR,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    print(result.stdout)
    if result.stderr:
        print(result.stderr)


def get_current_revision() -> str:
    """获取当前数据库迁移版本"""
    result = subprocess.run(
        [sys.executable, "-m", "alembic", "current"],
        cwd=BACKEND_DIR,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    return result.stdout.strip()


def run_downgrade(target: str) -> bool:
    """执行回滚，返回是否成功"""
    print(f"回滚目标: {target}")
    print(f"当前版本: {get_current_revision()}")

    backup_database()

    result = subprocess.run(
        [sys.executable, "-m", "alembic", "downgrade", target],
        cwd=BACKEND_DIR,
    )
    if result.returncode != 0:
        print("回滚失败")
        return False

    print(f"回滚后版本: {get_current_revision()}")

    # 验证：再次 upgrade head，确认迁移可向前执行
    print("验证: upgrade head...")
    result = subprocess.run(
        [sys.executable, "-m", "alembic", "upgrade", "head"],
        cwd=BACKEND_DIR,
    )
    if result.returncode != 0:
        print("验证失败: upgrade head 执行异常")
        return False

    print("回滚验证通过")
    return True


def main():
    parser = argparse.ArgumentParser(description="数据库迁移回滚")
    parser.add_argument(
        "target",
        nargs="?",
        default="-1",
        help="回滚目标: -1(上一版本), 版本号如 008",
    )
    parser.add_argument(
        "--history",
        action="store_true",
        help="查看迁移历史",
    )
    args = parser.parse_args()

    if args.history:
        show_history()
        return

    target = args.target
    success = run_downgrade(target)
    sys.exit(0 if success else 1)


if __name__ == "__main__":
    main()