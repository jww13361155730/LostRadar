"""系统公告服务：公开列表/详情 + 管理端增删改（docs/04 §9、§11.5，docs/01 FR-09-06）。

发布时间的口径：
- 创建时 ``is_published=True`` → 立即写 ``published_at``；
- 草稿第一次被发布（``published_at`` 仍为空）→ 写入当前时间；
- 已发布的公告被取消发布（回到草稿）→ **保留**原 ``published_at``，再次发布不刷新时间。
"""
from __future__ import annotations

from datetime import datetime

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.constants import (
    AUDIT_ANNOUNCEMENT_CREATE,
    AUDIT_ANNOUNCEMENT_DELETE,
    AUDIT_ANNOUNCEMENT_UPDATE,
    AUDIT_TARGET_ANNOUNCEMENT,
)
from app.core.exceptions import NotFoundError
from app.models.announcement import Announcement
from app.models.user import User
from app.schemas.announcement import AnnouncementCreateRequest, AnnouncementUpdateRequest
from app.services import audit_service


def list_public(
    db: Session, *, page: int, page_size: int
) -> tuple[list[Announcement], int]:
    """公开公告列表：仅已发布，置顶优先，再按发布时间倒序。"""
    condition = Announcement.is_published.is_(True)
    total = int(
        db.execute(select(func.count()).select_from(Announcement).where(condition)).scalar() or 0
    )
    rows = list(
        db.scalars(
            select(Announcement)
            .where(condition)
            .order_by(
                Announcement.is_pinned.desc(),
                Announcement.published_at.desc(),
                Announcement.id.desc(),
            )
            .offset((page - 1) * page_size)
            .limit(page_size)
        ).all()
    )
    return rows, total


def get_public(db: Session, announcement_id: int) -> Announcement:
    """公开详情：草稿对公众按 404 处理（不泄露存在性）。"""
    announcement = db.get(Announcement, announcement_id)
    if announcement is None or not announcement.is_published:
        raise NotFoundError("公告不存在")
    return announcement


def list_all(
    db: Session, *, page: int, page_size: int
) -> tuple[list[Announcement], int]:
    """管理端列表：含草稿，按创建时间倒序。"""
    total = int(db.execute(select(func.count()).select_from(Announcement)).scalar() or 0)
    rows = list(
        db.scalars(
            select(Announcement)
            .order_by(Announcement.created_at.desc(), Announcement.id.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        ).all()
    )
    return rows, total


def create(
    db: Session, admin: User, payload: AnnouncementCreateRequest
) -> Announcement:
    now = datetime.now()
    announcement = Announcement(
        title=payload.title,
        content=payload.content,
        publisher_id=admin.id,
        is_pinned=payload.is_pinned,
        is_published=payload.is_published,
        published_at=now if payload.is_published else None,
        created_at=now,
        updated_at=now,
    )
    db.add(announcement)
    db.flush()  # 先拿 id，审计日志需要 target_id
    audit_service.write_log(
        db,
        actor=admin,
        action=AUDIT_ANNOUNCEMENT_CREATE,
        target_type=AUDIT_TARGET_ANNOUNCEMENT,
        target_id=announcement.id,
        detail=announcement.title,
        now=now,
    )
    db.commit()
    db.refresh(announcement)
    return announcement


def update(
    db: Session, admin: User, announcement_id: int, payload: AnnouncementUpdateRequest
) -> Announcement:
    announcement = db.get(Announcement, announcement_id)
    if announcement is None:
        raise NotFoundError("公告不存在")
    now = datetime.now()
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(announcement, field, value)
    # 草稿第一次发布才写发布时间；取消发布会保留原时间
    if announcement.is_published and announcement.published_at is None:
        announcement.published_at = now
    announcement.updated_at = now
    audit_service.write_log(
        db,
        actor=admin,
        action=AUDIT_ANNOUNCEMENT_UPDATE,
        target_type=AUDIT_TARGET_ANNOUNCEMENT,
        target_id=announcement.id,
        detail=announcement.title,
        now=now,
    )
    db.commit()
    db.refresh(announcement)
    return announcement


def delete(db: Session, admin: User, announcement_id: int) -> None:
    announcement = db.get(Announcement, announcement_id)
    if announcement is None:
        raise NotFoundError("公告不存在")
    title = announcement.title
    db.delete(announcement)
    audit_service.write_log(
        db,
        actor=admin,
        action=AUDIT_ANNOUNCEMENT_DELETE,
        target_type=AUDIT_TARGET_ANNOUNCEMENT,
        target_id=announcement_id,
        detail=title,
    )
    db.commit()


__all__ = ["create", "delete", "get_public", "list_all", "list_public", "update"]
