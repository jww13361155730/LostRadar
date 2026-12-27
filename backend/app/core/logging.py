"""日志配置（依据 docs/02-系统架构设计.md §8）。

- 只用标准库 ``logging``，不引入额外依赖；
- 双路输出：控制台（开发观察）+ ``logs/backend.log``（单文件 5MB，保留 5 个）；
- 格式：``时间 | 级别 | 模块 | 消息``；
- 不记录密码明文、JWT 完整字符串、认领验证信息全文。
"""
from __future__ import annotations

import logging
from logging.handlers import RotatingFileHandler

from app.core.config import PROJECT_ROOT

LOG_FORMAT = "%(asctime)s | %(levelname)s | %(name)s | %(message)s"
LOG_DATE_FORMAT = "%Y-%m-%d %H:%M:%S"
LOG_FILE = PROJECT_ROOT / "logs" / "backend.log"
LOG_MAX_BYTES = 5 * 1024 * 1024
LOG_BACKUP_COUNT = 5

_configured = False


def configure_logging(level: int | str = logging.INFO) -> None:
    """配置根日志器（只在应用启动时调用一次，重复调用不会重复添加 handler）。"""
    global _configured
    if _configured:
        return

    root_logger = logging.getLogger()
    root_logger.setLevel(level)

    formatter = logging.Formatter(LOG_FORMAT, datefmt=LOG_DATE_FORMAT)

    console_handler = logging.StreamHandler()
    console_handler.setFormatter(formatter)
    root_logger.addHandler(console_handler)

    try:
        LOG_FILE.parent.mkdir(parents=True, exist_ok=True)
        file_handler = RotatingFileHandler(
            LOG_FILE,
            maxBytes=LOG_MAX_BYTES,
            backupCount=LOG_BACKUP_COUNT,
            encoding="utf-8",
        )
        file_handler.setFormatter(formatter)
        root_logger.addHandler(file_handler)
    except OSError as exc:  # 日志文件建不了不该导致服务起不来
        root_logger.warning("无法创建日志文件 %s（%s），本次仅输出到控制台", LOG_FILE, exc)

    _configured = True


def get_logger(name: str) -> logging.Logger:
    """取一个有名字的 logger（模块里通常直接用 ``logging.getLogger(__name__)``）。"""
    return logging.getLogger(name)
