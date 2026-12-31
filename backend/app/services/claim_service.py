"""认领服务：提交 / 查看 / 同意 / 拒绝 / 撤回 / 确认归还 / 关闭联动（docs/01 FR-06、docs/04 §6、docs/09 §2、§10）。

**状态机（5 状态）与时间字段**

| 状态 | handled_at（发布者处理时间） | terminal_at（进入终态时间） |
| --- | --- | --- |
| `PENDING` | NULL | NULL |
| `APPROVED` | 有值 | **NULL（非终态）** |
| `REJECTED` | 有值 | 有值 |
| `WITHDRAWN` | NULL | 有值 |
| `CANCELLED` | 保留原同意时间 | 有值 |

**并发与失败语义（02 文档 10.2 / 09 文档 2.5~2.6）**
- 先读后写的关键流程（提交认领、同意、确认归还、关闭）用 ``immediate_transaction()``：事务一开始就 ``BEGIN IMMEDIATE`` 拿写锁，拿到锁之后再读状态；
- 所有状态变更都是"带原状态条件的 UPDATE + 检查 ``rowcount``"，不符 → 回滚 → 409（``code=1005``）；
- ``close_item_tx`` 先读物品**原始状态**再做一致性断言，不满足 → 回滚 → 500（``DataConsistencyError``，
  ``code=2000``），**不写通知、不写审计**；
- 锁等待超过 ``busy_timeout`` → 全局异常处理器转 503（``code=2001``），同样不留任何部分写入。
"""
from __future__ import annotations

import logging
from contextlib import nullcontext
from datetime import datetime

from sqlalchemy import func, inspect, select, text, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from app.core.constants import (
    CLAIM_STATUS_APPROVED,
    CLAIM_STATUS_CANCELLED,
    CLAIM_STATUS_PENDING,
    CLAIM_STATUS_REJECTED,
    CLAIM_STATUS_WITHDRAWN,
    ITEM_STATUS_CLOSED,
    ITEM_STATUS_PROCESSING,
    ITEM_STATUS_PUBLISHED,
    ITEM_STATUS_RETURNED,
    NOTIFICATION_CLAIM_APPROVED,
    NOTIFICATION_CLAIM_CANCELLED,
    NOTIFICATION_CLAIM_RECEIVED,
    NOTIFICATION_CLAIM_REJECTED,
    NOTIFICATION_CLAIM_WITHDRAWN,
    NOTIFICATION_ITEM_STATUS_CHANGED,
)
from app.core.exceptions import (
    BusinessError,
    ConflictError,
    DataConsistencyError,
    NotFoundError,
    PermissionDeniedError,
)
from app.database.session import immediate_transaction
from app.models.claim import Claim
from app.models.item import Item
from app.models.user import User
from app.schemas.claim import ClaimCreateRequest, ItemCloseResponse
from app.services import notification_service

logger = logging.getLogger(__name__)

# 视为"进行中"的认领状态（与数据库部分唯一索引 uq_claims_active 的条件一致）
ACTIVE_CLAIM_STATUSES = (CLAIM_STATUS_PENDING, CLAIM_STATUS_APPROVED)

CONFLICT_MESSAGE = "状态已变化，请刷新后重试"

# 联动文案（同时用于 claims.reject_reason 与通知内容）
REASON_OTHER_APPROVED = "该物品已同意其他认领申请"
REASON_ITEM_CLOSED = "信息已关闭"
REASON_ITEM_TAKEDOWN = "信息已被管理员下架"
REASON_CANCEL_BY_PUBLISHER = "发布者关闭信息（未完成交接）"
REASON_CANCEL_BY_ADMIN = "信息已被管理员下架"
DEFAULT_CLOSE_REASON = "发布者关闭信息"


# --------------------------------------------------------------------------- 内部工具
def _claim_query():
    """统一的认领查询：预加载物品与申请人，避免列表页 N+1。"""
    return select(Claim).options(selectinload(Claim.item), selectinload(Claim.applicant))


def _get_claim_or_404(db: Session, claim_id: int) -> Claim:
    claim = db.scalar(_claim_query().where(Claim.id == claim_id))
    if claim is None:
        raise NotFoundError("认领申请不存在")
    return claim


def _reload(db: Session, claim_id: int) -> Claim:
    """重新读一次（Core UPDATE 绕过 ORM，需要刷新才能拿到最新状态与关联对象）。"""
    db.expire_all()
    return _get_claim_or_404(db, claim_id)


def can_view_verification(claim: Claim, viewer: User) -> bool:
    """``verification_info`` 只对申请人本人与信息发布者可见（管理员也不行）。"""
    return viewer.id in (claim.applicant_id, claim.item.user_id)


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


def _write_audit_log(
    db: Session,
    *,
    actor: User | None,
    action: str,
    target_type: str,
    target_id: int | None,
    detail: str | None = None,
    now: datetime,
) -> None:
    """写操作日志（``audit_logs`` 表到阶段6 才创建，未创建时静默跳过）。

    用 ``inspect().has_table()`` 判断而不是硬编码表名依赖：过渡期不会因为"表还没建"而报错，
    阶段6 建表后同一段代码自动生效（与阶段3 中 ``claims``/``reports`` 的处理方式一致）。
    """
    if not inspect(db.get_bind()).has_table("audit_logs"):
        return
    db.execute(
        text(
            "INSERT INTO audit_logs "
            "(operator_id, operator_username, action, target_type, target_id, detail, created_at) "
            "VALUES (:operator_id, :operator_username, :action, :target_type, :target_id, :detail, :created_at)"
        ),
        {
            "operator_id": actor.id if actor is not None else None,
            "operator_username": actor.username if actor is not None else None,
            "action": action,
            "target_type": target_type,
            "target_id": target_id,
            "detail": (detail or "")[:500] or None,
            "created_at": now,
        },
    )


# --------------------------------------------------------------------------- 提交 / 查询
def submit_claim(db: Session, user: User, item_id: int, payload: ClaimCreateRequest) -> Claim:
    """提交认领申请：物品须 ``PUBLISHED``、不能认领自己的信息、不能有进行中申请。

    **并发安全（C1 修复）**：与 ``close_item_tx`` 使用**同一套加锁策略**——先 ``BEGIN IMMEDIATE``
    拿写锁，**拿到锁之后**才读物品状态，并且只以锁内读到的最新状态作为判断依据（不信任加锁前
    可能读到的旧快照）。于是"提交认领"与"关闭物品"无论谁先拿到写锁，都不会出现
    ``CLOSED`` 物品挂着 ``PENDING`` 认领（09 文档 §2.7 不变式 6/7）：

    - 关闭方先提交：本请求拿到锁后读到 ``CLOSED`` → 400，不插入；
    - 本请求先提交：关闭方拿到锁后能读到这条 ``PENDING`` 认领 → 联动置 ``REJECTED``。
    """
    now = datetime.now()
    with immediate_transaction(db) as tx:
        # 拿锁之后再读：返回的是列值而不是 ORM 实体，避免 identity map 里的旧快照干扰判断
        row = tx.execute(
            select(Item.id, Item.user_id, Item.status, Item.title).where(Item.id == item_id)
        ).first()
        if row is None:
            raise NotFoundError("信息不存在")
        if row.user_id == user.id:
            raise BusinessError("不能认领自己发布的信息")
        # 需求 FR-06-01 明确规定：非 PUBLISHED 一律 400（不是 404）
        if row.status != ITEM_STATUS_PUBLISHED:
            raise BusinessError("当前信息状态不允许提交认领申请")

        active = tx.scalar(
            select(Claim.id).where(
                Claim.item_id == item_id,
                Claim.applicant_id == user.id,
                Claim.status.in_(ACTIVE_CLAIM_STATUSES),
            )
        )
        if active is not None:
            raise ConflictError("你已提交过进行中的认领申请，请勿重复提交")

        claim = Claim(
            item_id=item_id,
            applicant_id=user.id,
            message=payload.message,
            verification_info=payload.verification_info,
            status=CLAIM_STATUS_PENDING,
            created_at=now,
            updated_at=now,
        )
        tx.add(claim)
        try:
            tx.flush()  # 先拿到 claim.id，通知才能带上 related_claim_id
        except IntegrityError:
            # 部分唯一索引 uq_claims_active 兜底（锁内预检查已挡住绝大部分情况）
            raise ConflictError("你已提交过进行中的认领申请，请勿重复提交") from None

        claim_id = claim.id  # commit 之后对象会过期，先记下主键
        _notify(
            db,
            user_id=row.user_id,
            type_=NOTIFICATION_CLAIM_RECEIVED,
            title="收到新的认领申请",
            content=f"你发布的「{row.title}」收到了一条新的认领申请，请及时处理",
            item_id=row.id,
            claim_id=claim_id,
            now=now,
        )
        _write_audit_log(
            db,
            actor=user,
            action="CLAIM_CREATE",
            target_type="CLAIM",
            target_id=claim_id,
            detail=f"item_id={item_id}",
            now=now,
        )
    return _reload(db, claim_id)


def get_claim(db: Session, claim_id: int, viewer: User) -> Claim:
    """查看单条申请：申请人 / 信息发布者 / 管理员可看，其他人按 404 处理（不泄露存在性）。"""
    claim = _get_claim_or_404(db, claim_id)
    if viewer.id in (claim.applicant_id, claim.item.user_id) or viewer.is_admin:
        return claim
    raise NotFoundError("认领申请不存在")


def list_my_claims(
    db: Session, user: User, *, status: str | None, page: int, page_size: int
) -> tuple[list[Claim], int]:
    """我提交的认领申请（分页，可按状态筛选，含 ``CANCELLED``）。"""
    conditions = [Claim.applicant_id == user.id]
    if status:
        conditions.append(Claim.status == status)
    total = int(
        db.execute(select(func.count()).select_from(Claim).where(*conditions)).scalar() or 0
    )
    rows = list(
        db.scalars(
            _claim_query()
            .where(*conditions)
            .order_by(Claim.created_at.desc(), Claim.id.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        ).all()
    )
    return rows, total


def list_received_claims(
    db: Session,
    user: User,
    *,
    status: str | None,
    item_id: int | None,
    page: int,
    page_size: int,
) -> tuple[list[Claim], int]:
    """我收到的认领申请（我是信息发布者；可按状态、物品筛选）。"""
    conditions = [Item.user_id == user.id]
    if status:
        conditions.append(Claim.status == status)
    if item_id:
        conditions.append(Claim.item_id == item_id)

    total = int(
        db.execute(
            select(func.count())
            .select_from(Claim)
            .join(Item, Item.id == Claim.item_id)
            .where(*conditions)
        ).scalar()
        or 0
    )
    rows = list(
        db.scalars(
            _claim_query()
            .join(Item, Item.id == Claim.item_id)
            .where(*conditions)
            .order_by(Claim.created_at.desc(), Claim.id.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        ).all()
    )
    return rows, total


def my_claim_status(db: Session, item_id: int, viewer: User | None) -> str | None:
    """详情页"我的认领状态"：优先返回进行中的申请，其次最近一条历史申请。"""
    if viewer is None:
        return None
    active = db.scalar(
        select(Claim.status)
        .where(
            Claim.item_id == item_id,
            Claim.applicant_id == viewer.id,
            Claim.status.in_(ACTIVE_CLAIM_STATUSES),
        )
        .order_by(Claim.id.desc())
        .limit(1)
    )
    if active is not None:
        return active
    return db.scalar(
        select(Claim.status)
        .where(Claim.item_id == item_id, Claim.applicant_id == viewer.id)
        .order_by(Claim.id.desc())
        .limit(1)
    )


# --------------------------------------------------------------------------- 同意 / 拒绝 / 撤回 / 确认归还
def _load_claim_for_publisher(tx: Session, claim_id: int, actor: User) -> tuple[Claim, Item]:
    """读申请与物品，并校验"必须是该信息的发布者"。"""
    claim = tx.get(Claim, claim_id)
    if claim is None:
        raise NotFoundError("认领申请不存在")
    item = tx.get(Item, claim.item_id)
    if item is None:
        raise NotFoundError("信息不存在")
    if item.user_id != actor.id:
        raise PermissionDeniedError("无权处理他人发布信息的认领申请")
    return claim, item


def approve_claim(db: Session, user: User, claim_id: int) -> Claim:
    """同意申请（同一事务）：申请 → ``APPROVED``、物品 → ``PROCESSING``、其他 PENDING → ``REJECTED``。"""
    now = datetime.now()
    with immediate_transaction(db) as tx:
        claim, item = _load_claim_for_publisher(tx, claim_id, user)
        if claim.status != CLAIM_STATUS_PENDING:
            raise ConflictError(CONFLICT_MESSAGE)

        result = tx.execute(
            update(Claim)
            .where(Claim.id == claim_id, Claim.status == CLAIM_STATUS_PENDING)
            .values(
                status=CLAIM_STATUS_APPROVED,
                reject_reason=None,
                handled_at=now,
                terminal_at=None,
                updated_at=now,
            )
        )
        if result.rowcount != 1:
            raise ConflictError(CONFLICT_MESSAGE)

        # 物品必须仍是 PUBLISHED：rowcount=0 说明已被"关闭/下架"等并发操作改变
        item_result = tx.execute(
            update(Item)
            .where(Item.id == item.id, Item.status == ITEM_STATUS_PUBLISHED)
            .values(status=ITEM_STATUS_PROCESSING, updated_at=now)
        )
        if item_result.rowcount != 1:
            raise ConflictError(CONFLICT_MESSAGE)

        others = list(
            tx.execute(
                select(Claim.id, Claim.applicant_id).where(
                    Claim.item_id == item.id,
                    Claim.status == CLAIM_STATUS_PENDING,
                    Claim.id != claim_id,
                )
            ).all()
        )
        if others:
            tx.execute(
                update(Claim)
                .where(
                    Claim.item_id == item.id,
                    Claim.status == CLAIM_STATUS_PENDING,
                    Claim.id != claim_id,
                )
                .values(
                    status=CLAIM_STATUS_REJECTED,
                    reject_reason=REASON_OTHER_APPROVED,
                    handled_at=now,
                    terminal_at=now,
                    updated_at=now,
                )
            )

        _notify(
            db,
            user_id=claim.applicant_id,
            type_=NOTIFICATION_CLAIM_APPROVED,
            title="认领申请已通过",
            content=f"你对「{item.title}」的认领申请已被发布者通过，请与发布者联系完成交接",
            item_id=item.id,
            claim_id=claim.id,
            now=now,
        )
        for other_id, other_applicant_id in others:
            _notify(
                db,
                user_id=other_applicant_id,
                type_=NOTIFICATION_CLAIM_REJECTED,
                title="认领申请被拒绝",
                content=f"你对「{item.title}」的认领申请被拒绝：{REASON_OTHER_APPROVED}",
                item_id=item.id,
                claim_id=other_id,
                now=now,
            )

        _write_audit_log(
            db,
            actor=user,
            action="CLAIM_APPROVE",
            target_type="CLAIM",
            target_id=claim_id,
            detail=f"item_id={item.id}",
            now=now,
        )
    return _reload(db, claim_id)


def reject_claim(db: Session, user: User, claim_id: int, reason: str) -> Claim:
    """拒绝申请：只能拒绝 ``PENDING``；``handled_at`` 与 ``terminal_at`` 同写现在。"""
    now = datetime.now()
    with immediate_transaction(db) as tx:
        claim, item = _load_claim_for_publisher(tx, claim_id, user)
        if claim.status != CLAIM_STATUS_PENDING:
            raise ConflictError(CONFLICT_MESSAGE)

        result = tx.execute(
            update(Claim)
            .where(Claim.id == claim_id, Claim.status == CLAIM_STATUS_PENDING)
            .values(
                status=CLAIM_STATUS_REJECTED,
                reject_reason=reason[:255],
                handled_at=now,
                terminal_at=now,
                updated_at=now,
            )
        )
        if result.rowcount != 1:
            raise ConflictError(CONFLICT_MESSAGE)

        _notify(
            db,
            user_id=claim.applicant_id,
            type_=NOTIFICATION_CLAIM_REJECTED,
            title="认领申请被拒绝",
            content=f"你对「{item.title}」的认领申请被拒绝：{reason}",
            item_id=item.id,
            claim_id=claim.id,
            now=now,
        )
        _write_audit_log(
            db,
            actor=user,
            action="CLAIM_REJECT",
            target_type="CLAIM",
            target_id=claim_id,
            detail=reason,
            now=now,
        )
    return _reload(db, claim_id)


def withdraw_claim(db: Session, user: User, claim_id: int) -> Claim:
    """撤回申请：仅申请人、仅 ``PENDING``；只写 ``terminal_at``，``handled_at`` 保持 NULL。"""
    now = datetime.now()
    with immediate_transaction(db) as tx:
        claim = tx.get(Claim, claim_id)
        if claim is None:
            raise NotFoundError("认领申请不存在")
        item = tx.get(Item, claim.item_id)
        if item is None:
            raise NotFoundError("信息不存在")
        if claim.applicant_id != user.id:
            raise PermissionDeniedError("只能撤回自己的认领申请")
        if claim.status != CLAIM_STATUS_PENDING:
            raise ConflictError(CONFLICT_MESSAGE)

        result = tx.execute(
            update(Claim)
            .where(Claim.id == claim_id, Claim.status == CLAIM_STATUS_PENDING)
            .values(
                status=CLAIM_STATUS_WITHDRAWN,
                terminal_at=now,
                updated_at=now,
            )
        )
        if result.rowcount != 1:
            raise ConflictError(CONFLICT_MESSAGE)

        _notify(
            db,
            user_id=item.user_id,
            type_=NOTIFICATION_CLAIM_WITHDRAWN,
            title="认领申请已撤回",
            content=f"申请人撤回了对「{item.title}」的认领申请",
            item_id=item.id,
            claim_id=claim.id,
            now=now,
        )
        _write_audit_log(
            db,
            actor=user,
            action="CLAIM_WITHDRAW",
            target_type="CLAIM",
            target_id=claim_id,
            detail=f"item_id={item.id}",
            now=now,
        )
    return _reload(db, claim_id)


def complete_claim(db: Session, user: User, claim_id: int) -> Claim:
    """确认归还：物品 ``PROCESSING`` + 本条 ``APPROVED`` → 物品 ``RETURNED``；认领保持 ``APPROVED``。"""
    now = datetime.now()
    with immediate_transaction(db) as tx:
        claim, item = _load_claim_for_publisher(tx, claim_id, user)

        if item.status == ITEM_STATUS_CLOSED or claim.status == CLAIM_STATUS_CANCELLED:
            raise BusinessError("认领已终止/信息已关闭，无法确认归还")
        if claim.status != CLAIM_STATUS_APPROVED:
            raise BusinessError("该申请不是已通过状态，无法确认归还")
        if item.status != ITEM_STATUS_PROCESSING:
            raise BusinessError("信息不在处理中，无法确认归还")

        result = tx.execute(
            update(Item)
            .where(Item.id == item.id, Item.status == ITEM_STATUS_PROCESSING)
            .values(status=ITEM_STATUS_RETURNED, returned_at=now, updated_at=now)
        )
        if result.rowcount != 1:
            raise ConflictError(CONFLICT_MESSAGE)

        _notify(
            db,
            user_id=claim.applicant_id,
            type_=NOTIFICATION_ITEM_STATUS_CHANGED,
            title="物品已确认归还",
            content=f"你申请认领的「{item.title}」已被发布者确认归还",
            item_id=item.id,
            claim_id=claim.id,
            now=now,
        )
        _write_audit_log(
            db,
            actor=user,
            action="CLAIM_COMPLETE",
            target_type="CLAIM",
            target_id=claim_id,
            detail=f"item_id={item.id}",
            now=now,
        )
    return _reload(db, claim_id)


# --------------------------------------------------------------------------- 关闭 / 下架统一事务
def close_item_tx(
    db: Session,
    item_id: int,
    *,
    actor: User,
    reason: str | None = None,
    source: str = "publisher",
    tx: Session | None = None,
) -> ItemCloseResponse:
    """物品 ``PUBLISHED``/``PROCESSING`` → ``CLOSED`` 的**唯一**事务函数（09 文档 2.5）。

    ``source``：
    - ``"publisher"``：发布者关闭本人信息（``POST /items/{id}/close``），终止原因"未完成交接"；
    - ``"admin"``：管理员下架（阶段6 ``takedown`` / 举报处理），终止原因"信息已被管理员下架"。

    ``tx``：传入**已开启**的 ``immediate_transaction`` 会话时，本函数不再自行 BEGIN/COMMIT，
    由调用方统一提交——``report_service.resolve_report`` 借此让"举报状态更新"与"下架"
    落在同一事务里（阶段6 验收：举报处理 takedown 与直接下架结果一致）。

    步骤：拿写锁 → 读原始状态 → 一致性断言 → 条件更新物品（rowcount 必须 1）→
    认领联动（PROCESSING 的 APPROVED → CANCELLED；PENDING → REJECTED）→ 通知与审计 → 提交。
    任一步失败：回滚，且**不写通知、不写审计**。
    """
    now = datetime.now()
    # tx 为 None 时自己开 immediate 事务；否则复用外层事务（with as tx 会重新绑定同名局部变量）
    context = nullcontext(tx) if tx is not None else immediate_transaction(db)
    with context as tx:
        row = tx.execute(
            select(Item.id, Item.user_id, Item.status).where(Item.id == item_id)
        ).first()
        if row is None:
            raise NotFoundError("信息不存在")
        if source == "admin":
            if not actor.is_admin:
                raise PermissionDeniedError("需要管理员权限")
        elif row.user_id != actor.id:
            raise PermissionDeniedError("无权操作他人发布的信息")

        orig_status = row.status
        if orig_status not in (ITEM_STATUS_PUBLISHED, ITEM_STATUS_PROCESSING):
            raise ConflictError(CONFLICT_MESSAGE)

        approved = list(
            tx.execute(
                select(Claim.id, Claim.applicant_id).where(
                    Claim.item_id == item_id,
                    Claim.status == CLAIM_STATUS_APPROVED,
                )
            ).all()
        )
        cancelled_count = int(
            tx.execute(
                select(func.count())
                .select_from(Claim)
                .where(Claim.item_id == item_id, Claim.status == CLAIM_STATUS_CANCELLED)
            ).scalar()
            or 0
        )

        # 运行时一致性断言：正是不变式 1/2/4 的直接检查（不满足 → 500，不写通知与审计）
        if orig_status == ITEM_STATUS_PROCESSING:
            if len(approved) != 1 or cancelled_count:
                raise DataConsistencyError(
                    "PROCESSING 物品的认领数据不一致",
                    context={
                        "item_id": item_id,
                        "orig_status": orig_status,
                        "approved_count": len(approved),
                        "cancelled_count": cancelled_count,
                    },
                )
        elif approved or cancelled_count:
            raise DataConsistencyError(
                "PUBLISHED 物品存在已通过/已终止的认领",
                context={
                    "item_id": item_id,
                    "orig_status": orig_status,
                    "approved_count": len(approved),
                    "cancelled_count": cancelled_count,
                },
            )

        pending = list(
            tx.execute(
                select(Claim.id, Claim.applicant_id).where(
                    Claim.item_id == item_id,
                    Claim.status == CLAIM_STATUS_PENDING,
                )
            ).all()
        )

        close_reason = (reason or DEFAULT_CLOSE_REASON)[:255]
        if source == "admin":
            cancel_reason = REASON_CANCEL_BY_ADMIN
            reject_reason = REASON_ITEM_TAKEDOWN
            audit_action = "ITEM_TAKEDOWN"
        else:
            cancel_reason = REASON_CANCEL_BY_PUBLISHER
            reject_reason = REASON_ITEM_CLOSED
            audit_action = "ITEM_CLOSE"

        result = tx.execute(
            update(Item)
            .where(Item.id == item_id, Item.status == orig_status)
            .values(status=ITEM_STATUS_CLOSED, reject_reason=close_reason, updated_at=now)
        )
        if result.rowcount != 1:
            raise ConflictError(CONFLICT_MESSAGE)

        item_title = tx.execute(select(Item.title).where(Item.id == item_id)).scalar() or ""

        cancelled_claim_id: int | None = None
        if orig_status == ITEM_STATUS_PROCESSING:
            cancelled_claim_id, applicant_id = approved[0]
            cancelled = tx.execute(
                update(Claim)
                .where(Claim.item_id == item_id, Claim.status == CLAIM_STATUS_APPROVED)
                .values(
                    status=CLAIM_STATUS_CANCELLED,
                    reject_reason=cancel_reason,
                    terminal_at=now,  # handled_at 保留发布者当初同意的时间，不覆盖
                    updated_at=now,
                )
            )
            if cancelled.rowcount != 1:
                raise DataConsistencyError(
                    "终止 APPROVED 认领时影响行数不为 1",
                    context={"item_id": item_id, "rowcount": cancelled.rowcount},
                )
            _notify(
                db,
                user_id=applicant_id,
                type_=NOTIFICATION_CLAIM_CANCELLED,
                title="认领已终止",
                content=f"你对「{item_title}」的认领已终止：{cancel_reason}",
                item_id=item_id,
                claim_id=cancelled_claim_id,
                now=now,
            )
            _write_audit_log(
                db,
                actor=actor,
                action="CLAIM_CANCEL",
                target_type="CLAIM",
                target_id=cancelled_claim_id,
                detail=cancel_reason,
                now=now,
            )

        if pending:
            tx.execute(
                update(Claim)
                .where(Claim.item_id == item_id, Claim.status == CLAIM_STATUS_PENDING)
                .values(
                    status=CLAIM_STATUS_REJECTED,
                    reject_reason=reject_reason,
                    handled_at=now,
                    terminal_at=now,
                    updated_at=now,
                )
            )
            for pending_id, pending_applicant_id in pending:
                _notify(
                    db,
                    user_id=pending_applicant_id,
                    type_=NOTIFICATION_CLAIM_REJECTED,
                    title="认领申请被拒绝",
                    content=f"你对「{item_title}」的认领申请被拒绝：{reject_reason}",
                    item_id=item_id,
                    claim_id=pending_id,
                    now=now,
                )

        if source == "admin":
            _notify(
                db,
                user_id=row.user_id,
                type_=NOTIFICATION_ITEM_STATUS_CHANGED,
                title="信息已被下架",
                content=f"你发布的「{item_title}」已被管理员下架：{close_reason}",
                item_id=item_id,
                claim_id=None,
                now=now,
            )

        _write_audit_log(
            db,
            actor=actor,
            action=audit_action,
            target_type="ITEM",
            target_id=item_id,
            detail=close_reason,
            now=now,
        )

    return ItemCloseResponse(
        id=item_id,
        status=ITEM_STATUS_CLOSED,
        cancelled_claim_id=cancelled_claim_id,
        rejected_claim_count=len(pending),
    )


__all__ = [
    "ACTIVE_CLAIM_STATUSES",
    "approve_claim",
    "can_view_verification",
    "close_item_tx",
    "complete_claim",
    "get_claim",
    "list_my_claims",
    "list_received_claims",
    "my_claim_status",
    "reject_claim",
    "submit_claim",
    "withdraw_claim",
]
