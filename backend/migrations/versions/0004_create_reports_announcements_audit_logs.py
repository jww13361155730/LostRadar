"""举报 / 系统公告 / 操作日志三张表

Revision ID: 0004_create_reports_announcements_audit_logs
Revises: 0003_create_claims_favorites_notifications
Create Date: 2026-12-28

阶段6 三张表（字段、索引、外键与 docs/03-数据库设计.md §10~§12 逐项对应）：
- ``reports``：举报，``(item_id, reporter_id)`` 唯一（同一人对同一信息只能举报一次），
  ``item_id`` 外键 ``RESTRICT``（有举报记录的物品不可删除）、``reporter_id`` ``CASCADE``、
  ``handled_by`` ``SET NULL``；
- ``announcements``：系统公告，``publisher_id`` ``SET NULL``，组合索引
  ``ix_announcements_published(is_published, published_at)``；
- ``audit_logs``：操作日志（只追加），``operator_id`` ``SET NULL`` + ``operator_username`` 快照，
  无 ``updated_at``。

建表后自动生效的既有代码（阶段3/4 预留的"表存在才检查"分支）：
- ``claim_service._write_audit_log`` 开始真正写入日志；
- ``item_service.delete_item`` 的"有举报记录不可删除"开始生效；
- ``home._latest_announcements`` 开始返回真实公告。

注意：本文件**手写并逐行核对**，之后由 ``tests/test_migrations.py`` 用
``compare_metadata`` 验证"迁移结果 == 模型定义"。
"""
from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0004_create_reports_announcements_audit_logs"
down_revision: str | None = "0003_create_claims_favorites_notifications"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "reports",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("item_id", sa.Integer(), nullable=False),
        sa.Column("reporter_id", sa.Integer(), nullable=False),
        sa.Column("reason", sa.String(length=20), nullable=False),
        sa.Column("description", sa.String(length=500), nullable=True),
        sa.Column("status", sa.String(length=15), server_default="PENDING", nullable=False),
        sa.Column("handled_by", sa.Integer(), nullable=True),
        sa.Column("handle_note", sa.String(length=255), nullable=True),
        sa.Column("handled_at", sa.DateTime(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.CheckConstraint(
            "status IN ('PENDING', 'RESOLVED', 'DISMISSED')",
            name="ck_reports_status",
        ),
        sa.CheckConstraint(
            "reason IN ('FAKE', 'PROHIBITED', 'AD', 'OTHER')",
            name="ck_reports_reason",
        ),
        sa.ForeignKeyConstraint(
            ["item_id"],
            ["items.id"],
            name="fk_reports_item_id_items",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["reporter_id"],
            ["users.id"],
            name="fk_reports_reporter_id_users",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["handled_by"],
            ["users.id"],
            name="fk_reports_handled_by_users",
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_reports"),
        sa.UniqueConstraint("item_id", "reporter_id", name="uq_reports_item_reporter"),
        sqlite_autoincrement=True,
    )
    op.create_index("ix_reports_status", "reports", ["status"], unique=False)
    op.create_index("ix_reports_item_id", "reports", ["item_id"], unique=False)

    op.create_table(
        "announcements",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("title", sa.String(length=100), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("publisher_id", sa.Integer(), nullable=True),
        sa.Column("is_pinned", sa.Boolean(), server_default="0", nullable=False),
        sa.Column("is_published", sa.Boolean(), server_default="1", nullable=False),
        sa.Column("published_at", sa.DateTime(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(
            ["publisher_id"],
            ["users.id"],
            name="fk_announcements_publisher_id_users",
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_announcements"),
        sqlite_autoincrement=True,
    )
    op.create_index(
        "ix_announcements_published",
        "announcements",
        ["is_published", "published_at"],
        unique=False,
    )

    op.create_table(
        "audit_logs",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("operator_id", sa.Integer(), nullable=True),
        sa.Column("operator_username", sa.String(length=50), nullable=True),
        sa.Column("action", sa.String(length=50), nullable=False),
        sa.Column("target_type", sa.String(length=30), nullable=True),
        sa.Column("target_id", sa.Integer(), nullable=True),
        sa.Column("detail", sa.String(length=500), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(
            ["operator_id"],
            ["users.id"],
            name="fk_audit_logs_operator_id_users",
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_audit_logs"),
        sqlite_autoincrement=True,
    )
    op.create_index("ix_audit_logs_operator_id", "audit_logs", ["operator_id"], unique=False)
    op.create_index(
        "ix_audit_logs_target", "audit_logs", ["target_type", "target_id"], unique=False
    )
    op.create_index("ix_audit_logs_created_at", "audit_logs", ["created_at"], unique=False)


def downgrade() -> None:
    op.drop_index("ix_audit_logs_created_at", table_name="audit_logs")
    op.drop_index("ix_audit_logs_target", table_name="audit_logs")
    op.drop_index("ix_audit_logs_operator_id", table_name="audit_logs")
    op.drop_table("audit_logs")
    op.drop_index("ix_announcements_published", table_name="announcements")
    op.drop_table("announcements")
    op.drop_index("ix_reports_item_id", table_name="reports")
    op.drop_index("ix_reports_status", table_name="reports")
    op.drop_table("reports")
