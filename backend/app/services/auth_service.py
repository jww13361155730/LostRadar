"""认证服务：注册、登录、改密（业务规则在这一层，路由不写判断）。

事务约定（docs/02 §10.1）：服务层负责 commit/rollback。
唯一性先做"预检查"给出友好提示，再由数据库唯一约束兜底（并发注册时 IntegrityError → 409）。
"""
from __future__ import annotations

import logging
from datetime import datetime

from sqlalchemy import func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.constants import ROLE_USER, USER_STATUS_ACTIVE
from app.core.exceptions import (
    BusinessError,
    ConflictError,
    PermissionDeniedError,
    UnauthorizedError,
)
from app.core.security import hash_password, verify_password
from app.models.user import User
from app.schemas.auth import RegisterRequest

logger = logging.getLogger(__name__)

INVALID_CREDENTIALS_MESSAGE = "账号或密码错误"


def register(db: Session, payload: RegisterRequest) -> User:
    """注册普通用户：默认角色 USER、状态 ACTIVE，密码只存 bcrypt 哈希。"""
    username = payload.username.strip()
    email = str(payload.email).strip().lower()

    if db.scalar(select(User.id).where(User.username == username)) is not None:
        raise ConflictError("该用户名已被使用")
    if db.scalar(select(User.id).where(func.lower(User.email) == email)) is not None:
        raise ConflictError("该邮箱已被注册")

    user = User(
        username=username,
        email=email,
        password_hash=hash_password(payload.password),
        nickname=(payload.nickname or username).strip(),
        role=ROLE_USER,
        status=USER_STATUS_ACTIVE,
        must_change_password=False,
    )
    db.add(user)
    try:
        db.commit()
    except IntegrityError:  # 并发注册撞上唯一约束
        db.rollback()
        logger.warning("注册唯一约束冲突 | username=%s", username)
        raise ConflictError("该用户名或邮箱已被使用") from None
    db.refresh(user)
    return user


def authenticate(db: Session, account: str, password: str) -> User:
    """登录：支持用户名或邮箱；密码错误统一提示，避免暴露"账号是否存在"。"""
    account = account.strip()
    user = db.scalar(
        select(User).where(
            or_(User.username == account, func.lower(User.email) == account.lower())
        )
    )
    if user is None or not verify_password(password, user.password_hash):
        raise UnauthorizedError(INVALID_CREDENTIALS_MESSAGE)
    if not user.is_active:
        # 密码正确但账号被禁用 → 403（与 docs/06 阶段2 第 7 条一致）
        raise PermissionDeniedError("账号已被禁用")

    user.last_login_at = datetime.now()
    db.commit()
    db.refresh(user)
    return user


def change_password(db: Session, user: User, old_password: str, new_password: str) -> User:
    """改密：校验旧密码、新旧不能相同；成功后清除 must_change_password 标志。"""
    if not verify_password(old_password, user.password_hash):
        raise BusinessError("原密码不正确")
    if old_password == new_password:
        raise BusinessError("新密码不能与原密码相同")

    user.password_hash = hash_password(new_password)
    user.must_change_password = False
    user.updated_at = datetime.now()
    db.commit()
    db.refresh(user)
    return user
