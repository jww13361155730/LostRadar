"""用户服务：公开资料查询、资料修改、个人统计。"""
from __future__ import annotations

import logging
from datetime import datetime

from sqlalchemy import func, inspect, select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.exceptions import ConflictError, NotFoundError
from app.models.user import User
from app.schemas.auth import UpdateProfileRequest
from app.schemas.user import UserStats

logger = logging.getLogger(__name__)


def get_user_or_404(db: Session, user_id: int) -> User:
    """按 ID 取用户，不存在抛 404。"""
    user = db.get(User, user_id)
    if user is None:
        raise NotFoundError("用户不存在")
    return user


def update_profile(db: Session, user: User, payload: UpdateProfileRequest) -> User:
    """修改昵称/邮箱/手机号（用户名注册后不可改）。"""
    if payload.email is not None:
        email = str(payload.email).strip().lower()
        taken = db.scalar(
            select(User.id).where(
                func.lower(User.email) == email, User.id != user.id
            )
        )
        if taken is not None:
            raise ConflictError("该邮箱已被其他账号使用")
        user.email = email

    if payload.nickname is not None:
        user.nickname = payload.nickname.strip()
    if payload.phone is not None:
        user.phone = payload.phone.strip() or None

    user.updated_at = datetime.now()
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise ConflictError("该邮箱已被其他账号使用") from None
    db.refresh(user)
    return user


def _count(db: Session, sql: str, **params: object) -> int:
    """执行一条 COUNT 语句（参数化，避免拼接 SQL）。"""
    return int(db.execute(text(sql), params).scalar() or 0)


def get_user_stats(db: Session, user: User) -> UserStats:
    """我的统计：发布数、已归还数、收到申请数、未读通知数。

    阶段2 只有 ``users`` 表，``items`` / ``claims`` / ``notifications`` 尚未创建，
    因此这里先判断表是否存在：表不存在时对应数字为 0（**不是假数据，而是"该表还没建"**），
    阶段3~6 建表后同一段代码会自动开始统计真实数据。
    """
    inspector = inspect(db.get_bind())
    stats = UserStats()

    if inspector.has_table("items"):
        stats.published_count = _count(
            db, "SELECT COUNT(*) FROM items WHERE user_id = :uid", uid=user.id
        )
        stats.returned_count = _count(
            db,
            "SELECT COUNT(*) FROM items WHERE user_id = :uid AND status = 'RETURNED'",
            uid=user.id,
        )
    if inspector.has_table("claims") and inspector.has_table("items"):
        stats.received_claim_count = _count(
            db,
            "SELECT COUNT(*) FROM claims AS c JOIN items AS i ON c.item_id = i.id "
            "WHERE i.user_id = :uid",
            uid=user.id,
        )
    if inspector.has_table("notifications"):
        stats.unread_notification_count = _count(
            db,
            "SELECT COUNT(*) FROM notifications WHERE user_id = :uid AND is_read = 0",
            uid=user.id,
        )
    return stats
