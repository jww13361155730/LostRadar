"""认领申请 / 收藏 / 站内通知三张表

Revision ID: 0003_create_claims_favorites_notifications
Revises: 0002_create_items
Create Date: 2026-12-27

阶段4 三张表（字段、索引、外键与 docs/03-数据库设计.md §7~§9 逐项对应）：
- ``claims``：认领申请，``item_id`` / ``applicant_id`` 外键均为 ``RESTRICT``；
  含两条**部分唯一索引**（``uq_claims_active`` 同一人对同一物品只能有一条进行中申请、
  ``uq_claims_one_approved`` 同一物品最多一条已通过）与两条时间字段 CHECK（v1.3）；
- ``favorites``：收藏，外键 ``CASCADE``，``(user_id, item_id)`` 唯一；
- ``notifications``：站内通知，``related_item_id`` / ``related_claim_id`` 故意不加外键。

注意：本文件**手写并逐行核对**，之后由 ``tests/test_migrations.py`` 用
``compare_metadata`` 验证"迁移结果 == 模型定义"。
"""
from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0003_create_claims_favorites_notifications"
down_revision: str | None = "0002_create_items"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "claims",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("item_id", sa.Integer(), nullable=False),
        sa.Column("applicant_id", sa.Integer(), nullable=False),
        sa.Column("message", sa.Text(), nullable=False),
        sa.Column("verification_info", sa.Text(), nullable=False),
        sa.Column("status", sa.String(length=15), server_default="PENDING", nullable=False),
        sa.Column("reject_reason", sa.String(length=255), nullable=True),
        sa.Column("handled_at", sa.DateTime(), nullable=True),
        sa.Column("terminal_at", sa.DateTime(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.CheckConstraint(
            "status IN ('PENDING', 'APPROVED', 'REJECTED', 'WITHDRAWN', 'CANCELLED')",
            name="ck_claims_status",
        ),
        sa.CheckConstraint(
            "(status IN ('PENDING', 'WITHDRAWN') AND handled_at IS NULL) OR "
            "(status IN ('APPROVED', 'REJECTED', 'CANCELLED') AND handled_at IS NOT NULL)",
            name="ck_claims_handled_at",
        ),
        sa.CheckConstraint(
            "(status IN ('PENDING', 'APPROVED') AND terminal_at IS NULL) OR "
            "(status IN ('REJECTED', 'WITHDRAWN', 'CANCELLED') AND terminal_at IS NOT NULL)",
            name="ck_claims_terminal_at",
        ),
        sa.ForeignKeyConstraint(
            ["applicant_id"],
            ["users.id"],
            name="fk_claims_applicant_id_users",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["item_id"],
            ["items.id"],
            name="fk_claims_item_id_items",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_claims"),
        sqlite_autoincrement=True,
    )
    op.create_index("ix_claims_item_id", "claims", ["item_id"], unique=False)
    op.create_index("ix_claims_applicant_id", "claims", ["applicant_id"], unique=False)
    op.create_index("ix_claims_status", "claims", ["status"], unique=False)
    # 部分唯一索引：SQLite 支持 CREATE UNIQUE INDEX ... WHERE <条件>
    op.create_index(
        "uq_claims_active",
        "claims",
        ["item_id", "applicant_id"],
        unique=True,
        sqlite_where=sa.text("status IN ('PENDING', 'APPROVED')"),
    )
    op.create_index(
        "uq_claims_one_approved",
        "claims",
        ["item_id"],
        unique=True,
        sqlite_where=sa.text("status = 'APPROVED'"),
    )

    op.create_table(
        "favorites",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("item_id", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(
            ["item_id"],
            ["items.id"],
            name="fk_favorites_item_id_items",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name="fk_favorites_user_id_users",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_favorites"),
        sa.UniqueConstraint("user_id", "item_id", name="uq_favorites_user_item"),
        sqlite_autoincrement=True,
    )
    op.create_index("ix_favorites_user_id", "favorites", ["user_id"], unique=False)
    op.create_index("ix_favorites_item_id", "favorites", ["item_id"], unique=False)

    op.create_table(
        "notifications",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("type", sa.String(length=30), nullable=False),
        sa.Column("title", sa.String(length=100), nullable=False),
        sa.Column("content", sa.String(length=500), nullable=False),
        sa.Column("related_item_id", sa.Integer(), nullable=True),
        sa.Column("related_claim_id", sa.Integer(), nullable=True),
        sa.Column("is_read", sa.Boolean(), server_default="0", nullable=False),
        sa.Column("read_at", sa.DateTime(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name="fk_notifications_user_id_users",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_notifications"),
        sqlite_autoincrement=True,
    )
    op.create_index(
        "ix_notifications_user_read", "notifications", ["user_id", "is_read"], unique=False
    )
    op.create_index(
        "ix_notifications_user_created",
        "notifications",
        ["user_id", "created_at"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index("ix_notifications_user_created", table_name="notifications")
    op.drop_index("ix_notifications_user_read", table_name="notifications")
    op.drop_table("notifications")
    op.drop_index("ix_favorites_item_id", table_name="favorites")
    op.drop_index("ix_favorites_user_id", table_name="favorites")
    op.drop_table("favorites")
    op.drop_index("uq_claims_one_approved", table_name="claims")
    op.drop_index("uq_claims_active", table_name="claims")
    op.drop_index("ix_claims_status", table_name="claims")
    op.drop_index("ix_claims_applicant_id", table_name="claims")
    op.drop_index("ix_claims_item_id", table_name="claims")
    op.drop_table("claims")
