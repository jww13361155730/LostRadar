"""公开公告路由（依据 docs/04 §9）：只返回已发布公告，草稿按 404 处理。"""
from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.constants import DEFAULT_PAGE, DEFAULT_PAGE_SIZE, MAX_PAGE_SIZE
from app.core.dependencies import get_db
from app.core.response import success_body
from app.schemas.announcement import AnnouncementOut
from app.schemas.common import PageResult
from app.services import announcement_service, item_service

router = APIRouter(prefix="/announcements", tags=["公告"])


@router.get("", summary="已发布公告列表（置顶优先，分页）")
def read_announcements(
    page: int = Query(default=DEFAULT_PAGE, ge=1),
    page_size: int = Query(default=DEFAULT_PAGE_SIZE, ge=1, le=MAX_PAGE_SIZE),
    db: Session = Depends(get_db),
) -> dict:
    announcements, total = announcement_service.list_public(db, page=page, page_size=page_size)
    result = PageResult[AnnouncementOut](
        items=[AnnouncementOut.model_validate(item) for item in announcements],
        total=total,
        page=page,
        page_size=page_size,
        total_pages=item_service.total_pages(total, page_size),
    )
    return success_body(result.model_dump(mode="json"))


@router.get("/{announcement_id}", summary="公告详情")
def read_announcement(announcement_id: int, db: Session = Depends(get_db)) -> dict:
    announcement = announcement_service.get_public(db, announcement_id)
    return success_body(AnnouncementOut.model_validate(announcement).model_dump(mode="json"))


__all__ = ["router"]
