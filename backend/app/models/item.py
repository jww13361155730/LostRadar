"""物品模型（表 ``items``，依据 docs/03-数据库设计.md §5）。

要点：
- ``status`` 默认 ``PENDING``（发布后先等管理员审核，阶段3 只做发布/编辑/删除，审核在阶段6）；
- ``category_id`` / ``user_id`` 都是 ``RESTRICT``：分类或用户被引用后不能物理删除；
- 匹配**不是**状态：不存在 ``MATCHED``，匹配只由接口派生字段 ``match_hint`` 表达（阶段5）；
- 图片与物品 1:N，``sort_order`` 最小的一张是封面（见 ``ItemImage``）。
"""
from __future__ import annotations

from datetime import datetime

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.constants import (
    ITEM_STATUSES,
    ITEM_STATUS_PENDING,
    ITEM_TYPES,
)
from app.database.base import Base
from app.models.category import Category
from app.models.user import User

_STATUS_SQL = ", ".join(f"'{status}'" for status in ITEM_STATUSES)
_TYPE_SQL = ", ".join(f"'{item_type}'" for item_type in ITEM_TYPES)


class Item(Base):
    """失物（LOST）/ 招领（FOUND）信息。"""

    __tablename__ = "items"
    __table_args__ = (
        CheckConstraint(f"item_type IN ({_TYPE_SQL})", name="type"),
        CheckConstraint(f"status IN ({_STATUS_SQL})", name="status"),
        Index("ix_items_type_status", "item_type", "status"),
        Index("ix_items_status_created", "status", "created_at"),
        Index("ix_items_event_time", "event_time"),
        {"sqlite_autoincrement": True},
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    item_type: Mapped[str] = mapped_column(String(10), nullable=False)
    title: Mapped[str] = mapped_column(String(100), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    category_id: Mapped[int] = mapped_column(
        ForeignKey("categories.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    location: Mapped[str] = mapped_column(String(150), nullable=False)
    event_time: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    contact: Mapped[str] = mapped_column(String(120), nullable=False)
    status: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default=ITEM_STATUS_PENDING,
        server_default=ITEM_STATUS_PENDING,
    )
    reject_reason: Mapped[str | None] = mapped_column(String(255), nullable=True)
    view_count: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default="0"
    )
    returned_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=datetime.now
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=datetime.now, onupdate=datetime.now
    )

    category: Mapped[Category] = relationship()
    publisher: Mapped[User] = relationship()
    images: Mapped[list["ItemImage"]] = relationship(
        back_populates="item",
        cascade="all, delete-orphan",
        order_by="ItemImage.sort_order",
    )

    def __repr__(self) -> str:  # pragma: no cover - 仅调试用
        return f"<Item id={self.id} type={self.item_type} status={self.status}>"
