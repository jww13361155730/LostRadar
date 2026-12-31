"""分类模型（表 ``categories``，依据 docs/03-数据库设计.md §4、§14）。

分类是**管理员维护的字典表**：物品用 ``category_id`` 外键引用，而不是直接存分类名，
这样分类改名不会影响历史物品。第一版不提供管理接口（阶段6 才做），
启动时由 ``init_db.seed_categories()`` 幂等写入 6 条种子数据。
"""
from __future__ import annotations

from datetime import datetime

from sqlalchemy import Boolean, DateTime, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from app.database.base import Base


class Category(Base):
    """物品分类（电子设备、证件卡片、钱包钥匙、学习用品、衣物配饰、其他）。"""

    __tablename__ = "categories"
    __table_args__ = {"sqlite_autoincrement": True}

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(50), nullable=False, unique=True)
    icon: Mapped[str | None] = mapped_column(String(50), nullable=True)
    description: Mapped[str | None] = mapped_column(String(200), nullable=True)
    sort_order: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default="0"
    )
    is_active: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default="1", index=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=datetime.now
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=datetime.now, onupdate=datetime.now
    )

    def __repr__(self) -> str:  # pragma: no cover - 仅调试用
        return f"<Category id={self.id} name={self.name!r}>"
