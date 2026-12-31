"""SQLAlchemy 声明式基类（所有 ORM 模型的公共父类）。

- 每个模型都继承 ``Base``，表定义会自动收集到 ``Base.metadata``；
- 表结构变更统一由 Alembic 迁移脚本管理（``backend/migrations/versions/``），
  应用启动时执行 ``alembic upgrade head``，不再使用 ``create_all`` 静默建表；
- 十张业务表的模型按 docs/03-数据库设计.md 在各阶段逐步添加。
"""
from __future__ import annotations

from sqlalchemy import MetaData
from sqlalchemy.orm import DeclarativeBase

# 约束/索引的固定命名规则（必须在建第一张表之前定好）：
# 有了固定的名字，Alembic 的 SQLite 批量迁移（建新表→拷数据→改名）才能准确找到并重建约束；
# 否则 SQLite 自动生成的匿名约束名在迁移时无法引用。
NAMING_CONVENTION = {
    "ix": "ix_%(column_0_label)s",
    "uq": "uq_%(table_name)s_%(column_0_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
    "pk": "pk_%(table_name)s",
}


class Base(DeclarativeBase):
    """所有 ORM 模型的公共基类（共享带命名约定的 MetaData）。"""

    metadata = MetaData(naming_convention=NAMING_CONVENTION)
