"""create categories / items / item_images tables

Revision ID: 0002_create_items
Revises: 0001_create_users
Create Date: 2026-12-27

阶段3 三张表（字段、索引、外键与 docs/03-数据库设计.md §4~§6 逐项对应）：
- ``categories``：分类字典表（启动时写入 6 条种子数据，见 init_db.seed_categories）；
- ``items``：失物/招领信息，``category_id``/``user_id`` 外键均为 ``RESTRICT``；
- ``item_images``：物品图片，``item_id`` 外键 ``CASCADE``（物品删除时图片记录一起删）。

注意：本文件是**手写并逐行核对**的，之后由 ``tests/test_migrations.py`` 用
``compare_metadata`` 验证"迁移结果 == 模型定义"。
"""
from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0002_create_items"
down_revision: str | None = "0001_create_users"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "categories",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("name", sa.String(length=50), nullable=False),
        sa.Column("icon", sa.String(length=50), nullable=True),
        sa.Column("description", sa.String(length=200), nullable=True),
        sa.Column("sort_order", sa.Integer(), server_default="0", nullable=False),
        sa.Column("is_active", sa.Boolean(), server_default="1", nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_categories"),
        sa.UniqueConstraint("name", name="uq_categories_name"),
        sqlite_autoincrement=True,
    )
    op.create_index("ix_categories_is_active", "categories", ["is_active"], unique=False)

    op.create_table(
        "items",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("item_type", sa.String(length=10), nullable=False),
        sa.Column("title", sa.String(length=100), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("category_id", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("location", sa.String(length=150), nullable=False),
        sa.Column("event_time", sa.DateTime(), nullable=False),
        sa.Column("contact", sa.String(length=120), nullable=False),
        sa.Column("status", sa.String(length=20), server_default="PENDING", nullable=False),
        sa.Column("reject_reason", sa.String(length=255), nullable=True),
        sa.Column("view_count", sa.Integer(), server_default="0", nullable=False),
        sa.Column("returned_at", sa.DateTime(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.CheckConstraint("item_type IN ('LOST', 'FOUND')", name="ck_items_type"),
        sa.CheckConstraint(
            "status IN ('PENDING', 'PUBLISHED', 'PROCESSING', 'RETURNED', 'CLOSED', 'REJECTED')",
            name="ck_items_status",
        ),
        sa.ForeignKeyConstraint(
            ["category_id"],
            ["categories.id"],
            name="fk_items_category_id_categories",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name="fk_items_user_id_users",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_items"),
        sqlite_autoincrement=True,
    )
    op.create_index("ix_items_user_id", "items", ["user_id"], unique=False)
    op.create_index("ix_items_category_id", "items", ["category_id"], unique=False)
    op.create_index("ix_items_type_status", "items", ["item_type", "status"], unique=False)
    op.create_index(
        "ix_items_status_created", "items", ["status", "created_at"], unique=False
    )
    op.create_index("ix_items_event_time", "items", ["event_time"], unique=False)

    op.create_table(
        "item_images",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("item_id", sa.Integer(), nullable=False),
        sa.Column("file_path", sa.String(length=255), nullable=False),
        sa.Column("original_name", sa.String(length=255), nullable=True),
        sa.Column("file_size", sa.Integer(), server_default="0", nullable=False),
        sa.Column("sort_order", sa.Integer(), server_default="0", nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(
            ["item_id"],
            ["items.id"],
            name="fk_item_images_item_id_items",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_item_images"),
        sqlite_autoincrement=True,
    )
    op.create_index("ix_item_images_item_id", "item_images", ["item_id"], unique=False)


def downgrade() -> None:
    op.drop_index("ix_item_images_item_id", table_name="item_images")
    op.drop_table("item_images")
    op.drop_index("ix_items_event_time", table_name="items")
    op.drop_index("ix_items_status_created", table_name="items")
    op.drop_index("ix_items_type_status", table_name="items")
    op.drop_index("ix_items_category_id", table_name="items")
    op.drop_index("ix_items_user_id", table_name="items")
    op.drop_table("items")
    op.drop_index("ix_categories_is_active", table_name="categories")
    op.drop_table("categories")
