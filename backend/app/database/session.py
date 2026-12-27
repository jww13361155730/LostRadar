"""SQLite 引擎、Session 与事务基础设施。

依据 docs/02-系统架构设计.md §10.1（会话与基础 PRAGMA）、§10.2（并发与锁等待约定）：

- 连接参数 ``connect_args={"check_same_thread": False, "timeout": 5}``；
- 每个新连接建立时执行 ``PRAGMA foreign_keys=ON`` 与 ``PRAGMA busy_timeout=<SQLITE_BUSY_TIMEOUT_MS>``；
- 建库后执行一次 ``PRAGMA journal_mode=WAL``（见 ``enable_wal_mode`` / ``init_database``）；
- 请求级 Session 由 ``get_db()`` 提供，请求结束自动关闭；
- 先读后写的关键流程用 ``immediate_transaction()``：在事务最开始执行 ``BEGIN IMMEDIATE`` 取写锁。

**全项目只允许通过本模块获取数据库连接/Session，业务代码不得自行 create_engine 或 sqlite3.connect。**
"""
from __future__ import annotations

import logging
from collections.abc import Iterator
from contextlib import contextmanager

from sqlalchemy import create_engine, event, text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import settings

logger = logging.getLogger(__name__)

SQLITE_CONNECT_TIMEOUT_SECONDS = 5
"""传给 sqlite3 的 timeout（秒），与 ``PRAGMA busy_timeout`` 同时设置（见 02 文档 10.2）。"""


def _apply_sqlite_pragmas(dbapi_connection, busy_timeout_ms: int) -> None:
    """每个新连接都要执行的 PRAGMA（``foreign_keys`` 默认是关的，必须显式打开）。"""
    cursor = dbapi_connection.cursor()
    try:
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.execute(f"PRAGMA busy_timeout={int(busy_timeout_ms)}")
    finally:
        cursor.close()


def build_engine(database_url: str | None = None, *, busy_timeout_ms: int | None = None) -> Engine:
    """创建 SQLite 引擎，并给每个新连接挂上 PRAGMA 设置。

    独立成函数是为了让测试可以创建自己的引擎（例如构造锁等待场景），
    同时保证连接参数与生产代码完全一致。
    """
    url = database_url or settings.DATABASE_URL
    timeout_ms = (
        busy_timeout_ms if busy_timeout_ms is not None else settings.SQLITE_BUSY_TIMEOUT_MS
    )
    sqlite_engine = create_engine(
        url,
        connect_args={
            "check_same_thread": False,  # FastAPI 的线程池会跨线程使用连接
            "timeout": SQLITE_CONNECT_TIMEOUT_SECONDS,
        },
        echo=False,
    )

    @event.listens_for(sqlite_engine, "connect")
    def _on_connect(dbapi_connection, _connection_record) -> None:  # noqa: ANN001
        _apply_sqlite_pragmas(dbapi_connection, timeout_ms)

    return sqlite_engine


# 全局唯一的引擎与会话工厂（导入本模块不会打开连接，因此不会创建数据库文件）
engine: Engine = build_engine()
SessionLocal = sessionmaker(bind=engine, autoflush=False)


def enable_wal_mode(target_engine: Engine | None = None) -> str:
    """执行一次 ``PRAGMA journal_mode=WAL``（WAL 是库级持久设置，建库后执行一次即可）。"""
    target = target_engine or engine
    with target.connect() as connection:
        mode = connection.exec_driver_sql("PRAGMA journal_mode=WAL").scalar()
    mode_text = str(mode).lower()
    if mode_text != "wal":
        raise RuntimeError(f"无法把 SQLite 切换到 WAL 模式，当前 journal_mode={mode_text!r}")
    logger.info("SQLite journal_mode=%s | %s", mode_text, target.url)
    return mode_text


def get_db() -> Iterator[Session]:
    """FastAPI 依赖：每个请求一个 Session，请求结束（无论成功或抛异常）都关闭。"""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


# --------------------------------------------------------------------------- 事务基础设施
class TransactionStateError(RuntimeError):
    """``BEGIN IMMEDIATE`` 使用位置错误（例如在已经开启的事务里重复开始事务）。"""


def _raw_dbapi_connection(db: Session):
    """取出 Session 当前绑定的 sqlite3 原生连接（用于判断 DBAPI 层是否已在事务中）。"""
    return db.connection().connection.dbapi_connection


def in_dbapi_transaction(db: Session) -> bool:
    """当前 SQLite 连接是否已经处在事务里。

    注意区分两个"事务"：
    - SQLAlchemy 的 ``Session.in_transaction()``：只要执行过任何语句（包括 SELECT）就是 True；
    - sqlite3 的 ``Connection.in_transaction``：pysqlite 只在第一条写语句（DML）时才隐式执行 BEGIN。

    我们关心的是后者：只要 DBAPI 已经开了事务，再执行 ``BEGIN IMMEDIATE`` 就会报
    ``cannot start a transaction within a transaction``。
    """
    return bool(getattr(_raw_dbapi_connection(db), "in_transaction", False))


@contextmanager
def immediate_transaction(db: Session) -> Iterator[Session]:
    """在会话上开一个"事务一开始就取写锁"的事务：``BEGIN IMMEDIATE`` → 成功 commit / 异常 rollback。

    为什么需要它：SQLite 默认的 deferred 事务先读后写时，可能"读到旧快照、写的时候直接
    ``SQLITE_BUSY`` 且不一定等 ``busy_timeout``"。先读后写的关键流程（认领同意、确认归还、
    关闭/下架、禁用用户）必须用本函数，保证拿到写锁之后再读数据。

    用法::

        with immediate_transaction(db) as tx:
            item = tx.get(Item, item_id)      # 拿到写锁之后再读，读到的一定是最新数据
            ...                               # 一致性断言 + 条件 UPDATE + 写通知与审计
        # 正常离开 with 块 → commit；中途抛异常 → rollback 后把异常继续抛出

    禁止：在已经开启事务（执行过写语句，或已 add 了待 flush 的对象）的会话上调用。
    """
    if in_dbapi_transaction(db) or db.new or db.dirty or db.deleted:
        raise TransactionStateError(
            "当前会话已经在事务中（已执行写操作，或有未提交的新增/修改对象），"
            "不允许重复执行 BEGIN IMMEDIATE；请在事务最开始调用 immediate_transaction()。"
        )

    db.execute(text("BEGIN IMMEDIATE"))
    try:
        yield db
        db.commit()
    except BaseException:
        db.rollback()
        raise
