"""管理端路由 ``/api/v1/admin``（依据 docs/04 §11，共 21 个接口）。

权限：整个 router 挂 ``dependencies=[Depends(require_admin)]``，普通用户一律 403；
``require_admin`` 复用 ``get_current_user``，因此"禁用账号 403"与"强制改密 403（code=1002）"
对这 21 个接口同样生效，无需逐个声明。

权限边界（docs/04 §11.2）：本文件**没有任何返回认领数据的接口**；
审核/驳回/下架写审计日志并通知发布者；下架复用 ``claim_service.close_item_tx``。
"""
from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.v1.items import item_summary
from app.api.v1.reports import report_out
from app.core.constants import (
    DEFAULT_PAGE,
    DEFAULT_PAGE_SIZE,
    ITEM_STATUSES,
    MAX_PAGE_SIZE,
    REPORT_STATUSES,
)
from app.core.dependencies import get_db, require_admin
from app.core.response import success_body
from app.models.category import Category
from app.models.item import Item
from app.models.user import User
from app.schemas.admin import (
    AdminUserDetailOut,
    AdminUserOut,
    AuditLogOut,
    ItemRejectRequest,
    ItemTakedownRequest,
    UserRoleUpdateRequest,
    UserStatusUpdateRequest,
)
from app.schemas.announcement import (
    AnnouncementCreateRequest,
    AnnouncementOut,
    AnnouncementUpdateRequest,
)
from app.schemas.auth import MessageResponse
from app.schemas.category import (
    CategoryAdminOut,
    CategoryCreateRequest,
    CategoryUpdateRequest,
)
from app.schemas.claim import ItemCloseResponse  # noqa: F401  仅文档标注响应结构
from app.schemas.common import PageResult
from app.schemas.item import ItemSummaryOut
from app.schemas.report import (
    ReportDismissRequest,
    ReportOut,
    ReportResolveRequest,
)
from app.services import (
    admin_service,
    announcement_service,
    audit_service,
    category_service,
    claim_service,
    item_service,
    report_service,
)

router = APIRouter(
    prefix="/admin",
    tags=["管理端"],
    dependencies=[Depends(require_admin)],
)

ItemStatus = Literal["PENDING", "PUBLISHED", "PROCESSING", "RETURNED", "CLOSED", "REJECTED"]
ItemType = Literal["LOST", "FOUND"]
UserRole = Literal["ADMIN", "USER"]
UserStatus = Literal["ACTIVE", "DISABLED"]
ReportStatus = Literal["PENDING", "RESOLVED", "DISMISSED"]

assert set(ItemStatus.__args__) == set(ITEM_STATUSES)
assert set(ReportStatus.__args__) == set(REPORT_STATUSES)


# --------------------------------------------------------------------------- 11.1 用户管理
@router.get("/users", summary="用户列表")
def read_users(
    keyword: str | None = Query(default=None, max_length=50, description="用户名/邮箱/昵称"),
    role: UserRole | None = Query(default=None),
    status: UserStatus | None = Query(default=None),
    page: int = Query(default=DEFAULT_PAGE, ge=1),
    page_size: int = Query(default=DEFAULT_PAGE_SIZE, ge=1, le=MAX_PAGE_SIZE),
    db: Session = Depends(get_db),
) -> dict:
    users, total = admin_service.list_users(
        db, keyword=keyword, role=role, status=status, page=page, page_size=page_size
    )
    result = PageResult[AdminUserOut](
        items=[AdminUserOut.model_validate(user) for user in users],
        total=total,
        page=page,
        page_size=page_size,
        total_pages=item_service.total_pages(total, page_size),
    )
    return success_body(result.model_dump(mode="json"))


@router.get("/users/{user_id}", summary="用户详情（含发布数、认领数）")
def read_user(user_id: int, db: Session = Depends(get_db)) -> dict:
    user, item_count, claim_count = admin_service.get_user_detail(db, user_id)
    data = AdminUserDetailOut.model_validate(user).model_dump(mode="json")
    data["item_count"] = item_count
    data["claim_count"] = claim_count
    return success_body(data)


@router.put("/users/{user_id}/status", summary="禁用 / 启用用户")
def update_user_status(
    user_id: int,
    payload: UserStatusUpdateRequest,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> dict:
    user = admin_service.set_user_status(db, admin, user_id, payload.status)
    return success_body(AdminUserOut.model_validate(user).model_dump(mode="json"))


@router.put("/users/{user_id}/role", summary="设置用户角色")
def update_user_role(
    user_id: int,
    payload: UserRoleUpdateRequest,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> dict:
    user = admin_service.set_user_role(db, admin, user_id, payload.role)
    return success_body(AdminUserOut.model_validate(user).model_dump(mode="json"))


# --------------------------------------------------------------------------- 11.2 信息管理与审核
@router.get("/items", summary="信息列表（全状态）")
def read_items(
    status: ItemStatus | None = Query(default=None),
    item_type: ItemType | None = Query(default=None),
    keyword: str | None = Query(default=None, max_length=100),
    category_id: int | None = Query(default=None, ge=1),
    page: int = Query(default=DEFAULT_PAGE, ge=1),
    page_size: int = Query(default=DEFAULT_PAGE_SIZE, ge=1, le=MAX_PAGE_SIZE),
    db: Session = Depends(get_db),
) -> dict:
    items, total = admin_service.list_items(
        db,
        status=status,
        item_type=item_type,
        keyword=keyword,
        category_id=category_id,
        page=page,
        page_size=page_size,
    )
    result = PageResult[ItemSummaryOut](
        items=[item_summary(item) for item in items],
        total=total,
        page=page,
        page_size=page_size,
        total_pages=item_service.total_pages(total, page_size),
    )
    return success_body(result.model_dump(mode="json"))


@router.post("/items/{item_id}/approve", summary="审核通过（PENDING → PUBLISHED）")
def approve_item(
    item_id: int,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> dict:
    item = admin_service.approve_item(db, admin, item_id)
    return success_body(item_summary(item).model_dump(mode="json"))


@router.post("/items/{item_id}/reject", summary="审核驳回（PENDING → REJECTED）")
def reject_item(
    item_id: int,
    payload: ItemRejectRequest,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> dict:
    item = admin_service.reject_item(db, admin, item_id, payload.reason)
    return success_body(item_summary(item).model_dump(mode="json"))


@router.post("/items/{item_id}/takedown", summary="违规下架（PUBLISHED/PROCESSING → CLOSED）")
def takedown_item(
    item_id: int,
    payload: ItemTakedownRequest,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> dict:
    """与发布者关闭、举报处理下架共用同一事务函数（docs/09 §2.5）。"""
    result = claim_service.close_item_tx(
        db, item_id, actor=admin, reason=payload.reason, source="admin"
    )
    return success_body(result.model_dump(mode="json"))


# --------------------------------------------------------------------------- 11.3 举报管理
@router.get("/reports", summary="举报列表")
def read_reports(
    status: ReportStatus | None = Query(default=None),
    page: int = Query(default=DEFAULT_PAGE, ge=1),
    page_size: int = Query(default=DEFAULT_PAGE_SIZE, ge=1, le=MAX_PAGE_SIZE),
    db: Session = Depends(get_db),
) -> dict:
    reports, total = report_service.list_reports(
        db, status=status, page=page, page_size=page_size
    )
    result = PageResult[ReportOut](
        items=[report_out(report) for report in reports],
        total=total,
        page=page,
        page_size=page_size,
        total_pages=item_service.total_pages(total, page_size),
    )
    return success_body(result.model_dump(mode="json"))


@router.post("/reports/{report_id}/resolve", summary="处理举报")
def resolve_report(
    report_id: int,
    payload: ReportResolveRequest,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> dict:
    report = report_service.resolve_report(db, admin, report_id, payload)
    return success_body(report_out(report).model_dump(mode="json"))


@router.post("/reports/{report_id}/dismiss", summary="忽略举报")
def dismiss_report(
    report_id: int,
    payload: ReportDismissRequest,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> dict:
    report = report_service.dismiss_report(db, admin, report_id, payload)
    return success_body(report_out(report).model_dump(mode="json"))


# --------------------------------------------------------------------------- 11.4 分类管理
def _category_admin_out(db: Session, category: Category) -> CategoryAdminOut:
    item_count = int(
        db.execute(
            select(func.count()).select_from(Item).where(Item.category_id == category.id)
        ).scalar()
        or 0
    )
    return CategoryAdminOut(
        id=category.id,
        name=category.name,
        icon=category.icon,
        description=category.description,
        sort_order=category.sort_order,
        is_active=category.is_active,
        item_count=item_count,
    )


@router.get("/categories", summary="全部分类（含停用，含 item_count）")
def read_categories(db: Session = Depends(get_db)) -> dict:
    return success_body(
        [item.model_dump(mode="json") for item in category_service.list_all_categories(db)]
    )


@router.post("/categories", status_code=201, summary="新增分类")
def create_category(
    payload: CategoryCreateRequest,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> dict:
    category = category_service.create_category(db, admin, payload)
    return success_body(_category_admin_out(db, category).model_dump(mode="json"))


@router.put("/categories/{category_id}", summary="编辑分类")
def update_category(
    category_id: int,
    payload: CategoryUpdateRequest,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> dict:
    category = category_service.update_category(db, admin, category_id, payload)
    return success_body(_category_admin_out(db, category).model_dump(mode="json"))


@router.delete("/categories/{category_id}", summary="删除分类（有物品时 400）")
def delete_category(category_id: int, db: Session = Depends(get_db)) -> dict:
    category_service.delete_category(db, category_id)
    return success_body(MessageResponse(message="删除成功").model_dump())


# --------------------------------------------------------------------------- 11.5 公告管理
@router.get("/announcements", summary="公告列表（含草稿）")
def read_announcements(
    page: int = Query(default=DEFAULT_PAGE, ge=1),
    page_size: int = Query(default=DEFAULT_PAGE_SIZE, ge=1, le=MAX_PAGE_SIZE),
    db: Session = Depends(get_db),
) -> dict:
    announcements, total = announcement_service.list_all(db, page=page, page_size=page_size)
    result = PageResult[AnnouncementOut](
        items=[AnnouncementOut.model_validate(item) for item in announcements],
        total=total,
        page=page,
        page_size=page_size,
        total_pages=item_service.total_pages(total, page_size),
    )
    return success_body(result.model_dump(mode="json"))


@router.post("/announcements", status_code=201, summary="新增公告")
def create_announcement(
    payload: AnnouncementCreateRequest,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> dict:
    announcement = announcement_service.create(db, admin, payload)
    return success_body(AnnouncementOut.model_validate(announcement).model_dump(mode="json"))


@router.put("/announcements/{announcement_id}", summary="编辑公告")
def update_announcement(
    announcement_id: int,
    payload: AnnouncementUpdateRequest,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> dict:
    announcement = announcement_service.update(db, admin, announcement_id, payload)
    return success_body(AnnouncementOut.model_validate(announcement).model_dump(mode="json"))


@router.delete("/announcements/{announcement_id}", summary="删除公告")
def delete_announcement(
    announcement_id: int,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> dict:
    announcement_service.delete(db, admin, announcement_id)
    return success_body(MessageResponse(message="删除成功").model_dump())


# --------------------------------------------------------------------------- 11.6 统计与日志
@router.get("/statistics", summary="数据统计")
def read_statistics(db: Session = Depends(get_db)) -> dict:
    stats = admin_service.get_statistics(db)
    return success_body(stats.model_dump(mode="json"))


@router.get("/audit-logs", summary="操作日志")
def read_audit_logs(
    action: str | None = Query(default=None, max_length=50),
    target_type: str | None = Query(default=None, max_length=30),
    operator_id: int | None = Query(default=None, ge=1),
    page: int = Query(default=DEFAULT_PAGE, ge=1),
    page_size: int = Query(default=DEFAULT_PAGE_SIZE, ge=1, le=MAX_PAGE_SIZE),
    db: Session = Depends(get_db),
) -> dict:
    logs, total = audit_service.list_logs(
        db,
        action=action,
        target_type=target_type,
        operator_id=operator_id,
        page=page,
        page_size=page_size,
    )
    result = PageResult[AuditLogOut](
        items=[AuditLogOut.model_validate(log) for log in logs],
        total=total,
        page=page,
        page_size=page_size,
        total_pages=item_service.total_pages(total, page_size),
    )
    return success_body(result.model_dump(mode="json"))


__all__ = ["router"]
