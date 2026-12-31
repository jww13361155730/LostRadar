"""收藏路由（依据 docs/04 §5）。

- ``POST/DELETE /api/v1/items/{item_id}/favorite``：收藏 / 取消收藏（登录，幂等）
- ``GET /api/v1/me/favorites``：我的收藏（登录，分页）
"""
from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.v1.items import item_summary
from app.core.constants import DEFAULT_PAGE, DEFAULT_PAGE_SIZE, MAX_PAGE_SIZE
from app.core.dependencies import get_current_user, get_db
from app.core.response import success_body
from app.models.user import User
from app.schemas.auth import MessageResponse
from app.schemas.common import PageResult
from app.schemas.item import ItemSummaryOut
from app.services import favorite_service, item_service

router = APIRouter(prefix="/items", tags=["收藏"])
me_router = APIRouter(prefix="/me", tags=["收藏"])


@router.post("/{item_id}/favorite", summary="收藏信息")
def add_favorite(
    item_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    favorite_service.add_favorite(db, user, item_id)
    return success_body(MessageResponse(message="收藏成功").model_dump())


@router.delete("/{item_id}/favorite", summary="取消收藏")
def remove_favorite(
    item_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    favorite_service.remove_favorite(db, user, item_id)
    return success_body(MessageResponse(message="已取消收藏").model_dump())


@me_router.get("/favorites", summary="我的收藏")
def read_my_favorites(
    page: int = Query(default=DEFAULT_PAGE, ge=1),
    page_size: int = Query(default=DEFAULT_PAGE_SIZE, ge=1, le=MAX_PAGE_SIZE),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    items, total = favorite_service.list_my_favorites(
        db, user, page=page, page_size=page_size
    )
    result = PageResult[ItemSummaryOut](
        items=[item_summary(item, is_favorited=True) for item in items],
        total=total,
        page=page,
        page_size=page_size,
        total_pages=item_service.total_pages(total, page_size),
    )
    return success_body(result.model_dump(mode="json"))


__all__ = ["me_router", "router"]
