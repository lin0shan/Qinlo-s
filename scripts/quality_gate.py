"""质量门禁脚本

后端质量检查：ruff + mypy + alembic 迁移校验。
任一环节失败则退出码非零，ci.bat 据此阻断。

用法：
    python scripts/quality_gate.py
"""

import subprocess
import sys


def run_check(name: str, cmd: list[str]) -> bool:
    """执行一个检查命令，返回是否通过"""
    print(f"\n{'=' * 60}")
    print(f"  [检查] {name}")
    print(f"{'=' * 60}")
    result = subprocess.run(cmd, cwd="backend")
    if result.returncode == 0:
        print(f"  [通过] {name}")
        return True
    print(f"  [失败] {name}")
    return False


def main():
    checks = [
        ("ruff 代码风格", ["ruff", "check", "."]),
        ("mypy 类型检查", ["mypy", "app"]),
        ("alembic 迁移校验", ["alembic", "upgrade", "head"]),
    ]

    all_passed = True
    for name, cmd in checks:
        if not run_check(name, cmd):
            all_passed = False

    print(f"\n{'=' * 60}")
    if all_passed:
        print("  质量门禁全部通过")
        sys.exit(0)
    else:
        print("  质量门禁未通过，请修复上述问题")
        sys.exit(1)


if __name__ == "__main__":
    main()