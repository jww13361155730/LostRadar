"""阶段1 数据库基础设施自检：PRAGMA、事务、``BEGIN IMMEDIATE``、锁等待超时。"""
from __future__ import annotations

import time

import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError, OperationalError
from sqlalchemy.orm import sessionmaker

from app.core.config import settings
from app.database.session import (
    SessionLocal,
    TransactionStateError,
    build_engine,
    engine,
    immediate_transaction,
    in_dbapi_transaction,
)


# --------------------------------------------------------------------------- PRAGMA 自检
def test_app_engine_pragmas():
    """连接建立后 busy_timeout=配置值、foreign_keys=1、journal_mode=wal（验收标准第 10 条）。"""
    with engine.connect() as connection:
        busy_timeout = connection.exec_driver_sql("PRAGMA busy_timeout").scalar()
        foreign_keys = connection.exec_driver_sql("PRAGMA foreign_keys").scalar()
        journal_mode = connection.exec_driver_sql("PRAGMA journal_mode").scalar()
    assert int(busy_timeout) == settings.SQLITE_BUSY_TIMEOUT_MS == 5000
    assert int(foreign_keys) == 1
    assert str(journal_mode).lower() == "wal"


def test_foreign_keys_are_really_enforced(db_session):
    """PRAGMA foreign_keys=ON 真的生效：外键不存在时插入会抛 IntegrityError。"""
    db_session.execute(text("DROP TABLE IF EXISTS _fk_child"))
    db_session.execute(text("DROP TABLE IF EXISTS _fk_parent"))
    db_session.execute(text("CREATE TABLE _fk_parent (id INTEGER PRIMARY KEY)"))
    db_session.execute(
        text(
            "CREATE TABLE _fk_child ("
            " id INTEGER PRIMARY KEY,"
            " parent_id INTEGER NOT NULL REFERENCES _fk_parent(id))"
        )
    )
    db_session.commit()
    try:
        with pytest.raises(IntegrityError):
            db_session.execute(text("INSERT INTO _fk_child (parent_id) VALUES (999)"))
            db_session.commit()
    finally:
        db_session.rollback()
        db_session.execute(text("DROP TABLE IF EXISTS _fk_child"))
        db_session.execute(text("DROP TABLE IF EXISTS _fk_parent"))
        db_session.commit()


# --------------------------------------------------------------------------- 事务探针表
@pytest.fixture()
def probe_table(db_session):
    """在测试库里建一张临时探针表（阶段1 还没有业务表），用完删掉。"""
    db_session.execute(text("DROP TABLE IF EXISTS _tx_probe"))
    db_session.execute(
        text("CREATE TABLE _tx_probe (id INTEGER PRIMARY KEY AUTOINCREMENT, value TEXT NOT NULL)")
    )
    db_session.commit()
    try:
        yield
    finally:
        db_session.rollback()
        db_session.execute(text("DROP TABLE IF EXISTS _tx_probe"))
        db_session.commit()


def _count_values(value: str) -> int:
    with engine.connect() as connection:
        return int(
            connection.exec_driver_sql(
                "SELECT COUNT(*) FROM _tx_probe WHERE value = ?", (value,)
            ).scalar()
        )


# --------------------------------------------------------------------------- BEGIN IMMEDIATE
def test_immediate_transaction_commits(db_session, probe_table):
    """正常退出 with → commit，数据可见。"""
    with immediate_transaction(db_session) as tx:
        tx.execute(text("INSERT INTO _tx_probe (value) VALUES ('committed')"))
    assert _count_values("committed") == 1


def test_immediate_transaction_rolls_back_on_error(db_session, probe_table):
    """中途抛异常 → rollback，写入不生效，异常继续抛出。"""
    with pytest.raises(RuntimeError):
        with immediate_transaction(db_session) as tx:
            tx.execute(text("INSERT INTO _tx_probe (value) VALUES ('rolled-back')"))
            raise RuntimeError("模拟业务中途失败")
    assert _count_values("rolled-back") == 0


def test_select_only_does_not_open_dbapi_transaction(db_session, probe_table):
    """纯 SELECT 不会让 sqlite3 进入事务（所以“先读后写”必须先 BEGIN IMMEDIATE 再读）。"""
    db_session.execute(text("SELECT COUNT(*) FROM _tx_probe"))
    assert in_dbapi_transaction(db_session) is False
    with immediate_transaction(db_session) as tx:
        tx.execute(text("INSERT INTO _tx_probe (value) VALUES ('after-select')"))
    assert _count_values("after-select") == 1


def test_immediate_transaction_rejects_already_open_write_transaction(db_session, probe_table):
    """已经执行过写语句（DBAPI 已在事务中）时再次 BEGIN IMMEDIATE → 抛 TransactionStateError。"""
    db_session.execute(text("INSERT INTO _tx_probe (value) VALUES ('pending')"))
    assert in_dbapi_transaction(db_session) is True
    with pytest.raises(TransactionStateError):
        with immediate_transaction(db_session):
            pass
    db_session.rollback()
    assert in_dbapi_transaction(db_session) is False


# --------------------------------------------------------------------------- 锁等待超时
def test_second_writer_waits_then_times_out(db_session, probe_table):
    """第二个写事务在 busy_timeout 内等不到写锁 → OperationalError(database is locked)。

    这里用 1000ms（配置允许的最小值）新建一个引擎，让用例只等 1 秒左右；
    应用主引擎的 busy_timeout 已在上面的 PRAGMA 用例里验证为 5000ms。
    """
    lock_engine = build_engine(busy_timeout_ms=1000)
    lock_session_factory = sessionmaker(bind=lock_engine, autoflush=False)
    holder = lock_session_factory()
    blocked = lock_session_factory()
    try:
        with immediate_transaction(holder) as tx:
            tx.execute(text("INSERT INTO _tx_probe (value) VALUES ('holder')"))

            started = time.perf_counter()
            with pytest.raises(OperationalError) as exc_info:
                with immediate_transaction(blocked) as tx2:
                    tx2.execute(text("INSERT INTO _tx_probe (value) VALUES ('blocked')"))
            elapsed = time.perf_counter() - started

        assert "database is locked" in str(exc_info.value).lower()
        assert elapsed >= 0.9, f"应当等到 busy_timeout 才失败，实际只等了 {elapsed:.3f}s"
        assert elapsed < 10, f"等待时间过长：{elapsed:.3f}s"
    finally:
        holder.close()
        blocked.close()
        lock_engine.dispose()

    # holder 提交成功，blocked 被回滚
    assert _count_values("holder") == 1
    assert _count_values("blocked") == 0


def test_session_lifecycle_after_close():
    """Session 关闭后仍可复用（get_db 在每个请求结束时就是调 close，不是销毁对象）。"""
    session = SessionLocal()
    try:
        assert session.execute(text("SELECT 1")).scalar() == 1
    finally:
        session.close()
    try:
        assert session.execute(text("SELECT 1")).scalar() == 1
    finally:
        session.close()
