"""收藏服务（依据 docs/01 FR-03/FR-08、docs/03 §8、docs/04 §5）。

行为约定（"重复收藏行为明确"）：
- **收藏幂等**：已收藏时再次调用不报错、不产生重复行（UI 反复点不会报错）；
- **取消收藏幂等**：未收藏时调用同样返回成功（切换按钮语义）；
- 只能收藏"公开可见"的信息（``PUBLISHED``/``PROCESSING``/``RETURNED``），其余按 404 处理，
  避免把待审核/已关闭的信息暴露给非发布者；
- 物品被删除时收藏记录由外键 ``CASCADE`` 自动清理。
"""
from __future__ import annotations

from datetime import datetime

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.constants import (
    ITEM_STATUS_PROCESSING,
    ITEM_STATUS_PUBLISHED,
    ITEM_STATUS_RETURNED,
)
from app.core.exceptions import NotFoundError
from app.models.favorite import Favorite
from app.models.item import Item
from app.models.user import User

# 允许收藏的状态（与详情页可见状态一致）
FAVORITABLE_STATUSES = (
    ITEM_STATUS_PUBLISHED,
    ITEM_STATUS_PROCESSING,
    ITEM_STATUS_RETURNED,
)


def _is_unique_violation(exc: IntegrityError) -> bool:
    """判断是否为**唯一约束**冲突（收藏幂等只对这种情况成立）。

    SQLite 的唯一约束报错形如 ``UNIQUE constraint failed: favorites.user_id, favorites.item_id``。
    外键、CHECK、NOT NULL 等其它完整性错误一律返回 False —— 它们必须继续抛出，
    不能被"当作已收藏"吞掉（C5 修复）。
    """
    message = str(getattr(exc, "orig", exc))
    return "unique constraint failed" in message.casefold()


def add_favorite(db: Session, user: User, item_id: int) -> None:
    """收藏信息（幂等：只对"唯一约束冲突"幂等）。"""
    item = db.get(Item, item_id)
    if item is None or item.status not in FAVORITABLE_STATUSES:
        raise NotFoundError("信息不存在")

    exists = db.scalar(
        select(Favorite.id).where(Favorite.user_id == user.id, Favorite.item_id == item_id)
    )
    if exists is not None:
        return

    db.add(Favorite(user_id=user.id, item_id=item_id, created_at=datetime.now()))
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        # 并发下另一个请求已先插入 → 唯一约束兜底，同样视为"已收藏"（幂等）
        if _is_unique_violation(exc):
            return
        # 外键/CHECK 等其它完整性错误：不吞，交给全局处理器（409/1005）并记 ERROR 日志
        raise


def remove_favorite(db: Session, user: User, item_id: int) -> None:
    """取消收藏（幂等）。"""
    favorite = db.scalar(
        select(Favorite).where(Favorite.user_id == user.id, Favorite.item_id == item_id)
    )
    if favorite is None:
        return
    db.delete(favorite)
    db.commit()


def favorited_item_ids(db: Session, user: User | None, item_ids: list[int]) -> set[int]:
    """批量查"这些物品里我收藏了哪些"（列表页一次查询，避免 N+1）。"""
    if user is None or not item_ids:
        return set()
    rows = db.execute(
        select(Favorite.item_id).where(
            Favorite.user_id == user.id, Favorite.item_id.in_(item_ids)
        )
    )
    return {int(item_id) for item_id in rows.scalars().all()}


def is_favorited(db: Session, user: User | None, item_id: int) -> bool:
    """单个物品是否已被当前用户收藏（未登录一律 False）。"""
    return bool(favorited_item_ids(db, user, [item_id]))


def list_my_favorites(
    db: Session, user: User, *, page: int, page_size: int
) -> tuple[list[Item], int]:
    """我的收藏（按收藏时间倒序；只返回仍公开可见的信息）。"""
    conditions = [
        Favorite.user_id == user.id,
        Item.status.in_(FAVORITABLE_STATUSES),
    ]
    total = int(
        db.execute(
            select(func.count())
            .select_from(Favorite)
            .join(Item, Item.id == Favorite.item_id)
            .where(*conditions)
        ).scalar()
        or 0
    )
    items = list(
        db.scalars(
            select(Item)
            .join(Favorite, Favorite.item_id == Item.id)
            .where(*conditions)
            .order_by(Favorite.created_at.desc(), Favorite.id.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        ).all()
    )
    return items, total


__all__ = [
    "add_favorite",
    "favorited_item_ids",
    "is_favorited",
    "list_my_favorites",
    "remove_favorite",
]
