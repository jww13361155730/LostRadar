"""操作 / 处理日志模型（表 ``audit_logs``，依据 docs/03-数据库设计.md §12）。

要点：
- 记录**管理员全部写操作**，以及物品/认领的关键流转（阶段3/4 起就以同样结构写入，
  本表创建前 ``claim_service._write_audit_log`` 用 ``inspect().has_table()`` 静默跳过，
  建表后同一段代码自动生效）；
- ``operator_username`` 是**快照**：操作人被删除后仍能追溯是谁操作的，
  因此 ``operator_id`` 外键用 ``SET NULL`` 而不是 ``CASCADE``；
- 日志只增不改：没有 ``updated_at``，也不提供任何修改/删除接口；
- ``action`` / ``target_type`` 取值集中在 ``core.constants``，但**不加 CHECK 约束**：
  动作清单会随功能扩展，数据库不应对新动作报错。
"""
from __future__ import annotations

from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Index, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from app.database.base import Base


class AuditLog(Base):
    """操作日志（只追加，不更新）。"""

    __tablename__ = "audit_logs"
    __table_args__ = (
        Index("ix_audit_logs_operator_id", "operator_id"),
        Index("ix_audit_logs_target", "target_type", "target_id"),
        Index("ix_audit_logs_created_at", "created_at"),
        {"sqlite_autoincrement": True},
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    operator_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    operator_username: Mapped[str | None] = mapped_column(String(50), nullable=True)
    action: Mapped[str] = mapped_column(String(50), nullable=False)
    target_type: Mapped[str | None] = mapped_column(String(30), nullable=True)
    target_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    detail: Mapped[str | None] = mapped_column(String(500), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=datetime.now
    )

    def __repr__(self) -> str:  # pragma: no cover - 仅调试用
        return f"<AuditLog id={self.id} action={self.action} target={self.target_type}:{self.target_id}>"
