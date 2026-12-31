"""物品路由 ``/api/v1/items`` 与 ``/api/v1/me/items``（依据 docs/04 §5）。

路由层只做三件事：接收/校验查询参数 → 调用 ``item_service`` → 包装统一响应。
所有状态判断、权限判断、图片数量与大小限制都在服务层。
"""
from __future__ import annotations

from datetime import datetime
from typing import Literal

from fastapi import APIRouter, Depends, File, Query, UploadFile
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.constants import (
    DEFAULT_PAGE,
    DEFAULT_PAGE_SIZE,
    ITEM_STATUSES,
    MAX_PAGE_SIZE,
)
from app.core.dependencies import get_current_user, get_current_user_optional, get_db
from app.core.response import success_body
from app.models.item import Item
from app.models.user import User
from app.schemas.auth import MessageResponse
from app.schemas.category import CategoryBrief
from app.schemas.claim import ItemCloseRequest, ItemCloseResponse
from app.schemas.common import PageResult
from app.schemas.item import (
    ItemCreateRequest,
    ItemDetailOut,
    ItemImagesResponse,
    ItemImageOut,
    ItemMatchesOut,
    ItemSummaryOut,
    ItemUpdateRequest,
    MatchCandidate,
    PublisherBrief,
)
from app.services import claim_service, favorite_service, item_service, match_service

router = APIRouter(prefix="/items", tags=["物品"])
me_router = APIRouter(prefix="/me", tags=["物品"])

ItemType = Literal["LOST", "FOUND"]
ItemStatus = Literal[
    "PENDING", "PUBLISHED", "PROCESSING", "RETURNED", "CLOSED", "REJECTED"
]
ItemSort = Literal["latest", "oldest", "event_time"]

# 与 constants 的一致性自检：Literal 写错时导入阶段就报错（避免接口文档与常量漂移）
assert set(ItemStatus.__args__) == set(ITEM_STATUSES)


# --------------------------------------------------------------------------- 序列化
def item_summary(item: Item, *, is_favorited: bool = False) -> ItemSummaryOut:
    """ORM → 列表响应（图片已按 sort_order 排序，第一张即封面）。"""
    return ItemSummaryOut(
        id=item.id,
        item_type=item.item_type,
        title=item.title,
        category=CategoryBrief.model_validate(item.category),
        location=item.location,
        event_time=item.event_time,
        status=item.status,
        cover_image=item.images[0].file_path if item.images else None,
        image_count=len(item.images),
        publisher=PublisherBrief.model_validate(item.publisher),
        view_count=item.view_count,
        is_favorited=is_favorited,
        created_at=item.created_at,
    )


def item_detail_out(db: Session, item: Item, viewer: User | None) -> ItemDetailOut:
    """详情响应：在列表字段基础上增加描述、联系方式、图片、我的认领状态与匹配徽标。"""
    return ItemDetailOut(
        **item_summary(
            item, is_favorited=favorite_service.is_favorited(db, viewer, item.id)
        ).model_dump(),
        description=item.description,
        contact=item.contact,
        reject_reason=item.reject_reason,
        returned_at=item.returned_at,
        updated_at=item.updated_at,
        images=[ItemImageOut.model_validate(image) for image in item.images],
        my_claim_status=claim_service.my_claim_status(db, item.id, viewer),
        match_hint=match_service.build_match_hint(db, item),
    )


def _image_list(images) -> ItemImagesResponse:
    return ItemImagesResponse(
        images=[ItemImageOut.model_validate(image) for image in images]
    )


# --------------------------------------------------------------------------- 公开列表 / 详情
@router.get("", summary="信息列表（搜索 + 筛选 + 排序 + 分页）")
def read_items(
    keyword: str | None = Query(default=None, max_length=100, description="标题或描述关键词"),
    item_type: ItemType | None = Query(default=None, description="LOST / FOUND"),
    category_id: int | None = Query(default=None, ge=1),
    location: str | None = Query(default=None, max_length=150),
    start_time: datetime | None = Query(default=None, description="事件时间下限"),
    end_time: datetime | None = Query(default=None, description="事件时间上限"),
    sort: ItemSort = Query(default="latest"),
    include_finished: bool = Query(default=False, description="是否包含已归还（RETURNED）"),
    page: int = Query(default=DEFAULT_PAGE, ge=1),
    page_size: int = Query(default=DEFAULT_PAGE_SIZE, ge=1, le=MAX_PAGE_SIZE),
    viewer: User | None = Depends(get_current_user_optional),
    db: Session = Depends(get_db),
) -> dict:
    items, total = item_service.list_public_items(
        db,
        keyword=keyword,
        item_type=item_type,
        category_id=category_id,
        location=location,
        start_time=start_time,
        end_time=end_time,
        sort=sort,
        include_finished=include_finished,
        page=page,
        page_size=page_size,
    )
    favorited = favorite_service.favorited_item_ids(db, viewer, [item.id for item in items])
    result = PageResult[ItemSummaryOut](
        items=[
            item_summary(item, is_favorited=item.id in favorited) for item in items
        ],
        total=total,
        page=page,
        page_size=page_size,
        total_pages=item_service.total_pages(total, page_size),
    )
    return success_body(result.model_dump(mode="json"))


@router.get("/{item_id}", summary="信息详情")
def read_item(
    item_id: int,
    viewer: User | None = Depends(get_current_user_optional),
    db: Session = Depends(get_db),
) -> dict:
    """PENDING/REJECTED/CLOSED 对非发布者且非管理员返回 404；可见时浏览量 +1。"""
    item = item_service.get_item_detail(db, item_id, viewer)
    return success_body(item_detail_out(db, item, viewer).model_dump(mode="json"))


@router.get("/{item_id}/matches", summary="智能匹配推荐（只读）")
def read_item_matches(
    item_id: int,
    viewer: User | None = Depends(get_current_user_optional),
    db: Session = Depends(get_db),
) -> dict:
    """匹配只读推荐：不改物品状态、不发通知、不授予认领资格（docs/08 §2.1）。"""
    item = item_service.get_item_for_viewer(db, item_id, viewer)
    matches = match_service.find_matches(db, item)
    favorited = favorite_service.favorited_item_ids(
        db, viewer, [match.item.id for match in matches]
    )
    result = ItemMatchesOut(
        item_id=item.id,
        threshold_met=any(
            match.score >= settings.MATCH_SCORE_THRESHOLD for match in matches
        ),
        disclaimer=match_service.DISCLAIMER,
        candidates=[
            MatchCandidate(
                item=item_summary(match.item, is_favorited=match.item.id in favorited),
                score=match.score,
                reasons=match.reasons,
            )
            for match in matches
        ],
    )
    return success_body(result.model_dump(mode="json"))


@router.post("/{item_id}/close", summary="发布者关闭信息")
def close_item(
    item_id: int,
    payload: ItemCloseRequest | None = None,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    """PUBLISHED/PROCESSING → CLOSED；同事务联动认领（见 docs/09 §2.5）。"""
    reason = payload.reason if payload is not None else None
    result = claim_service.close_item_tx(db, item_id, actor=user, reason=reason)
    return success_body(result.model_dump(mode="json"))


# --------------------------------------------------------------------------- 发布 / 编辑 / 删除
@router.post("", status_code=201, summary="发布信息")
def create_item(
    payload: ItemCreateRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    item = item_service.create_item(db, user, payload)
    return success_body(item_summary(item).model_dump(mode="json"))


@router.put("/{item_id}", summary="编辑信息（保存后回到待审核）")
def update_item(
    item_id: int,
    payload: ItemUpdateRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    item = item_service.update_item(db, user, item_id, payload)
    return success_body(item_summary(item).model_dump(mode="json"))


@router.delete("/{item_id}", summary="删除信息")
def delete_item(
    item_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    item_service.delete_item(db, user, item_id)
    return success_body(MessageResponse(message="删除成功").model_dump())


# --------------------------------------------------------------------------- 图片
@router.post("/{item_id}/images", summary="上传物品图片")
def upload_images(
    item_id: int,
    files: list[UploadFile] = File(..., alias="files[]", description="jpg/png/webp，单张 ≤5MB"),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    images = item_service.add_item_images(db, user, item_id, files)
    return success_body(_image_list(images).model_dump(mode="json"))


@router.delete("/{item_id}/images/{image_id}", summary="删除某张物品图片")
def delete_image(
    item_id: int,
    image_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    remaining = item_service.delete_item_image(db, user, item_id, image_id)
    return success_body(_image_list(remaining).model_dump(mode="json"))


# --------------------------------------------------------------------------- 我的发布
@me_router.get("/items", summary="我的发布")
def read_my_items(
    item_type: ItemType | None = Query(default=None),
    status: ItemStatus | None = Query(default=None),
    page: int = Query(default=DEFAULT_PAGE, ge=1),
    page_size: int = Query(default=DEFAULT_PAGE_SIZE, ge=1, le=MAX_PAGE_SIZE),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    items, total = item_service.list_my_items(
        db, user, item_type=item_type, status=status, page=page, page_size=page_size
    )
    result = PageResult[ItemSummaryOut](
        items=[item_summary(item) for item in items],
        total=total,
        page=page,
        page_size=page_size,
        total_pages=item_service.total_pages(total, page_size),
    )
    return success_body(result.model_dump(mode="json"))
