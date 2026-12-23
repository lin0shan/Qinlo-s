"""物料编码生成服务

规则：大类前缀 + 6 位流水号，按大类独立递增。
示例：RM000001（原材料第 1 项）、ST000032（标准件第 32 项）。
编码为业务唯一键，生成后永不变更；技术主键仍为自增 id。
"""
import threading
from contextlib import contextmanager

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.config import MATERIAL_CODE_PREFIXES
from app.core.inventory.models.material import Material

# 单据/物料编码生成串行锁：编号规则为"查最大值+1"，需覆盖生成到落库的临界区，
# 避免并发提交时多个事务取到同一流水号触发唯一键冲突。
_code_lock = threading.Lock()


@contextmanager
def code_transaction_lock():
    """编码生成临界区锁（生成编号到事务提交期间串行化）"""
    with _code_lock:
        yield


def is_valid_prefix(prefix: str) -> bool:
    """校验大类前缀是否在固定枚举内"""
    return prefix in MATERIAL_CODE_PREFIXES


def generate_material_code(db: Session, prefix: str) -> str:
    """按大类生成下一个物料编码

    Args:
        db: 数据库会话
        prefix: 大类前缀（RM/ST/AU/SF/FG）

    Returns:
        形如 RM000001 的编码

    Raises:
        ValueError: 前缀不在固定枚举内
    """
    if not is_valid_prefix(prefix):
        raise ValueError(f"无效的大类前缀: {prefix}，允许值: {list(MATERIAL_CODE_PREFIXES)}")

    pattern = f"{prefix}%"
    max_code = (
        db.query(func.max(Material.code))
        .filter(Material.code.like(pattern))
        .scalar()
    )
    if max_code:
        seq = int(max_code[len(prefix):]) + 1
    else:
        seq = 1
    return f"{prefix}{seq:06d}"


def validate_material_code(code: str) -> bool:
    """校验编码格式是否符合规则：2 位大写前缀 + 6 位数字"""
    if len(code) != 8:
        return False
    prefix = code[:2]
    seq = code[2:]
    return is_valid_prefix(prefix) and seq.isdigit()
