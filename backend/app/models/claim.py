"""认领申请模型（表 ``claims``，依据 docs/03-数据库设计.md §7、docs/09 §2、§10.1）。

要点：
- 5 种状态：``PENDING``/``APPROVED``/``REJECTED``/``WITHDRAWN``/``CANCELLED``；
  ``CANCELLED``（已终止）只能由"物品 ``PROCESSING`` → ``CLOSED``"的同一事务派生（``close_item_tx``），
  **没有任何接口能直接产生它**；
- 两个时间字段语义不同（v1.3）：
  ``handled_at`` = 发布者处理该申请的时间（同意/拒绝时写入）；
  ``terminal_at`` = 该申请进入终态（``REJECTED``/``WITHDRAWN``/``CANCELLED``）的时间。
  ``APPROVED`` **不是终态**，因此只有 ``handled_at``、``terminal_at`` 必须为 NULL；
- 两条**部分唯一索引**：
  ``uq_claims_active``：同一人对同一物品最多一条进行中（``PENDING``/``APPROVED``）申请；
  ``uq_claims_one_approved``：同一物品最多一条 ``APPROVED``（并发兜底，与物品状态不变式一致）；
- 两条表级 CHECK 把上面两个时间字段的取值钉死在数据库里（``ck_claims_handled_at`` /
  ``ck_claims_terminal_at``），服务层写错会被数据库直接拒绝。
"""
from __future__ import annotations

from datetime import datetime

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    String,
    Text,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.constants import CLAIM_STATUSES, CLAIM_STATUS_PENDING
from app.database.base import Base
from app.models.item import Item
from app.models.user import User

_STATUS_SQL = ", ".join(f"'{status}'" for status in CLAIM_STATUSES)

# handled_at 有值 ⇔ 发布者处理过（APPROVED/REJECTED/CANCELLED）；PENDING/WITHDRAWN 必须为 NULL
_HANDLED_AT_CHECK = (
    "(status IN ('PENDING', 'WITHDRAWN') AND handled_at IS NULL) OR "
    "(status IN ('APPROVED', 'REJECTED', 'CANCELLED') AND handled_at IS NOT NULL)"
)
# terminal_at 有值 ⇔ 已进入终态（REJECTED/WITHDRAWN/CANCELLED）；PENDING/APPROVED 必须为 NULL
_TERMINAL_AT_CHECK = (
    "(status IN ('PENDING', 'APPROVED') AND terminal_at IS NULL) OR "
    "(status IN ('REJECTED', 'WITHDRAWN', 'CANCELLED') AND terminal_at IS NOT NULL)"
)


class Claim(Base):
    """认领申请（物品 1:N，申请人 1:N）。"""

    __tablename__ = "claims"
    __table_args__ = (
        CheckConstraint(f"status IN ({_STATUS_SQL})", name="status"),
        CheckConstraint(_HANDLED_AT_CHECK, name="handled_at"),
        CheckConstraint(_TERMINAL_AT_CHECK, name="terminal_at"),
        Index(
            "uq_claims_active",
            "item_id",
            "applicant_id",
            unique=True,
            sqlite_where=text("status IN ('PENDING', 'APPROVED')"),
        ),
        Index(
            "uq_claims_one_approved",
            "item_id",
            unique=True,
            sqlite_where=text("status = 'APPROVED'"),
        ),
        {"sqlite_autoincrement": True},
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    item_id: Mapped[int] = mapped_column(
        ForeignKey("items.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    applicant_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    message: Mapped[str] = mapped_column(Text, nullable=False)
    verification_info: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(
        String(15),
        nullable=False,
        default=CLAIM_STATUS_PENDING,
        server_default=CLAIM_STATUS_PENDING,
        index=True,
    )
    reject_reason: Mapped[str | None] = mapped_column(String(255), nullable=True)
    handled_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    terminal_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=datetime.now
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=datetime.now, onupdate=datetime.now
    )

    item: Mapped[Item] = relationship()
    applicant: Mapped[User] = relationship()

    def __repr__(self) -> str:  # pragma: no cover - 仅调试用
        return f"<Claim id={self.id} item_id={self.item_id} status={self.status}>"
