"""举报路由（依据 docs/04 §8）：提交在 ``/items/{id}/reports``，我的列表在 ``/me/reports``。

举报**没有独立模块前缀**：管理端 3 个接口在 ``admin.py``，序列化函数 ``report_out``
也在这里定义，供两边共用（与 ``item_summary`` 的做法一致）。
"""
from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.constants import DEFAULT_PAGE, DEFAULT_PAGE_SIZE, MAX_PAGE_SIZE
from app.core.dependencies import get_current_user, get_db
from app.core.response import success_body
from app.models.report import Report
from app.models.user import User
from app.schemas.common import PageResult
from app.schemas.report import ReportCreateRequest, ReportedItemBrief, ReportOut, ReporterBrief
from app.services import item_service, report_service

router = APIRouter(prefix="/items", tags=["举报"])
me_router = APIRouter(prefix="/me", tags=["举报"])


def report_out(report: Report) -> ReportOut:
    """ORM → 响应（含被举报信息摘要与举报人，不含任何认领数据）。"""
    return ReportOut(
        id=report.id,
        item=ReportedItemBrief.model_validate(report.item),
        reporter=ReporterBrief.model_validate(report.reporter),
        reason=report.reason,
        description=report.description,
        status=report.status,
        handled_by=report.handled_by,
        handle_note=report.handle_note,
        handled_at=report.handled_at,
        created_at=report.created_at,
    )


@router.post("/{item_id}/reports", status_code=201, summary="举报该信息")
def create_report(
    item_id: int,
    payload: ReportCreateRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    """只能举报公开可见的信息；不能举报自己的；同一人对同一信息只能举报一次。"""
    report = report_service.submit_report(db, user, item_id, payload)
    return success_body(report_out(report).model_dump(mode="json"))


@me_router.get("/reports", summary="我提交的举报")
def read_my_reports(
    page: int = Query(default=DEFAULT_PAGE, ge=1),
    page_size: int = Query(default=DEFAULT_PAGE_SIZE, ge=1, le=MAX_PAGE_SIZE),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    reports, total = report_service.list_my_reports(db, user, page=page, page_size=page_size)
    result = PageResult[ReportOut](
        items=[report_out(report) for report in reports],
        total=total,
        page=page,
        page_size=page_size,
        total_pages=item_service.total_pages(total, page_size),
    )
    return success_body(result.model_dump(mode="json"))


__all__ = ["me_router", "report_out", "router"]
