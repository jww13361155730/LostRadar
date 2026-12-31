"""Alembic 迁移环境（连接、元数据与 SQLite 批量模式都在这里配置）。

关键点：
1. 数据库地址来自 ``settings.DATABASE_URL``（或程序化传入的 ``sqlalchemy.url``），
   不写死在 ``alembic.ini``；
2. 复用 ``app.database.session.build_engine()`` 建连，因此迁移连接同样带
   ``PRAGMA foreign_keys=ON`` 与 ``PRAGMA busy_timeout``；
3. ``target_metadata = Base.metadata``，并通过 ``import app.models`` 让所有模型完成注册；
4. SQLite 不支持修改列，``render_as_batch=True`` 让 Alembic 走
   "建新表 → 拷数据 → 改名 → 重建索引/约束" 的批量模式；
5. ``compare_type=True``：autogenerate 时能发现字段类型变化；
6. 不调用 ``fileConfig``，避免覆盖应用自己的日志配置。
"""
from __future__ import annotations

from alembic import context

from app import models  # noqa: F401  导入即注册全部模型到 Base.metadata
from app.core.config import settings
from app.database.base import Base
from app.database.session import build_engine

config = context.config
target_metadata = Base.metadata


def _database_url() -> str:
    """优先使用程序化传入的 URL（测试/工具），否则用 settings 里的正式配置。"""
    return config.get_main_option("sqlalchemy.url") or settings.DATABASE_URL


def _configure_kwargs() -> dict[str, object]:
    """离线/在线模式共用的配置项。"""
    return {
        "target_metadata": target_metadata,
        "compare_type": True,
        "render_as_batch": True,  # SQLite 批量迁移模式
    }


def run_migrations_offline() -> None:
    """离线模式：只生成 SQL，不连接数据库（alembic upgrade --sql）。"""
    context.configure(
        url=_database_url(),
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        **_configure_kwargs(),
    )
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    """在线模式：连接真实数据库执行迁移。"""
    connectable = build_engine(_database_url())
    try:
        with connectable.connect() as connection:
            context.configure(connection=connection, **_configure_kwargs())
            with context.begin_transaction():
                context.run_migrations()
    finally:
        connectable.dispose()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
