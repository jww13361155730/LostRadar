"""举报服务：提交 / 我的举报 / 管理端处理（docs/04 §8、§11.3，docs/01 FR-09-04）。

关键规则：
- 只能举报公开可见（``PUBLISHED``/``PROCESSING``）的信息，其余状态一律 404（不泄露存在性）；
- 不能举报自己发布的信息（400）；同一人对同一信息只能举报一次（409，唯一约束兜底）；
- 处理（``resolve``）选择 ``takedown`` 时，**复用** ``claim_service.close_item_tx`` 并传入当前事务，
  使"举报状态更新"与"下架 + 认领联动 + 通知 + 审计"在**同一事务**里提交：
  下架阶段若因数据不一致抛 500，举报状态也不会被标记为已处理。
"""
from __future__ import annotations

from datetime import datetime

from sqlalchemy import func, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from app.core.constants import (
    AUDIT_REPORT_DISMISS,
    AUDIT_REPORT_RESOLVE,
    AUDIT_TARGET_REPORT,
    ITEM_STATUS_PROCESSING,
    ITEM_STATUS_PUBLISHED,
    REPORT_STATUS_DISMISSED,
    REPORT_STATUS_PENDING,
    REPORT_STATUS_RESOLVED,
)
from app.core.exceptions import BusinessError, ConflictError, NotFoundError
from app.models.item import Item
from app.models.report import Report
from app.models.user import User
from app.schemas.report import (
    ReportCreateRequest,
    ReportDismissRequest,
    ReportResolveRequest,
)
from app.services import audit_service, claim_service
from app.database.session import immediate_transaction

CONFLICT_MESSAGE = "状态已变化，请刷新后重试"


def _report_query():
    """统一预加载被举报信息与举报人，避免列表 N+1。"""
    return select(Report).options(selectinload(Report.item), selectinload(Report.reporter))


def _reload(db: Session, report_id: int) -> Report:
    db.expire_all()
    report = db.scalar(_report_query().where(Report.id == report_id))
    if report is None:  # pragma: no cover - 刚更新的记录必然存在
        raise NotFoundError("举报不存在")
    return report


# --------------------------------------------------------------------------- 提交 / 我的举报
def submit_report(db: Session, user: User, item_id: int, payload: ReportCreateRequest) -> Report:
    row = db.execute(
        select(Item.id, Item.user_id, Item.status).where(Item.id == item_id)
    ).first()
    if row is None or row.status not in (ITEM_STATUS_PUBLISHED, ITEM_STATUS_PROCESSING):
        raise NotFoundError("信息不存在")
    if row.user_id == user.id:
        raise BusinessError("不能举报自己发布的信息")
    existing = db.scalar(
        select(Report.id).where(Report.item_id == item_id, Report.reporter_id == user.id)
    )
    if existing is not None:
        raise ConflictError("你已举报过该信息，请勿重复提交")

    now = datetime.now()
    report = Report(
        item_id=item_id,
        reporter_id=user.id,
        reason=payload.reason,
        description=payload.description,
        status=REPORT_STATUS_PENDING,
        created_at=now,
        updated_at=now,
    )
    db.add(report)
    try:
        db.commit()
    except IntegrityError:
        # uq_reports_item_reporter 兜底（并发重复提交）
        db.rollback()
        raise ConflictError("你已举报过该信息，请勿重复提交") from None
    return _reload(db, report.id)


def list_my_reports(
    db: Session, user: User, *, page: int, page_size: int
) -> tuple[list[Report], int]:
    condition = Report.reporter_id == user.id
    total = int(
        db.execute(select(func.count()).select_from(Report).where(condition)).scalar() or 0
    )
    rows = list(
        db.scalars(
            _report_query()
            .where(condition)
            .order_by(Report.created_at.desc(), Report.id.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        ).all()
    )
    return rows, total


# --------------------------------------------------------------------------- 管理端
def list_reports(
    db: Session, *, status: str | None, page: int, page_size: int
) -> tuple[list[Report], int]:
    conditions = []
    if status:
        conditions.append(Report.status == status)
    total = int(
        db.execute(select(func.count()).select_from(Report).where(*conditions)).scalar() or 0
    )
    rows = list(
        db.scalars(
            _report_query()
            .where(*conditions)
            .order_by(Report.created_at.desc(), Report.id.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        ).all()
    )
    return rows, total


def resolve_report(
    db: Session, admin: User, report_id: int, payload: ReportResolveRequest
) -> Report:
    """处理举报：``PENDING`` → ``RESOLVED``；``takedown`` 与下架同一事务。"""
    now = datetime.now()
    with immediate_transaction(db) as tx:
        report = tx.get(Report, report_id)
        if report is None:
            raise NotFoundError("举报不存在")
        if report.status != REPORT_STATUS_PENDING:
            raise ConflictError("该举报已处理，请刷新后重试")

        if payload.action == "takedown":
            # 传入当前事务：下架、认领联动、通知、审计与下面的举报更新一起提交/回滚
            claim_service.close_item_tx(
                tx,
                report.item_id,
                actor=admin,
                reason=payload.note or "举报核实，信息违规下架",
                source="admin",
                tx=tx,
            )

        result = tx.execute(
            update(Report)
            .where(Report.id == report_id, Report.status == REPORT_STATUS_PENDING)
            .values(
                status=REPORT_STATUS_RESOLVED,
                handled_by=admin.id,
                handle_note=payload.note,
                handled_at=now,
                updated_at=now,
            )
        )
        if result.rowcount != 1:
            raise ConflictError(CONFLICT_MESSAGE)

        audit_service.write_log(
            tx,
            actor=admin,
            action=AUDIT_REPORT_RESOLVE,
            target_type=AUDIT_TARGET_REPORT,
            target_id=report_id,
            detail=f"{payload.action}: {payload.note or ''}",
            now=now,
        )
    return _reload(db, report_id)


def dismiss_report(
    db: Session, admin: User, report_id: int, payload: ReportDismissRequest
) -> Report:
    """忽略举报：``PENDING`` → ``DISMISSED``，不影响被举报信息。"""
    now = datetime.now()
    with immediate_transaction(db) as tx:
        report = tx.get(Report, report_id)
        if report is None:
            raise NotFoundError("举报不存在")
        if report.status != REPORT_STATUS_PENDING:
            raise ConflictError("该举报已处理，请刷新后重试")

        result = tx.execute(
            update(Report)
            .where(Report.id == report_id, Report.status == REPORT_STATUS_PENDING)
            .values(
                status=REPORT_STATUS_DISMISSED,
                handled_by=admin.id,
                handle_note=payload.note,
                handled_at=now,
                updated_at=now,
            )
        )
        if result.rowcount != 1:
            raise ConflictError(CONFLICT_MESSAGE)

        audit_service.write_log(
            tx,
            actor=admin,
            action=AUDIT_REPORT_DISMISS,
            target_type=AUDIT_TARGET_REPORT,
            target_id=report_id,
            detail=payload.note,
            now=now,
        )
    return _reload(db, report_id)


__all__ = [
    "dismiss_report",
    "list_my_reports",
    "list_reports",
    "resolve_report",
    "submit_report",
]
