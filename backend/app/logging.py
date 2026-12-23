"""日志配置模块

使用 structlog + ProcessorFormatter 桥接标准库 logging，
实现系统日志 / 操作日志 / 错误日志三分类正确路由。

日志文件：
  - app.log         系统日志（INFO 及以上）
  - operations.log  操作日志（业务操作流水）
  - error.log       错误日志（ERROR 级别，便于优先关注）

敏感信息脱敏：SENSITIVE_FIELDS 配置的字段值替换为 ***，防止日志泄露。
"""

import logging
from logging.handlers import RotatingFileHandler

import structlog

from app.config import settings


def _sensitive_fields_processor(logger, method_name, event_dict):
    """敏感信息脱敏 processor

    遍历日志事件的键值对，对 SENSITIVE_FIELDS 中的字段值替换为 ***。
    """
    sensitive = settings.sensitive_fields_list
    for key in list(event_dict.keys()):
        if key in sensitive:
            event_dict[key] = "***"
    return event_dict


def _build_processor_formatter() -> structlog.stdlib.ProcessorFormatter:
    """构建 structlog -> stdlib 桥接的 ProcessorFormatter"""
    return structlog.stdlib.ProcessorFormatter(
        processors=[
            structlog.stdlib.ProcessorFormatter.remove_processors_meta,
            structlog.processors.TimeStamper(fmt="iso", utc=False),
            structlog.processors.JSONRenderer(),
        ],
    )


def init_logging():
    """初始化日志系统，由 main.py 在启动时显式调用

    使用 RotatingFileHandler 实现日志轮转（10MB x 5 份），
    通过 ProcessorFormatter 将 structlog 输出正确路由到对应文件。
    """
    settings.LOGS_DIR.mkdir(parents=True, exist_ok=True)

    # 共享的 structlog 预处理器链（在 structlog.configure 中使用）
    shared_processors = [
        structlog.contextvars.merge_contextvars,
        structlog.stdlib.add_log_level,
        structlog.stdlib.add_logger_name,
        _sensitive_fields_processor,
    ]

    # 配置 structlog，使用 stdlib 的 LoggerFactory 桥接
    structlog.configure(
        processors=shared_processors + [structlog.stdlib.ProcessorFormatter.wrap_for_formatter],
        wrapper_class=structlog.make_filtering_bound_logger(logging.INFO),
        context_class=dict,
        logger_factory=structlog.stdlib.LoggerFactory(),
        cache_logger_on_first_use=True,
    )

    # 清除根 logger 已有 handler
    root_logger = logging.getLogger()
    root_logger.handlers.clear()
    root_logger.setLevel(logging.INFO)

    formatter = _build_processor_formatter()

    # --- 系统日志 (app.log) ---
    app_handler = RotatingFileHandler(
        settings.LOGS_DIR / "app.log",
        maxBytes=10 * 1024 * 1024,
        backupCount=5,
        encoding="utf-8",
    )
    app_handler.setLevel(logging.INFO)
    app_handler.setFormatter(formatter)
    root_logger.addHandler(app_handler)

    # --- 操作日志 (operations.log) ---
    ops_handler = RotatingFileHandler(
        settings.LOGS_DIR / "operations.log",
        maxBytes=10 * 1024 * 1024,
        backupCount=5,
        encoding="utf-8",
    )
    ops_handler.setLevel(logging.INFO)
    ops_handler.setFormatter(formatter)
    ops_logger = logging.getLogger("operations")
    ops_logger.handlers.clear()
    ops_logger.addHandler(ops_handler)
    ops_logger.setLevel(logging.INFO)
    ops_logger.propagate = False

    # --- 错误日志 (error.log) ---
    err_handler = RotatingFileHandler(
        settings.LOGS_DIR / "error.log",
        maxBytes=10 * 1024 * 1024,
        backupCount=5,
        encoding="utf-8",
    )
    err_handler.setLevel(logging.ERROR)
    err_handler.setFormatter(formatter)
    err_logger = logging.getLogger("errors")
    err_logger.handlers.clear()
    err_logger.addHandler(err_handler)
    err_logger.setLevel(logging.ERROR)
    err_logger.propagate = False


def get_logger(name: str = "app"):
    """获取 structlog 日志器

    Args:
        name: 日志器名称，"operations" 路由到 operations.log，
              "errors" 路由到 error.log，其余路由到 app.log
    """
    return structlog.get_logger(name)


def set_log_level(level: str):
    """运行时动态切换日志级别

    Args:
        level: "DEBUG" / "INFO" / "WARN" / "ERROR"
    """
    level_map = {
        "DEBUG": logging.DEBUG,
        "INFO": logging.INFO,
        "WARN": logging.WARNING,
        "ERROR": logging.ERROR,
    }
    numeric_level = level_map.get(level.upper(), logging.INFO)
    logging.getLogger().setLevel(numeric_level)
    logging.getLogger("operations").setLevel(numeric_level)
    logging.getLogger("errors").setLevel(numeric_level)
    structlog.configure(
        wrapper_class=structlog.make_filtering_bound_logger(numeric_level),
    )
