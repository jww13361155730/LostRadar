"""站内通知模型（表 ``notifications``，依据 docs/03-数据库设计.md §9、docs/01 FR-07）。

要点：
- ``related_item_id`` / ``related_claim_id`` **故意不加外键**：通知是历史消息，
  原物品即使被删除，通知仍应可读可点（点进去提示"信息不存在"即可）；
- ``user_id`` 外键 ``CASCADE``：账号被物理删除时才清理其通知；
- 未读数统计走组合索引 ``ix_notifications_user_read``。
"""
from __future__ import annotations

from datetime import datetime

from sqlalchemy import Boolean, DateTime, ForeignKey, Index, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from app.database.base import Base


class Notification(Base):
    """站内通知（接收者 1:N）。"""

    __tablename__ = "notifications"
    __table_args__ = (
        Index("ix_notifications_user_read", "user_id", "is_read"),
        Index("ix_notifications_user_created", "user_id", "created_at"),
        {"sqlite_autoincrement": True},
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    type: Mapped[str] = mapped_column(String(30), nullable=False)
    title: Mapped[str] = mapped_column(String(100), nullable=False)
    content: Mapped[str] = mapped_column(String(500), nullable=False)
    related_item_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    related_claim_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    is_read: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default="0"
    )
    read_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=datetime.now
    )

    def __repr__(self) -> str:  # pragma: no cover - 仅调试用
        return f"<Notification id={self.id} user_id={self.user_id} type={self.type}>"
