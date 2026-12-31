"""系统公告模型（表 ``announcements``，依据 docs/03-数据库设计.md §11、docs/01 FR-09-06）。

要点：
- ``is_published=0`` 表示草稿，公开接口（公告列表 / 首页聚合）只返回已发布公告；
- ``published_at`` 在**首次发布**时写入，编辑草稿不影响它；取消发布（回到草稿）保留原时间；
- ``publisher_id`` 外键 ``SET NULL``：发布管理员被删除后公告保留；
- 组合索引 ``ix_announcements_published(is_published, published_at)`` 对应公开列表的
  "已发布 + 按发布时间倒序"查询。
"""
from __future__ import annotations

from datetime import datetime

from sqlalchemy import Boolean, DateTime, ForeignKey, Index, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base
from app.models.user import User


class Announcement(Base):
    """系统公告（管理员维护）。"""

    __tablename__ = "announcements"
    __table_args__ = (
        Index("ix_announcements_published", "is_published", "published_at"),
        {"sqlite_autoincrement": True},
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    title: Mapped[str] = mapped_column(String(100), nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    publisher_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    is_pinned: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default="0"
    )
    is_published: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default="1"
    )
    published_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=datetime.now
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=datetime.now, onupdate=datetime.now
    )

    publisher: Mapped[User | None] = relationship()

    def __repr__(self) -> str:  # pragma: no cover - 仅调试用
        return f"<Announcement id={self.id} title={self.title!r} published={self.is_published}>"
