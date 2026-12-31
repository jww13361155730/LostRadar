"""分类服务：公开分类列表（含每个分类下的公开信息数量）+ 阶段6 管理端维护。

公开口径：``GET /categories`` 返回 ``is_active=1`` 的分类，按 ``sort_order`` 升序。
管理端口径（docs/04 §11.4）：返回全部分类（含停用），``item_count`` 统计**全部状态**的物品；
有物品的分类不能删除，只能停用。
"""
from __future__ import annotations

from datetime import datetime

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.constants import (
    AUDIT_CATEGORY_CREATE,
    AUDIT_CATEGORY_DISABLE,
    AUDIT_CATEGORY_UPDATE,
    AUDIT_TARGET_CATEGORY,
    ITEM_STATUS_PROCESSING,
    ITEM_STATUS_PUBLISHED,
)
from app.core.exceptions import BusinessError, ConflictError, NotFoundError
from app.models.category import Category
from app.models.item import Item
from app.models.user import User
from app.schemas.category import (
    CategoryAdminOut,
    CategoryCreateRequest,
    CategoryOut,
    CategoryUpdateRequest,
)
from app.services import audit_service

# 对游客可见的信息状态（与公开列表默认口径一致）：待审核/驳回/关闭不计入分类数量
PUBLIC_ITEM_STATUSES = (ITEM_STATUS_PUBLISHED, ITEM_STATUS_PROCESSING)


def list_active_categories(db: Session) -> list[CategoryOut]:
    """返回启用中的分类列表，附带该分类下公开信息数量。"""
    counts = (
        select(Item.category_id.label("category_id"), func.count(Item.id).label("item_count"))
        .where(Item.status.in_(PUBLIC_ITEM_STATUSES))
        .group_by(Item.category_id)
        .subquery()
    )
    rows = db.execute(
        select(Category, func.coalesce(counts.c.item_count, 0))
        .outerjoin(counts, counts.c.category_id == Category.id)
        .where(Category.is_active.is_(True))
        .order_by(Category.sort_order, Category.id)
    ).all()
    return [
        CategoryOut(
            id=category.id,
            name=category.name,
            icon=category.icon,
            item_count=int(item_count),
        )
        for category, item_count in rows
    ]


# --------------------------------------------------------------------------- 管理端（阶段6）
def list_all_categories(db: Session) -> list[CategoryAdminOut]:
    """全部分类（含停用），``item_count`` 统计该分类下全部状态的物品。"""
    counts = (
        select(Item.category_id.label("category_id"), func.count(Item.id).label("item_count"))
        .group_by(Item.category_id)
        .subquery()
    )
    rows = db.execute(
        select(Category, func.coalesce(counts.c.item_count, 0))
        .outerjoin(counts, counts.c.category_id == Category.id)
        .order_by(Category.sort_order, Category.id)
    ).all()
    return [
        CategoryAdminOut(
            id=category.id,
            name=category.name,
            icon=category.icon,
            description=category.description,
            sort_order=category.sort_order,
            is_active=category.is_active,
            item_count=int(item_count),
        )
        for category, item_count in rows
    ]


def create_category(db: Session, admin: User, payload: CategoryCreateRequest) -> Category:
    """新增分类：名称唯一（重复 → 409），写 ``CATEGORY_CREATE`` 日志。"""
    now = datetime.now()
    category = Category(
        name=payload.name,
        icon=payload.icon,
        description=payload.description,
        sort_order=payload.sort_order,
        is_active=True,
        created_at=now,
        updated_at=now,
    )
    db.add(category)
    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        raise ConflictError("分类名称已存在") from None
    audit_service.write_log(
        db,
        actor=admin,
        action=AUDIT_CATEGORY_CREATE,
        target_type=AUDIT_TARGET_CATEGORY,
        target_id=category.id,
        detail=category.name,
        now=now,
    )
    db.commit()
    db.refresh(category)
    return category


def update_category(
    db: Session, admin: User, category_id: int, payload: CategoryUpdateRequest
) -> Category:
    """编辑分类；``is_active`` 由 True 变 False 时记 ``CATEGORY_DISABLE``，其余记 ``CATEGORY_UPDATE``。"""
    category = db.get(Category, category_id)
    if category is None:
        raise NotFoundError("分类不存在")
    now = datetime.now()
    changes = payload.model_dump(exclude_unset=True)
    disabling = category.is_active and changes.get("is_active") is False
    for field, value in changes.items():
        setattr(category, field, value)
    category.updated_at = now
    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        raise ConflictError("分类名称已存在") from None
    audit_service.write_log(
        db,
        actor=admin,
        action=AUDIT_CATEGORY_DISABLE if disabling else AUDIT_CATEGORY_UPDATE,
        target_type=AUDIT_TARGET_CATEGORY,
        target_id=category.id,
        detail=category.name,
        now=now,
    )
    db.commit()
    db.refresh(category)
    return category


def delete_category(db: Session, category_id: int) -> None:
    """删除分类：有物品关联 → 400 提示改用停用（``items.category_id`` 的 RESTRICT 兜底）。

    docs/03 §12 的动作清单没有 ``CATEGORY_DELETE``，因此本操作不写审计日志。
    """
    category = db.get(Category, category_id)
    if category is None:
        raise NotFoundError("分类不存在")
    item_count = int(
        db.execute(
            select(func.count()).select_from(Item).where(Item.category_id == category_id)
        ).scalar()
        or 0
    )
    if item_count > 0:
        raise BusinessError("该分类下存在信息，无法删除，可改为停用")
    db.delete(category)
    db.commit()
