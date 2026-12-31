"""认领路由（依据 docs/04 §6）。

路径分布：
- ``/api/v1/items/{item_id}/claims``：提交申请（登录）
- ``/api/v1/claims/{claim_id}``：查看单条申请（申请人 / 发布者 / 管理员）
- ``/api/v1/claims/{claim_id}/{approve|reject|withdraw|complete}``：状态流转
- ``/api/v1/me/claims``、``/api/v1/me/claims/received``：我的认领 / 我收到的申请

路由层只做参数解析、调用服务与序列化；状态机、权限、事务与并发全部在 ``claim_service``。
``verification_info`` 是否返回由 ``claim_service.can_view_verification`` 决定。
"""
from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.constants import (
    CLAIM_STATUSES,
    DEFAULT_PAGE,
    DEFAULT_PAGE_SIZE,
    MAX_PAGE_SIZE,
)
from app.core.dependencies import get_current_user, get_db
from app.core.response import success_body
from app.models.claim import Claim
from app.models.user import User
from app.schemas.claim import (
    ClaimApplicantBrief,
    ClaimCreateRequest,
    ClaimItemBrief,
    ClaimOut,
    ClaimRejectRequest,
)
from app.schemas.common import PageResult
from app.services import claim_service, item_service

router = APIRouter(tags=["认领"])
me_router = APIRouter(prefix="/me", tags=["认领"])

ClaimStatus = Literal["PENDING", "APPROVED", "REJECTED", "WITHDRAWN", "CANCELLED"]

# 与 constants 的一致性自检（写错时导入阶段就报错，避免接口文档与常量漂移）
assert set(ClaimStatus.__args__) == set(CLAIM_STATUSES)


def _claim_out(claim: Claim, viewer: User) -> ClaimOut:
    """序列化单条申请（按当前用户身份决定是否返回 ``verification_info``）。"""
    return ClaimOut(
        id=claim.id,
        item_id=claim.item_id,
        status=claim.status,
        item=ClaimItemBrief.model_validate(claim.item),
        applicant=ClaimApplicantBrief.model_validate(claim.applicant),
        message=claim.message,
        verification_info=(
            claim.verification_info
            if claim_service.can_view_verification(claim, viewer)
            else None
        ),
        reject_reason=claim.reject_reason,
        created_at=claim.created_at,
        handled_at=claim.handled_at,
        terminal_at=claim.terminal_at,
    )


def _page(claims: list[Claim], viewer: User, *, total: int, page: int, page_size: int) -> dict:
    result = PageResult[ClaimOut](
        items=[_claim_out(claim, viewer) for claim in claims],
        total=total,
        page=page,
        page_size=page_size,
        total_pages=item_service.total_pages(total, page_size),
    )
    return success_body(result.model_dump(mode="json"))


# --------------------------------------------------------------------------- 提交 / 查看
@router.post("/items/{item_id}/claims", status_code=201, summary="提交认领申请")
def create_claim(
    item_id: int,
    payload: ClaimCreateRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    claim = claim_service.submit_claim(db, user, item_id, payload)
    return success_body(_claim_out(claim, user).model_dump(mode="json"))


@router.get("/claims/{claim_id}", summary="查看单条认领申请")
def read_claim(
    claim_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    claim = claim_service.get_claim(db, claim_id, user)
    return success_body(_claim_out(claim, user).model_dump(mode="json"))


# --------------------------------------------------------------------------- 状态流转
@router.post("/claims/{claim_id}/approve", summary="同意认领申请")
def approve_claim(
    claim_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    claim = claim_service.approve_claim(db, user, claim_id)
    return success_body(_claim_out(claim, user).model_dump(mode="json"))


@router.post("/claims/{claim_id}/reject", summary="拒绝认领申请")
def reject_claim(
    claim_id: int,
    payload: ClaimRejectRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    claim = claim_service.reject_claim(db, user, claim_id, payload.reason)
    return success_body(_claim_out(claim, user).model_dump(mode="json"))


@router.post("/claims/{claim_id}/withdraw", summary="撤回认领申请")
def withdraw_claim(
    claim_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    claim = claim_service.withdraw_claim(db, user, claim_id)
    return success_body(_claim_out(claim, user).model_dump(mode="json"))


@router.post("/claims/{claim_id}/complete", summary="确认物品已归还")
def complete_claim(
    claim_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    claim = claim_service.complete_claim(db, user, claim_id)
    return success_body(_claim_out(claim, user).model_dump(mode="json"))


# --------------------------------------------------------------------------- 我的认领 / 我收到的
@me_router.get("/claims", summary="我提交的认领申请")
def read_my_claims(
    status: ClaimStatus | None = Query(default=None),
    page: int = Query(default=DEFAULT_PAGE, ge=1),
    page_size: int = Query(default=DEFAULT_PAGE_SIZE, ge=1, le=MAX_PAGE_SIZE),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    claims, total = claim_service.list_my_claims(
        db, user, status=status, page=page, page_size=page_size
    )
    return _page(claims, user, total=total, page=page, page_size=page_size)


@me_router.get("/claims/received", summary="我收到的认领申请")
def read_received_claims(
    status: ClaimStatus | None = Query(default=None),
    item_id: int | None = Query(default=None, ge=1),
    page: int = Query(default=DEFAULT_PAGE, ge=1),
    page_size: int = Query(default=DEFAULT_PAGE_SIZE, ge=1, le=MAX_PAGE_SIZE),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    claims, total = claim_service.list_received_claims(
        db, user, status=status, item_id=item_id, page=page, page_size=page_size
    )
    return _page(claims, user, total=total, page=page, page_size=page_size)


__all__ = ["me_router", "router"]
