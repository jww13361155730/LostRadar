"""用户模型（表 ``users``，依据 docs/03-数据库设计.md §3）。

要点：
- 密码只存 bcrypt 哈希（``password_hash``），任何地方都不保存明文；
- ``username`` / ``email`` 都能登录，所以两者都必须唯一；
- ``must_change_password`` 为真时，除 3 个白名单接口外的需登录接口一律拒绝（拦截在 dependencies）；
- ``status='DISABLED'`` 的用户不能登录，已签发的旧 token 也会在每次请求校验时被拒绝；
- 时间字段统一由 Python 生成（``datetime.now()``），不使用数据库函数。
"""
from __future__ import annotations

from datetime import datetime

from sqlalchemy import Boolean, CheckConstraint, DateTime, String
from sqlalchemy.orm import Mapped, mapped_column

from app.core.constants import (
    ROLE_ADMIN,
    ROLE_USER,
    USER_STATUS_ACTIVE,
    USER_STATUS_DISABLED,
)
from app.database.base import Base


class User(Base):
    """用户账号。"""

    __tablename__ = "users"
    __table_args__ = (
        CheckConstraint(
            f"role IN ('{ROLE_USER}', '{ROLE_ADMIN}')", name="role_valid"
        ),
        CheckConstraint(
            f"status IN ('{USER_STATUS_ACTIVE}', '{USER_STATUS_DISABLED}')",
            name="status_valid",
        ),
        {"sqlite_autoincrement": True},
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    username: Mapped[str] = mapped_column(String(50), nullable=False, unique=True)
    email: Mapped[str] = mapped_column(String(120), nullable=False, unique=True)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    nickname: Mapped[str] = mapped_column(String(50), nullable=False)
    avatar_url: Mapped[str | None] = mapped_column(String(255), nullable=True)
    phone: Mapped[str | None] = mapped_column(String(20), nullable=True)
    role: Mapped[str] = mapped_column(
        String(10), nullable=False, default=ROLE_USER, server_default=ROLE_USER, index=True
    )
    status: Mapped[str] = mapped_column(
        String(10),
        nullable=False,
        default=USER_STATUS_ACTIVE,
        server_default=USER_STATUS_ACTIVE,
        index=True,
    )
    must_change_password: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default="0"
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=datetime.now
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=datetime.now, onupdate=datetime.now
    )
    last_login_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)

    # ------------------------------------------------------------------ 便捷判断
    @property
    def is_admin(self) -> bool:
        """是否为管理员（权限判断统一走这里，避免到处比较字符串）。"""
        return self.role == ROLE_ADMIN

    @property
    def is_active(self) -> bool:
        """账号是否可用（被禁用的账号一律视为不可用）。"""
        return self.status == USER_STATUS_ACTIVE

    def __repr__(self) -> str:  # pragma: no cover - 仅调试用
        return f"<User id={self.id} username={self.username!r} role={self.role}>"
