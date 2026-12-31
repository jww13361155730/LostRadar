"""管理端服务：用户管理、信息审核、数据统计（docs/04 §11，docs/01 FR-09-01/02/03/07）。

与认领/下架的关系：
- 本模块**不提供**任何认领数据（尤其 ``verification_info``），也不能同意/拒绝认领、
  不能编辑/删除他人信息（docs/04 §11.2 权限边界）；
- 违规下架不在此实现，路由直接调 ``claim_service.close_item_tx(source="admin")``，
  保证与发布者关闭、举报处理下架共用同一套联动与一致性断言；
- 禁用用户走 ``immediate_transaction``：拿写锁之后再读，条件 UPDATE + 检查 rowcount，
  同事务把其 ``PENDING`` 认领置为 ``WITHDRAWN``（``handled_at`` 保持 NULL）并通知发布者。
"""
from __future__ import annotations

from datetime import date, datetime, time, timedelta

from sqlalchemy import func, select, update
from sqlalchemy.orm import Session, selectinload

from app.core.constants import (
    AUDIT_ITEM_APPROVE,
    AUDIT_ITEM_REJECT,
    AUDIT_TARGET_ITEM,
    AUDIT_TARGET_USER,
    AUDIT_USER_DISABLE,
    AUDIT_USER_ENABLE,
    AUDIT_USER_SET_ROLE,
    CLAIM_STATUS_APPROVED,
    CLAIM_STATUS_CANCELLED,
    CLAIM_STATUS_PENDING,
    CLAIM_STATUS_REJECTED,
    CLAIM_STATUS_WITHDRAWN,
    ITEM_STATUS_CLOSED,
    ITEM_STATUS_PENDING,
    ITEM_STATUS_PROCESSING,
    ITEM_STATUS_PUBLISHED,
    ITEM_STATUS_REJECTED,
    ITEM_STATUS_RETURNED,
    ITEM_TYPE_FOUND,
    ITEM_TYPE_LOST,
    NOTIFICATION_CLAIM_WITHDRAWN,
    NOTIFICATION_ITEM_STATUS_CHANGED,
    REASON_ACCOUNT_DISABLED,
    REPORT_STATUS_DISMISSED,
    REPORT_STATUS_PENDING,
    REPORT_STATUS_RESOLVED,
    ROLE_ADMIN,
    USER_STATUS_ACTIVE,
    USER_STATUS_DISABLED,
)
from app.core.exceptions import (
    BusinessError,
    ConflictError,
    NotFoundError,
    PermissionDeniedError,
)
from app.database.session import immediate_transaction
from app.models.claim import Claim
from app.models.item import Item
from app.models.report import Report
from app.models.user import User
from app.schemas.admin import (
    AdminStatisticsOut,
    ClaimStatsOut,
    ItemStatsOut,
    ReportStatsOut,
    TrendPointOut,
    UserStatsOut,
)
from app.services import audit_service, notification_service

CONFLICT_MESSAGE = "状态已变化，请刷新后重试"


def _notify(
    db: Session,
    *,
    user_id: int,
    type_: str,
    title: str,
    content: str,
    item_id: int,
    claim_id: int | None,
    now: datetime,
) -> None:
    notification_service.create_notification(
        db,
        user_id=user_id,
        type_=type_,
        title=title,
        content=content,
        related_item_id=item_id,
        related_claim_id=claim_id,
        now=now,
    )


def _item_query():
    return select(Item).options(
        selectinload(Item.category),
        selectinload(Item.publisher),
        selectinload(Item.images),
    )


def _reload_item(db: Session, item_id: int) -> Item:
    """条件 UPDATE 绕过 ORM，重新读一次带关联的物品用于响应序列化。"""
    db.expire_all()
    item = db.scalar(_item_query().where(Item.id == item_id))
    if item is None:  # pragma: no cover - 刚更新的记录必然存在
        raise NotFoundError("信息不存在")
    return item


# --------------------------------------------------------------------------- 用户管理
def list_users(
    db: Session,
    *,
    keyword: str | None,
    role: str | None,
    status: str | None,
    page: int,
    page_size: int,
) -> tuple[list[User], int]:
    conditions = []
    if keyword:
        like = f"%{keyword}%"
        conditions.append(
            (User.username.like(like)) | (User.email.like(like)) | (User.nickname.like(like))
        )
    if role:
        conditions.append(User.role == role)
    if status:
        conditions.append(User.status == status)
    total = int(
        db.execute(select(func.count()).select_from(User).where(*conditions)).scalar() or 0
    )
    rows = list(
        db.scalars(
            select(User)
            .where(*conditions)
            .order_by(User.id)
            .offset((page - 1) * page_size)
            .limit(page_size)
        ).all()
    )
    return rows, total


def get_user_detail(db: Session, user_id: int) -> tuple[User, int, int]:
    """用户详情 + 发布数 + 认领申请数（作为申请人）。"""
    user = db.get(User, user_id)
    if user is None:
        raise NotFoundError("用户不存在")
    item_count = int(
        db.execute(select(func.count()).select_from(Item).where(Item.user_id == user_id)).scalar()
        or 0
    )
    claim_count = int(
        db.execute(
            select(func.count()).select_from(Claim).where(Claim.applicant_id == user_id)
        ).scalar()
        or 0
    )
    return user, item_count, claim_count


def _ensure_not_last_active_admin(tx: Session, target: User) -> None:
    """若目标是"启用状态的管理员"，操作后系统必须仍有其他启用管理员（docs/01 FR-09-01）。"""
    if target.role != ROLE_ADMIN or target.status != USER_STATUS_ACTIVE:
        return
    others = int(
        tx.execute(
            select(func.count())
            .select_from(User)
            .where(
                User.role == ROLE_ADMIN,
                User.status == USER_STATUS_ACTIVE,
                User.id != target.id,
            )
        ).scalar()
        or 0
    )
    if others == 0:
        raise BusinessError("系统至少需要保留一名启用状态的管理员")


def set_user_status(db: Session, admin: User, user_id: int, new_status: str) -> User:
    """禁用 / 启用用户。

    禁用：不能禁用自己；不能让系统没有启用管理员；同事务撤回其全部 ``PENDING`` 认领
    （``APPROVED`` 不动、已发布物品不下架）。
    """
    now = datetime.now()
    with immediate_transaction(db) as tx:
        target = tx.get(User, user_id)
        if target is None:
            raise NotFoundError("用户不存在")

        if new_status == USER_STATUS_DISABLED:
            if target.id == admin.id:
                raise BusinessError("不能禁用自己的账号")
            if target.status == USER_STATUS_DISABLED:
                return target  # 幂等：已禁用则不重复撤回认领、不重复写日志
            _ensure_not_last_active_admin(tx, target)

            result = tx.execute(
                update(User)
                .where(User.id == user_id, User.status == USER_STATUS_ACTIVE)
                .values(status=USER_STATUS_DISABLED, updated_at=now)
            )
            if result.rowcount != 1:
                raise ConflictError(CONFLICT_MESSAGE)

            pending = list(
                tx.execute(
                    select(Claim.id, Claim.item_id, Item.title, Item.user_id)
                    .join(Item, Item.id == Claim.item_id)
                    .where(Claim.applicant_id == user_id, Claim.status == CLAIM_STATUS_PENDING)
                ).all()
            )
            if pending:
                tx.execute(
                    update(Claim)
                    .where(Claim.applicant_id == user_id, Claim.status == CLAIM_STATUS_PENDING)
                    .values(
                        status=CLAIM_STATUS_WITHDRAWN,
                        reject_reason=REASON_ACCOUNT_DISABLED,
                        terminal_at=now,
                        updated_at=now,  # handled_at 保持 NULL（WITHDRAWN 没有处理时间）
                    )
                )
                for claim_id, item_id, item_title, publisher_id in pending:
                    _notify(
                        tx,
                        user_id=publisher_id,
                        type_=NOTIFICATION_CLAIM_WITHDRAWN,
                        title="认领申请已撤回",
                        content=f"申请人对「{item_title}」的认领申请已撤回：{REASON_ACCOUNT_DISABLED}",
                        item_id=item_id,
                        claim_id=claim_id,
                        now=now,
                    )
            audit_service.write_log(
                tx,
                actor=admin,
                action=AUDIT_USER_DISABLE,
                target_type=AUDIT_TARGET_USER,
                target_id=user_id,
                detail=target.username,
                now=now,
            )
        else:
            if target.status == USER_STATUS_ACTIVE:
                return target  # 幂等
            result = tx.execute(
                update(User)
                .where(User.id == user_id, User.status == USER_STATUS_DISABLED)
                .values(status=USER_STATUS_ACTIVE, updated_at=now)
            )
            if result.rowcount != 1:
                raise ConflictError(CONFLICT_MESSAGE)
            audit_service.write_log(
                tx,
                actor=admin,
                action=AUDIT_USER_ENABLE,
                target_type=AUDIT_TARGET_USER,
                target_id=user_id,
                detail=target.username,
                now=now,
            )
    db.expire_all()
    return db.get(User, user_id)


def set_user_role(db: Session, admin: User, user_id: int, new_role: str) -> User:
    """设置角色：不能降级自己；不能让系统没有启用管理员。"""
    now = datetime.now()
    with immediate_transaction(db) as tx:
        target = tx.get(User, user_id)
        if target is None:
            raise NotFoundError("用户不存在")
        if target.role == new_role:
            return target  # 幂等
        if target.id == admin.id and new_role != ROLE_ADMIN:
            raise BusinessError("不能降低自己的管理员权限")
        if new_role != ROLE_ADMIN:
            _ensure_not_last_active_admin(tx, target)

        result = tx.execute(
            update(User)
            .where(User.id == user_id, User.role == target.role)
            .values(role=new_role, updated_at=now)
        )
        if result.rowcount != 1:
            raise ConflictError(CONFLICT_MESSAGE)
        audit_service.write_log(
            tx,
            actor=admin,
            action=AUDIT_USER_SET_ROLE,
            target_type=AUDIT_TARGET_USER,
            target_id=user_id,
            detail=f"{target.username}: {target.role} -> {new_role}",
            now=now,
        )
    db.expire_all()
    return db.get(User, user_id)


# --------------------------------------------------------------------------- 信息审核
def list_items(
    db: Session,
    *,
    status: str | None,
    item_type: str | None,
    keyword: str | None,
    category_id: int | None,
    page: int,
    page_size: int,
) -> tuple[list[Item], int]:
    """管理端信息列表：全状态可见（含 PENDING/REJECTED/CLOSED）。"""
    conditions = []
    if status:
        conditions.append(Item.status == status)
    if item_type:
        conditions.append(Item.item_type == item_type)
    if keyword:
        like = f"%{keyword}%"
        conditions.append((Item.title.like(like)) | (Item.description.like(like)))
    if category_id is not None:
        conditions.append(Item.category_id == category_id)
    total = int(
        db.execute(select(func.count()).select_from(Item).where(*conditions)).scalar() or 0
    )
    rows = list(
        db.scalars(
            _item_query()
            .where(*conditions)
            .order_by(Item.created_at.desc(), Item.id.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        ).all()
    )
    return rows, total


def approve_item(db: Session, admin: User, item_id: int) -> Item:
    """审核通过：``PENDING`` → ``PUBLISHED``；管理员不能审核自己发布的信息。"""
    now = datetime.now()
    with immediate_transaction(db) as tx:
        item = tx.get(Item, item_id)
        if item is None:
            raise NotFoundError("信息不存在")
        if item.user_id == admin.id:
            raise PermissionDeniedError("自己发布的信息须由其他管理员审核")
        if item.status != ITEM_STATUS_PENDING:
            raise ConflictError(CONFLICT_MESSAGE)

        result = tx.execute(
            update(Item)
            .where(Item.id == item_id, Item.status == ITEM_STATUS_PENDING)
            .values(status=ITEM_STATUS_PUBLISHED, reject_reason=None, updated_at=now)
        )
        if result.rowcount != 1:
            raise ConflictError(CONFLICT_MESSAGE)

        _notify(
            tx,
            user_id=item.user_id,
            type_=NOTIFICATION_ITEM_STATUS_CHANGED,
            title="信息审核通过",
            content=f"你发布的「{item.title}」已通过审核并公开展示",
            item_id=item_id,
            claim_id=None,
            now=now,
        )
        audit_service.write_log(
            tx,
            actor=admin,
            action=AUDIT_ITEM_APPROVE,
            target_type=AUDIT_TARGET_ITEM,
            target_id=item_id,
            detail=item.title,
            now=now,
        )
    return _reload_item(db, item_id)


def reject_item(db: Session, admin: User, item_id: int, reason: str) -> Item:
    """审核驳回：``PENDING`` → ``REJECTED``，原因必填并写入 ``items.reject_reason``。"""
    now = datetime.now()
    with immediate_transaction(db) as tx:
        item = tx.get(Item, item_id)
        if item is None:
            raise NotFoundError("信息不存在")
        if item.user_id == admin.id:
            raise PermissionDeniedError("自己发布的信息须由其他管理员审核")
        if item.status != ITEM_STATUS_PENDING:
            raise ConflictError(CONFLICT_MESSAGE)

        result = tx.execute(
            update(Item)
            .where(Item.id == item_id, Item.status == ITEM_STATUS_PENDING)
            .values(
                status=ITEM_STATUS_REJECTED, reject_reason=reason[:255], updated_at=now
            )
        )
        if result.rowcount != 1:
            raise ConflictError(CONFLICT_MESSAGE)

        _notify(
            tx,
            user_id=item.user_id,
            type_=NOTIFICATION_ITEM_STATUS_CHANGED,
            title="信息审核未通过",
            content=f"你发布的「{item.title}」未通过审核：{reason}",
            item_id=item_id,
            claim_id=None,
            now=now,
        )
        audit_service.write_log(
            tx,
            actor=admin,
            action=AUDIT_ITEM_REJECT,
            target_type=AUDIT_TARGET_ITEM,
            target_id=item_id,
            detail=reason[:255],
            now=now,
        )
    return _reload_item(db, item_id)


# --------------------------------------------------------------------------- 数据统计
def _count(db: Session, model, *conditions) -> int:
    return int(
        db.execute(select(func.count()).select_from(model).where(*conditions)).scalar() or 0
    )


def get_statistics(db: Session) -> AdminStatisticsOut:
    """管理端统计（口径见 docs/01 FR-09-07、docs/04 §12.2）。"""
    users = UserStatsOut(
        total=_count(db, User),
        active=_count(db, User, User.status == USER_STATUS_ACTIVE),
        disabled=_count(db, User, User.status == USER_STATUS_DISABLED),
        admins=_count(db, User, User.role == ROLE_ADMIN),
    )
    items = ItemStatsOut(
        total=_count(db, Item),
        pending=_count(db, Item, Item.status == ITEM_STATUS_PENDING),
        published=_count(db, Item, Item.status == ITEM_STATUS_PUBLISHED),
        processing=_count(db, Item, Item.status == ITEM_STATUS_PROCESSING),
        returned=_count(db, Item, Item.status == ITEM_STATUS_RETURNED),
        closed=_count(db, Item, Item.status == ITEM_STATUS_CLOSED),
        rejected=_count(db, Item, Item.status == ITEM_STATUS_REJECTED),
        lost=_count(db, Item, Item.item_type == ITEM_TYPE_LOST),
        found=_count(db, Item, Item.item_type == ITEM_TYPE_FOUND),
    )
    approved = _count(db, Claim, Claim.status == CLAIM_STATUS_APPROVED)
    rejected = _count(db, Claim, Claim.status == CLAIM_STATUS_REJECTED)
    cancelled = _count(db, Claim, Claim.status == CLAIM_STATUS_CANCELLED)
    denominator = approved + rejected + cancelled
    claims = ClaimStatsOut(
        total=_count(db, Claim),
        pending=_count(db, Claim, Claim.status == CLAIM_STATUS_PENDING),
        approved=approved,
        rejected=rejected,
        withdrawn=_count(db, Claim, Claim.status == CLAIM_STATUS_WITHDRAWN),
        cancelled=cancelled,
        # 通过率 = approved ÷ (approved + rejected + cancelled)，不含 PENDING/WITHDRAWN
        approval_rate=round(approved / denominator, 4) if denominator else 0.0,
    )
    reports = ReportStatsOut(
        total=_count(db, Report),
        pending=_count(db, Report, Report.status == REPORT_STATUS_PENDING),
        resolved=_count(db, Report, Report.status == REPORT_STATUS_RESOLVED),
        dismissed=_count(db, Report, Report.status == REPORT_STATUS_DISMISSED),
    )

    # 最近 7 天（含今天）发布趋势：按 items.created_at 的日期聚合，无发布的日期补 0
    today: date = datetime.now().date()
    start = today - timedelta(days=6)
    rows = db.execute(
        select(func.date(Item.created_at), func.count(Item.id))
        .where(Item.created_at >= datetime.combine(start, time.min))
        .group_by(func.date(Item.created_at))
    ).all()
    counts = {str(day): int(count) for day, count in rows}
    trend = []
    for offset in range(7):
        day = (start + timedelta(days=offset)).isoformat()
        trend.append(TrendPointOut(date=day, items_published=counts.get(day, 0)))

    return AdminStatisticsOut(
        users=users, items=items, claims=claims, reports=reports, trend_last_7_days=trend
    )


__all__ = [
    "approve_item",
    "get_statistics",
    "get_user_detail",
    "list_items",
    "list_users",
    "reject_item",
    "set_user_role",
    "set_user_status",
]
