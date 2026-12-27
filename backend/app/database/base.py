"""SQLAlchemy 声明式基类（所有 ORM 模型的公共父类）。

- 每个模型都继承 ``Base``，表定义会自动收集到 ``Base.metadata``；
- 建表统一用 ``Base.metadata.create_all(bind=engine)``（第一版不引入 Alembic 迁移工具）；
- 阶段1 只建立基类，十张业务表的模型在阶段3 起按 docs/03-数据库设计.md 逐步添加。
"""
from __future__ import annotations

from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    """所有 ORM 模型的公共基类。"""
