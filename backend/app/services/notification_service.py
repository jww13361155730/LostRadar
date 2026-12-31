"""站内通知服务（依据 docs/01 FR-07、docs/03 §9、docs/04 §7）。

职责边界：
- **写**：只提供 ``create_notification()``，由业务服务在**同一事务**内调用
  （例如同意认领时"改状态 + 写通知"一起提交，避免半成品结果）；
- **读**：列表（分页、未读筛选、类型筛选）、未读数、标记单条已读、全部已读。

通知是历史消息：``related_item_id`` 指向的物品即使已删除，通知仍可读。
"""
from __future__ import annotations

from datetime import datetime

from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.core.exceptions import NotFoundError
from app.models.notification import Notification
from app.models.user import User


def create_notification(
    db: Session,
    *,
    user_id: int,
    type_: str,
    title: str,
    content: str,
    related_item_id: int | None = None,
    related_claim_id: int | None = None,
    now: datetime | None = None,
) -> Notification:
    """构造一条通知并 ``add`` 到当前事务（**不 commit**，由调用方统一提交）。"""
    notification = Notification(
        user_id=user_id,
        type=type_,
        title=title[:100],
        content=content[:500],
        related_item_id=related_item_id,
        related_claim_id=related_claim_id,
        is_read=False,
        read_at=None,
        created_at=now or datetime.now(),
    )
    db.add(notification)
    return notification


def list_notifications(
    db: Session,
    user: User,
    *,
    unread_only: bool,
    type_: str | None,
    page: int,
    page_size: int,
) -> tuple[list[Notification], int]:
    """我的通知列表（按时间倒序）。"""
    conditions = [Notification.user_id == user.id]
    if unread_only:
        conditions.append(Notification.is_read.is_(False))
    if type_:
        conditions.append(Notification.type == type_)

    total = int(
        db.execute(select(func.count()).select_from(Notification).where(*conditions)).scalar()
        or 0
    )
    rows = list(
        db.scalars(
            select(Notification)
            .where(*conditions)
            .order_by(Notification.created_at.desc(), Notification.id.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        ).all()
    )
    return rows, total


def count_unread(db: Session, user: User) -> int:
    """未读通知数（底部导航红点）。"""
    return int(
        db.execute(
            select(func.count())
            .select_from(Notification)
            .where(Notification.user_id == user.id, Notification.is_read.is_(False))
        ).scalar()
        or 0
    )


def mark_read(db: Session, user: User, notification_id: int) -> Notification:
    """标记单条已读（只能操作自己的通知；已读的重复调用不做任何改动）。"""
    notification = db.get(Notification, notification_id)
    if notification is None or notification.user_id != user.id:
        raise NotFoundError("通知不存在")
    if not notification.is_read:
        notification.is_read = True
        notification.read_at = datetime.now()
        db.commit()
        db.refresh(notification)
    return notification


def mark_all_read(db: Session, user: User) -> int:
    """把当前用户的全部未读通知标记为已读，返回受影响条数。"""
    result = db.execute(
        update(Notification)
        .where(Notification.user_id == user.id, Notification.is_read.is_(False))
        .values(is_read=True, read_at=datetime.now())
    )
    db.commit()
    return int(result.rowcount or 0)


__all__ = [
    "count_unread",
    "create_notification",
    "list_notifications",
    "mark_all_read",
    "mark_read",
]
