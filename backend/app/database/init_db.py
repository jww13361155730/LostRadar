"""数据库初始化：建库文件 → 开 WAL → 执行 Alembic 迁移到最新版本。

为什么不再用 ``create_all``：
``create_all`` 只创建"缺失的表"，对已存在的表**不会加字段/改约束**。
一旦开发库先建好了 ``users``，之后模型加了字段，``create_all`` 什么都不做，
接口就会报 ``no such column``。迁移脚本把每次结构变更都记录成可审查、可重放的版本。

启动行为：
- ``APP_ENV=development`` / ``test``：启动时自动 ``alembic upgrade head``（幂等）；
- ``APP_ENV=production``：默认**不自动迁移**（``settings.auto_migrate`` 为 False），
  只写一条警告日志，必须由人工确认后执行迁移。
"""
from __future__ import annotations

import logging
from datetime import datetime

from alembic import command
from alembic.autogenerate import compare_metadata
from alembic.config import Config
from alembic.migration import MigrationContext
from alembic.script import ScriptDirectory
from sqlalchemy import select
from sqlalchemy.engine import Engine
from sqlalchemy.orm import sessionmaker

from app.core.config import BACKEND_DIR, settings
from app.database import session as session_module
from app.database.base import Base

logger = logging.getLogger(__name__)

ALEMBIC_INI = BACKEND_DIR / "alembic.ini"
MIGRATIONS_DIR = BACKEND_DIR / "migrations"

# 分类种子数据（docs/03 §14）：按 sort_order 排序，名称唯一，重复启动只补缺失项
CATEGORY_SEEDS: tuple[tuple[str, str, int], ...] = (
    ("电子设备", "devices", 1),
    ("证件卡片", "badge", 2),
    ("钱包钥匙", "wallet", 3),
    ("学习用品", "menu_book", 4),
    ("衣物配饰", "checkroom", 5),
    ("其他", "category", 6),
)


class SchemaNotCurrentError(RuntimeError):
    """数据库结构没有达到最新版本（或与模型不一致）：拒绝带着错误结构继续启动。"""


def build_alembic_config(database_url: str | None = None) -> Config:
    """构造 Alembic 配置：脚本位置写绝对路径，数据库地址来自 settings（或显式传入）。"""
    config = Config(str(ALEMBIC_INI))
    config.set_main_option("script_location", str(MIGRATIONS_DIR))
    # ConfigParser 会把 % 当插值符号，URL 里若有 % 必须转义成 %%
    url = (database_url or settings.DATABASE_URL).replace("%", "%%")
    config.set_main_option("sqlalchemy.url", url)
    return config


def upgrade_to_head(database_url: str | None = None) -> None:
    """把数据库结构升级到最新版本（已经是最新版本时不做任何改动）。"""
    command.upgrade(build_alembic_config(database_url), "head")


def head_revision() -> str | None:
    """读取迁移脚本里的最新版本号（不连接数据库）。"""
    return ScriptDirectory.from_config(build_alembic_config()).get_current_head()


def assert_schema_current(target_engine: Engine | None = None) -> None:
    """**只读**结构自检：版本必须是 head，并且模型与库结构零差异。

    为什么必须有它：关闭自动迁移后，如果"不迁移也不检查"，服务就可能带着旧结构运行，
    接口在运行时才报 ``no such column`` / ``no such table``。这里把问题提前到启动阶段，
    并且只执行 ``SELECT`` 与结构反射，不写任何数据。

    三类失败：
    1. ``alembic_version`` 不存在或为空 → 没迁移过；
    2. 当前版本 != head → 少执行了迁移；
    3. ``compare_metadata`` 有差异 → 库结构被手工改过（例如缺索引）。
    """
    target = target_engine or session_module.engine
    expected = head_revision()

    with target.connect() as connection:
        context = MigrationContext.configure(connection)
        current = context.get_current_revision()
        if current is None:
            raise SchemaNotCurrentError(
                f"数据库没有迁移版本记录（alembic_version 为空）：请先执行 `alembic upgrade head`"
                f"（数据库={target.url}，目标版本={expected}）"
            )
        if expected is not None and current != expected:
            raise SchemaNotCurrentError(
                f"数据库结构版本落后：当前={current}，最新={expected}；"
                f"请执行 `alembic upgrade head` 后再启动"
            )
        diffs = compare_metadata(context, Base.metadata)

    if diffs:
        for diff in diffs[:10]:
            logger.error("结构差异 | %s", diff)
        raise SchemaNotCurrentError(
            f"数据库结构与模型不一致（{len(diffs)} 处），请用 Alembic 迁移修正，不要手工改库：{diffs[:3]}"
        )

    logger.info("数据库结构自检通过 | 版本=%s | %s", current, target.url)


def seed_categories(target_engine: Engine | None = None) -> int:
    """幂等写入 6 条分类种子数据，返回本次新增的条数。

    为什么用"按名称查重"而不是"表空才插入"：管理员以后可能新增自定义分类，
    或停用某个种子分类；这里只补缺失的种子，不会覆盖已有数据、也不会重复插入。
    """
    from app.models.category import Category

    target = target_engine or session_module.engine
    factory = sessionmaker(bind=target, autoflush=False)
    now = datetime.now()
    added = 0
    with factory() as session:
        existing = set(session.scalars(select(Category.name)))
        for name, icon, sort_order in CATEGORY_SEEDS:
            if name in existing:
                continue
            session.add(
                Category(
                    name=name,
                    icon=icon,
                    sort_order=sort_order,
                    created_at=now,
                    updated_at=now,
                )
            )
            added += 1
        session.commit()
    if added:
        logger.info("分类种子数据已写入 | %d 条 | %s", added, target.url)
    return added


def init_database(target_engine: Engine | None = None) -> None:
    """初始化数据库（幂等）：WAL →（按配置）迁移到最新版本 → 只读结构自检 → 分类种子。"""
    target = target_engine or session_module.engine

    # 1. 打开一次连接（SQLite 文件不存在时会自动创建）并切换 WAL
    session_module.enable_wal_mode(target)

    # 2. 导入模型包：保证所有 ORM 模型都注册到 Base.metadata（迁移与自检都依赖它）
    from app import models  # noqa: F401

    # 3. 自动迁移（开发环境默认关闭，见 config.auto_migrate 的说明）
    if settings.auto_migrate:
        database_url = target.url.render_as_string(hide_password=False)
        upgrade_to_head(database_url)
        logger.info("数据库迁移完成 | %s | 目标版本=head", target.url)
    else:
        logger.warning(
            "已跳过自动迁移（APP_ENV=%s，DB_AUTO_MIGRATE=%s）："
            "如确需迁移，请人工确认后执行 `alembic upgrade head`",
            settings.APP_ENV,
            settings.DB_AUTO_MIGRATE,
        )

    # 4. 无论是否迁移，都做一次只读结构自检（不允许"不迁移也不检查"）
    assert_schema_current(target)

    # 5. 分类种子（幂等；结构自检通过后才写数据）
    seed_categories(target)
