"""操作日志服务：统一写入与分页查询（docs/03 §12、docs/01 FR-09-08）。

- 写入**不 commit**，由调用方所在事务统一提交（与通知同一事务，避免"业务失败却留下日志"）；
- 与 ``claim_service._write_audit_log`` 一样保留"表不存在则跳过"的兼容：
  开发库尚未迁移到 0004 时，旧功能不会因写日志而报错；迁移后自动开始记录；
- 日志只追加，不提供修改/删除。
"""
from __future__ import annotations

from datetime import datetime

from sqlalchemy import func, inspect, select
from sqlalchemy.orm import Session

from app.models.audit_log import AuditLog
from app.models.user import User


def write_log(
    db: Session,
    *,
    actor: User | None,
    action: str,
    target_type: str | None = None,
    target_id: int | None = None,
    detail: str | None = None,
    now: datetime | None = None,
) -> None:
    """写一条操作日志（不 commit）。

    ``operator_username`` 存快照：操作人账号日后被删除，日志仍能追溯是谁操作的。
    """
    if not inspect(db.get_bind()).has_table("audit_logs"):
        return
    db.add(
        AuditLog(
            operator_id=actor.id if actor is not None else None,
            operator_username=actor.username if actor is not None else None,
            action=action,
            target_type=target_type,
            target_id=target_id,
            detail=(detail or "")[:500] or None,
            created_at=now or datetime.now(),
        )
    )


def list_logs(
    db: Session,
    *,
    action: str | None,
    target_type: str | None,
    operator_id: int | None,
    page: int,
    page_size: int,
) -> tuple[list[AuditLog], int]:
    """操作日志分页查询（按时间倒序，支持动作 / 对象类型 / 操作人筛选）。"""
    conditions = []
    if action:
        conditions.append(AuditLog.action == action)
    if target_type:
        conditions.append(AuditLog.target_type == target_type)
    if operator_id is not None:
        conditions.append(AuditLog.operator_id == operator_id)

    total = int(
        db.execute(select(func.count()).select_from(AuditLog).where(*conditions)).scalar() or 0
    )
    rows = list(
        db.scalars(
            select(AuditLog)
            .where(*conditions)
            .order_by(AuditLog.created_at.desc(), AuditLog.id.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        ).all()
    )
    return rows, total


__all__ = ["list_logs", "write_log"]
