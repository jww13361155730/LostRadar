"""站内通知路由（依据 docs/04 §7）。

- ``GET /api/v1/notifications``：列表（分页，``unread_only``、``type`` 可选）
- ``GET /api/v1/notifications/unread-count``：未读数
- ``POST /api/v1/notifications/{id}/read``：标记单条已读
- ``POST /api/v1/notifications/read-all``：全部标记已读
"""
from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.constants import (
    DEFAULT_PAGE,
    DEFAULT_PAGE_SIZE,
    MAX_PAGE_SIZE,
    NOTIFICATION_TYPES,
)
from app.core.dependencies import get_current_user, get_db
from app.core.response import success_body
from app.models.user import User
from app.schemas.common import PageResult
from app.schemas.notification import NotificationOut, ReadAllOut, UnreadCountOut
from app.services import item_service, notification_service

router = APIRouter(prefix="/notifications", tags=["通知"])

NotificationType = Literal[
    "CLAIM_RECEIVED",
    "CLAIM_APPROVED",
    "CLAIM_REJECTED",
    "CLAIM_WITHDRAWN",
    "CLAIM_CANCELLED",
    "ITEM_STATUS_CHANGED",
    "SYSTEM",
]

# 与 constants 的一致性自检（写错时导入阶段就报错）
assert set(NotificationType.__args__) == set(NOTIFICATION_TYPES)


@router.get("", summary="通知列表")
def read_notifications(
    unread_only: bool = Query(default=False, description="只看未读"),
    type: NotificationType | None = Query(default=None, description="通知类型筛选"),
    page: int = Query(default=DEFAULT_PAGE, ge=1),
    page_size: int = Query(default=DEFAULT_PAGE_SIZE, ge=1, le=MAX_PAGE_SIZE),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    rows, total = notification_service.list_notifications(
        db,
        user,
        unread_only=unread_only,
        type_=type,
        page=page,
        page_size=page_size,
    )
    result = PageResult[NotificationOut](
        items=[NotificationOut.model_validate(row) for row in rows],
        total=total,
        page=page,
        page_size=page_size,
        total_pages=item_service.total_pages(total, page_size),
    )
    return success_body(result.model_dump(mode="json"))


@router.get("/unread-count", summary="未读通知数")
def read_unread_count(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    return success_body(
        UnreadCountOut(unread_count=notification_service.count_unread(db, user)).model_dump()
    )


@router.post("/read-all", summary="全部标记已读")
def mark_all_read(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    updated = notification_service.mark_all_read(db, user)
    return success_body(ReadAllOut(updated=updated).model_dump())


@router.post("/{notification_id}/read", summary="标记单条已读")
def mark_read(
    notification_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    notification = notification_service.mark_read(db, user, notification_id)
    return success_body(NotificationOut.model_validate(notification).model_dump(mode="json"))


__all__ = ["router"]
