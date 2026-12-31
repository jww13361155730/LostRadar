"""收藏模型（表 ``favorites``，依据 docs/03-数据库设计.md §8）。

要点：
- 同一用户对同一物品只能收藏一次（``uq_favorites_user_item``）；
- ``user_id`` / ``item_id`` 外键都是 ``CASCADE``：物品或账号被删除后收藏记录自动清理，
  不会出现"收藏指向不存在的物品"；
- 只存 ``created_at``（收藏没有"更新时间"语义）。
"""
from __future__ import annotations

from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.database.base import Base


class Favorite(Base):
    """收藏记录（用户 1:N，物品 1:N）。"""

    __tablename__ = "favorites"
    __table_args__ = (
        UniqueConstraint("user_id", "item_id", name="uq_favorites_user_item"),
        {"sqlite_autoincrement": True},
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    item_id: Mapped[int] = mapped_column(
        ForeignKey("items.id", ondelete="CASCADE"), nullable=False, index=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=datetime.now
    )

    def __repr__(self) -> str:  # pragma: no cover - 仅调试用
        return f"<Favorite id={self.id} user_id={self.user_id} item_id={self.item_id}>"
