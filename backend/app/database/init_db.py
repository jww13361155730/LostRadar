"""数据库初始化：建库文件 → 开 WAL → 注册模型 → create_all 建表。

``init_database()`` 在 FastAPI 启动（lifespan）时调用一次；
pytest 的会话级 fixture 也会调用它来重建测试库（``APP_ENV=test``）。
"""
from __future__ import annotations

import logging

from sqlalchemy.engine import Engine

from app.database import session as session_module
from app.database.base import Base

logger = logging.getLogger(__name__)


def init_database(target_engine: Engine | None = None) -> None:
    """初始化数据库（幂等：库/表已存在时不会改动已有数据）。"""
    target = target_engine or session_module.engine

    # 1. 打开一次连接（SQLite 文件不存在时会自动创建）并切换 WAL
    session_module.enable_wal_mode(target)

    # 2. 导入模型包：保证所有 ORM 模型都注册到 Base.metadata（延迟导入避免循环引用）
    from app import models  # noqa: F401

    # 3. 建表：只创建 Base.metadata 里已注册、且库里还不存在的表
    Base.metadata.create_all(bind=target)

    table_names = sorted(Base.metadata.tables)
    logger.info(
        "数据库初始化完成 | %s | 已注册表: %s",
        target.url,
        ", ".join(table_names) if table_names else "（阶段1 尚无业务表）",
    )
