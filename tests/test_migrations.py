"""Alembic 迁移体系自检（不接触开发库）。

验证三件事：
1. 迁移执行后，数据库结构必须与 ORM 模型**完全一致**（``compare_metadata`` 无差异）；
2. 迁移可重复执行（幂等），版本号落在最新 head；
3. 逐用例清理只删业务数据，**保留 ``alembic_version``**。

注意：这里的数据库是 ``tmp_path`` 下的临时文件，既不是开发库也不是测试库。
"""
from __future__ import annotations

import pytest
from alembic import command
from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
from sqlalchemy import create_engine, inspect, text

import conftest as guard
from app import models  # noqa: F401  注册全部模型
from app.database.base import Base
from app.database.init_db import (
    SchemaNotCurrentError,
    assert_schema_current,
    build_alembic_config,
    head_revision,
)
from app.database.session import SessionLocal, build_engine

EXPECTED_USER_COLUMNS = {
    "id",
    "username",
    "email",
    "password_hash",
    "nickname",
    "avatar_url",
    "phone",
    "role",
    "status",
    "must_change_password",
    "created_at",
    "updated_at",
    "last_login_at",
}


def _temp_url(tmp_path) -> str:
    return f"sqlite:///{(tmp_path / 'migration_probe.db').as_posix()}"


def test_migration_matches_models(tmp_path):
    url = _temp_url(tmp_path)
    command.upgrade(build_alembic_config(url), "head")

    engine = create_engine(url)
    try:
        with engine.connect() as connection:
            context = MigrationContext.configure(connection)
            diffs = compare_metadata(context, Base.metadata)
        assert diffs == [], f"迁移结果与模型定义不一致：{diffs}"

        inspector = inspect(engine)
        assert inspector.has_table("users")
        assert inspector.has_table("alembic_version")
        assert {column["name"] for column in inspector.get_columns("users")} == EXPECTED_USER_COLUMNS
    finally:
        engine.dispose()


def test_migration_upgrade_is_idempotent(tmp_path):
    url = _temp_url(tmp_path)
    command.upgrade(build_alembic_config(url), "head")
    command.upgrade(build_alembic_config(url), "head")  # 第二次应直接跳过

    engine = create_engine(url)
    try:
        with engine.connect() as connection:
            version = connection.execute(text("SELECT version_num FROM alembic_version")).scalar()
        assert version == head_revision()
    finally:
        engine.dispose()


def test_cleanup_keeps_alembic_version_and_tables(db_session):
    """逐用例清理只清业务数据，不动表结构，也不动 alembic_version。"""
    from app.models.user import User

    db_session.add(
        User(
            username="tmp_user",
            email="tmp@stu.edu.cn",
            password_hash="x",
            nickname="tmp",
        )
    )
    db_session.commit()

    guard.truncate_business_tables()

    session = SessionLocal()
    try:
        rows = session.execute(text("SELECT COUNT(*) FROM users")).scalar()
        version = session.execute(text("SELECT version_num FROM alembic_version")).scalar()
        has_table = session.execute(
            text("SELECT 1 FROM sqlite_master WHERE type='table' AND name='users'")
        ).first()
    finally:
        session.close()

    assert rows == 0, "业务数据应被清空"
    assert has_table is not None, "表结构必须保留"
    assert version == head_revision(), "迁移版本行必须保留"


# --------------------------------------------------------------------------- 结构自检（任务4）
def test_schema_check_passes_on_test_database():
    """测试库已迁移到 head，结构自检应直接通过。"""
    assert_schema_current()


def test_schema_check_rejects_unmigrated_database(tmp_path):
    """空库（没有 alembic_version）必须被拦下，而不是带病启动。"""
    engine = build_engine(_temp_url(tmp_path))
    try:
        with pytest.raises(SchemaNotCurrentError, match="alembic_version"):
            assert_schema_current(engine)
    finally:
        engine.dispose()


def test_schema_check_detects_manual_structure_drift(tmp_path):
    """手工删掉索引（模拟"绕过迁移改库"）→ 自检必须报错并指出不一致。"""
    url = _temp_url(tmp_path)
    command.upgrade(build_alembic_config(url), "head")
    engine = build_engine(url)
    try:
        with engine.begin() as connection:
            connection.exec_driver_sql("DROP INDEX ix_users_role")
        with pytest.raises(SchemaNotCurrentError, match="不一致"):
            assert_schema_current(engine)
    finally:
        engine.dispose()
