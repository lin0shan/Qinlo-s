"""操作日志统一封装

核心操作（采购入库/出库/工单流转/备份恢复）通过此模块写入 operations.log。
现有 service 层已直接使用 get_logger("operations")，此模块提供统一接口。
"""

from app.logging import get_logger

logger = get_logger("operations")


def log_operation(action: str, **kwargs):
    """记录操作日志

    Args:
        action: 操作名称（如 purchase_inbound / step_start / backup_create）
        **kwargs: 操作上下文参数
    """
    logger.info(action, **kwargs)
