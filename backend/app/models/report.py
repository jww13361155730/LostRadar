"""举报模型（表 ``reports``，依据 docs/03-数据库设计.md §10、docs/01 FR-09-04）。

要点：
- 同一用户对同一信息只能举报一次：``uq_reports_item_reporter`` 唯一约束兜底，
  服务层先把重复提交转为 409（``code=1005``），唯一约束负责并发场景；
- ``item_id`` 外键 ``RESTRICT``：有举报记录的物品不允许删除（与 ``item_service.delete_item``
  的"有认领/举报记录不可删除"一致，数据库层兜底）；
- ``handled_by`` 外键 ``SET NULL``：处理的管理员账号被删除后举报记录仍保留；
- 状态三值 ``PENDING``/``RESOLVED``/``DISMISSED``，与 ``core.constants`` 共用同一份常量。
"""
from __future__ import annotations

from datetime import datetime

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    String,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.constants import (
    REPORT_REASONS,
    REPORT_STATUSES,
    REPORT_STATUS_PENDING,
)
from app.database.base import Base
from app.models.item import Item
from app.models.user import User

_STATUS_SQL = ", ".join(f"'{status}'" for status in REPORT_STATUSES)
_REASON_SQL = ", ".join(f"'{reason}'" for reason in REPORT_REASONS)


class Report(Base):
    """举报记录（物品 1:N，举报人 1:N）。"""

    __tablename__ = "reports"
    __table_args__ = (
        CheckConstraint(f"status IN ({_STATUS_SQL})", name="status"),
        CheckConstraint(f"reason IN ({_REASON_SQL})", name="reason"),
        UniqueConstraint("item_id", "reporter_id", name="uq_reports_item_reporter"),
        Index("ix_reports_status", "status"),
        Index("ix_reports_item_id", "item_id"),
        {"sqlite_autoincrement": True},
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    item_id: Mapped[int] = mapped_column(
        ForeignKey("items.id", ondelete="RESTRICT"), nullable=False
    )
    reporter_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    reason: Mapped[str] = mapped_column(String(20), nullable=False)
    description: Mapped[str | None] = mapped_column(String(500), nullable=True)
    status: Mapped[str] = mapped_column(
        String(15),
        nullable=False,
        default=REPORT_STATUS_PENDING,
        server_default=REPORT_STATUS_PENDING,
    )
    handled_by: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    handle_note: Mapped[str | None] = mapped_column(String(255), nullable=True)
    handled_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=datetime.now
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=datetime.now, onupdate=datetime.now
    )

    item: Mapped[Item] = relationship()
    # 与 users 之间有两条外键，必须显式指定 foreign_keys，否则 SQLAlchemy 无法判定关系
    reporter: Mapped[User] = relationship(foreign_keys=[reporter_id])
    handler: Mapped[User | None] = relationship(foreign_keys=[handled_by])

    def __repr__(self) -> str:  # pragma: no cover - 仅调试用
        return f"<Report id={self.id} item_id={self.item_id} status={self.status}>"
