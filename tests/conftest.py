"""pytest 公共配置：测试环境变量 + 测试库保护（P1~P9）+ 常用 fixture。

安全约束见 docs/09-阶段0复审决定与v1.2修订.md §3（测试数据库自动重建的安全约束）。

核心规则（必须逐条守住）：
1. 在 import ``app`` **之前** 设置测试环境变量（APP_ENV=test / 测试库 / 测试上传目录 / 测试密钥），
   测试进程不读取 ``backend/.env``；
2. 唯一允许自动删除/重建的库文件是 ``database/test_lostradar.db``（及其 ``-wal`` / ``-shm`` 旁文件）；
   开发库 ``database/lostradar.db``、``database/backup/`` **永远禁止触碰**；
3. 白名单写死为本模块的模块级常量，**不从 .env / 环境变量 / 命令行参数读取**；
4. 任何一项保护检查不通过 → 立即抛 ``TestDatabaseProtectionError``，不执行删除、不降级、不静默跳过。
"""
from __future__ import annotations

import logging
import os
import stat
import sys
from collections.abc import Iterator
from datetime import datetime
from pathlib import Path

logger = logging.getLogger("tests.conftest")

# --------------------------------------------------------------------------- 1. 测试环境变量（必须在 import app 之前）
TEST_APP_ENV = "test"
TEST_DB_RAW_PATH = r"E:\projects\LostRadar\database\test_lostradar.db"
TEST_UPLOAD_RAW_DIR = r"E:\projects\LostRadar\backend\uploads_test"
TEST_JWT_SECRET = "test-only-jwt-secret-not-for-production-9f0a1b2c3d4e5f60"

os.environ["APP_ENV"] = TEST_APP_ENV
os.environ["DATABASE_URL"] = f"sqlite:///{TEST_DB_RAW_PATH}"
os.environ["UPLOAD_DIR"] = TEST_UPLOAD_RAW_DIR
os.environ["JWT_SECRET_KEY"] = TEST_JWT_SECRET

if os.environ.get("APP_ENV") != "test":  # 双保险：即使上面写错也不允许继续
    raise RuntimeError(
        f"测试会话中止：APP_ENV 必须是 'test'，当前为 {os.environ.get('APP_ENV')!r}。"
        "不允许用开发库跑测试，也不允许静默跳过。"
    )

# 让 conftest 的日志能看到（pytest.ini 里 log_cli=true 会实时打印）
logging.basicConfig(level=logging.INFO, format="%(levelname)s | %(name)s | %(message)s", stream=sys.stderr)

# --------------------------------------------------------------------------- 2. 白名单常量（写死，不可被环境变量覆盖）
PROJECT_ROOT = Path(r"E:\projects\LostRadar")
DATABASE_DIR_RAW = PROJECT_ROOT / "database"
TEST_DB_PATH = Path(TEST_DB_RAW_PATH)  # 白名单：唯一允许重建的测试库
DEV_DB_RAW_PATH = r"E:\projects\LostRadar\database\lostradar.db"
DEV_DB_PATH = Path(DEV_DB_RAW_PATH)  # 开发库：永远禁止触碰
BACKUP_DIR_RAW = DATABASE_DIR_RAW / "backup"  # 备份目录：永远禁止触碰
TEST_UPLOAD_DIR_RAW = Path(TEST_UPLOAD_RAW_DIR)

ALLOWED_DB_FILENAMES = (
    "test_lostradar.db",
    "test_lostradar.db-wal",
    "test_lostradar.db-shm",
)
FORBIDDEN_DEV_FILENAMES = (
    "lostradar.db",
    "lostradar.db-wal",
    "lostradar.db-shm",
)


class TestDatabaseProtectionError(RuntimeError):
    """测试库保护检查失败（P1~P9 任一不满足）。出现即中止，绝不执行删除。"""


# --------------------------------------------------------------------------- 3. 小工具
def _fold(path: Path) -> str:
    """路径比较用的键（Windows 下不区分大小写）。"""
    return path.as_posix().casefold()


def _is_link_or_junction(path: Path) -> bool:
    """文件/目录是否为符号链接或 Windows 目录联接（junction）。检查失败时保守视为“是”。"""
    try:
        if path.is_symlink():
            return True
        is_junction = getattr(path, "is_junction", None)  # Python 3.12+ 才有
        if is_junction is not None and is_junction():
            return True
    except OSError:
        return True
    return False


def _path_chain(target: Path) -> list[Path]:
    """从盘符根目录到目标本身的逐级路径，例如 E:\\ → E:\\projects → ... → 目标文件。"""
    parts = target.parts
    if not parts:
        return []
    chain: list[Path] = [Path(parts[0])]
    current = Path(parts[0])
    for part in parts[1:]:
        current = current / part
        chain.append(current)
    return chain


def _describe_links(target: Path) -> str:
    """把逐级链接检查结果拼成一句话（写进 P9 日志）。"""
    return "; ".join(
        f"{entry.name or entry.parts[0]}{'=链接' if _is_link_or_junction(entry) else '=正常'}"
        for entry in _path_chain(target)
    )


# --------------------------------------------------------------------------- 4. 保护检查 P1~P7
def assert_test_env_enabled(app_env: str | None = None) -> None:
    """启用断言（§3.2）：只有 ``APP_ENV == "test"`` 时才允许删除/重建测试库。

    ``app_env`` 参数仅供测试用例模拟“APP_ENV 被设成 development”的反向场景。
    """
    current = os.environ.get("APP_ENV", "") if app_env is None else app_env
    if current != "test":
        raise TestDatabaseProtectionError(
            f"APP_ENV={current!r}，不是 'test'：禁止删除/重建测试库（拒绝降级到开发库）"
        )


def validate_test_file_path(raw_path: str | os.PathLike[str]) -> Path:
    """对**单个**待删除的库文件执行 P1~P7 检查，返回其 ``resolve()`` 后的路径。

    检查顺序固定（见 docs/09 §3.3），任何一项不满足立刻抛
    ``TestDatabaseProtectionError``，**不会**继续到删除步骤。
    说明：P4（文件名白名单）在代码里排在 P3 之前，这样 ``test_lostradar.db.bak``
    这类“名字就不对”的路径能直接报 P4，而不必等到 P3 才被拦下。
    """
    raw_text = os.fspath(raw_path)

    # ---- P1：原始路径形态（绝对路径、无 ..、normpath 与原文一致）
    if not isinstance(raw_text, str) or not raw_text.strip():
        raise TestDatabaseProtectionError("P1 失败：路径为空")
    raw = Path(raw_text)
    if ".." in raw.parts:
        raise TestDatabaseProtectionError(f"P1 失败：路径不允许包含 '..'：{raw_text!r}")
    if not raw.is_absolute():
        raise TestDatabaseProtectionError(f"P1 失败：必须是绝对路径：{raw_text!r}")
    if os.path.normpath(raw_text) != raw_text:
        raise TestDatabaseProtectionError(
            f"P1 失败：路径必须是规范形态（os.path.normpath 与原文一致）：{raw_text!r}"
        )

    # ---- P2：原始路径链上的每一级（盘符 → ... → 目标）都不得是符号链接/目录联接
    for entry in _path_chain(raw):
        if _is_link_or_junction(entry):
            raise TestDatabaseProtectionError(
                f"P2 失败：路径链中存在符号链接或目录联接：{entry}"
            )

    # ---- P4（在 P3 之前执行）：文件名必须是白名单里的名字（主库或 -wal / -shm 旁文件）
    #      先挡掉名字不对的路径（例如 test_lostradar.db.bak），报错信息更直观；
    #      P3 再校验 resolve() 之后的真实落点。
    if raw.name.casefold() not in {name.casefold() for name in ALLOWED_DB_FILENAMES}:
        raise TestDatabaseProtectionError(
            f"P4 失败：文件名 {raw.name!r} 不在白名单 {ALLOWED_DB_FILENAMES} 中"
        )

    # ---- P3：resolve() 后必须等于白名单常量（主库或 -wal / -shm 旁文件），且解析结果本身不是链接
    resolved = raw.resolve()
    whitelist_keys = {_fold(DATABASE_DIR_RAW / name) for name in ALLOWED_DB_FILENAMES}
    if _fold(resolved) not in whitelist_keys:
        raise TestDatabaseProtectionError(
            f"P3 失败：解析后路径 {resolved} 不在白名单 {ALLOWED_DB_FILENAMES}（root={DATABASE_DIR_RAW}）中"
        )
    if resolved.name.casefold() != raw.name.casefold():
        raise TestDatabaseProtectionError(
            f"P3 失败：解析后的文件名 {resolved.name!r} 与原始文件名 {raw.name!r} 不一致"
        )
    if _is_link_or_junction(resolved):
        raise TestDatabaseProtectionError(f"P3 失败：解析后的路径本身是链接：{resolved}")

    # ---- P5：父目录必须严格等于 database 目录，且该目录不是链接/联接
    if _fold(resolved.parent) != _fold(DATABASE_DIR_RAW):
        raise TestDatabaseProtectionError(
            f"P5 失败：父目录 {resolved.parent} 不是 {DATABASE_DIR_RAW}"
        )
    if _is_link_or_junction(DATABASE_DIR_RAW):
        raise TestDatabaseProtectionError(f"P5 失败：database 目录本身是链接/联接：{DATABASE_DIR_RAW}")

    # ---- P6：不得等于开发库（含旁文件），不得位于 database\backup\ 之下
    if resolved.name.casefold() in {name.casefold() for name in FORBIDDEN_DEV_FILENAMES} or (
        _fold(resolved) == _fold(DEV_DB_PATH)
    ):
        raise TestDatabaseProtectionError(f"P6 失败：目标是开发库文件，永远禁止删除：{resolved}")
    resolved_text = _fold(resolved)
    backup_text = _fold(BACKUP_DIR_RAW)
    if resolved_text == backup_text or resolved_text.startswith(backup_text + "/"):
        raise TestDatabaseProtectionError(f"P6 失败：目标位于备份目录之下：{resolved}")

    # ---- P7：后缀检查；目标存在时必须是普通文件（lstat 不跟随链接）
    if raw.name.casefold() == "test_lostradar.db" and raw.suffix.casefold() != ".db":
        raise TestDatabaseProtectionError(f"P7 失败：后缀必须是 .db：{raw.name!r}")
    if os.path.lexists(resolved):
        file_stat = os.lstat(resolved)
        if stat.S_ISLNK(file_stat.st_mode):
            raise TestDatabaseProtectionError(f"P7 失败：目标是符号链接：{resolved}")
        if stat.S_ISDIR(file_stat.st_mode):
            raise TestDatabaseProtectionError(f"P7 失败：目标是目录：{resolved}")
        if not stat.S_ISREG(file_stat.st_mode):
            raise TestDatabaseProtectionError(f"P7 失败：目标不是普通文件：{resolved}")

    return resolved


# --------------------------------------------------------------------------- 5. 删除（P8 / P9）
def delete_test_db_file(raw_path: str | os.PathLike[str], *, action: str = "删除测试库文件") -> bool:
    """删除**单个**白名单内的测试库文件（P8），并打印 P9 审计日志。

    返回 True 表示确实删掉了文件，False 表示文件本来就不存在。
    """
    assert_test_env_enabled()
    resolved = validate_test_file_path(raw_path)  # P1~P7
    raw = Path(os.fspath(raw_path))

    # ---- P9：删除前把 原始路径 + 解析路径 + 链接检查结果 + 动作 + 时间 写日志
    logger.info(
        "测试库保护检查通过（P1~P7） | 动作=%s | 原始路径=%s | 解析路径=%s | 链接检查=%s | 时间=%s",
        action,
        raw,
        resolved,
        _describe_links(raw),
        datetime.now().isoformat(timespec="seconds"),
    )

    if not os.path.lexists(resolved):
        return False

    # ---- P8：删除前再执行一次 P1~P7，并用 lstat 复核（缩小“检查后被换成链接”的窗口）
    rechecked = validate_test_file_path(raw_path)
    file_stat = os.lstat(rechecked)
    if stat.S_ISLNK(file_stat.st_mode) or not stat.S_ISREG(file_stat.st_mode):
        raise TestDatabaseProtectionError(f"P8 失败：删除前复核发现目标不是普通文件：{rechecked}")
    if rechecked.name.casefold() not in {name.casefold() for name in ALLOWED_DB_FILENAMES}:
        raise TestDatabaseProtectionError(f"P8 失败：目标不在白名单内：{rechecked}")

    # 只删这一个普通文件：Path.unlink(missing_ok=True)；禁止 rmtree / glob / iterdir 批量删除
    rechecked.unlink(missing_ok=True)
    logger.info("已删除测试库文件（P8） | %s", rechecked)
    return True


def delete_all_test_db_files(action: str = "删除测试库") -> list[str]:
    """逐个删除主库 + -wal + -shm（只删白名单里的这 3 个文件，不碰任何目录）。"""
    deleted: list[str] = []
    for filename in ALLOWED_DB_FILENAMES:
        raw_path = DATABASE_DIR_RAW / filename
        if delete_test_db_file(raw_path, action=action):
            deleted.append(filename)
    return deleted


# --------------------------------------------------------------------------- 6. 开发库快照（不变量检查用）
def dev_db_snapshot() -> dict[str, tuple[int, int] | None]:
    """开发库“指纹”：每个文件 = (大小, 修改时间 ns)；不存在则为 None。

    只用 ``os.lstat`` 读元数据，不打开文件、不修改任何东西。
    """
    snapshot: dict[str, tuple[int, int] | None] = {}
    for filename in FORBIDDEN_DEV_FILENAMES:
        path = DATABASE_DIR_RAW / filename
        if not os.path.lexists(path):
            snapshot[filename] = None
            continue
        info = os.lstat(path)
        snapshot[filename] = (info.st_size, info.st_mtime_ns)
    return snapshot


DEV_DB_SNAPSHOT_AT_IMPORT = dev_db_snapshot()


# --------------------------------------------------------------------------- 7. fixtures
import pytest  # noqa: E402  （放在这里是为了强调：环境变量在上方已经设置完毕）

from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy.exc import OperationalError  # noqa: E402
from sqlalchemy.orm import Session  # noqa: E402


def _cleanup_test_upload_dir() -> None:
    """只清理 ``backend/uploads_test`` 里的普通文件（不删目录、不越界、不碰 uploads/）。"""
    dir_path = TEST_UPLOAD_DIR_RAW
    if not dir_path.is_dir() or _is_link_or_junction(dir_path):
        return
    dir_prefix = _fold(dir_path) + "/"
    for entry in dir_path.iterdir():
        if entry.is_symlink() or entry.is_dir():
            continue
        if entry.is_file() and _fold(entry).startswith(dir_prefix):
            entry.unlink(missing_ok=True)


@pytest.fixture(scope="session", autouse=True)
def test_environment() -> Iterator[None]:
    """整个测试会话的守门员：校验环境 → 重建测试库 → 会话结束清理 → 核对开发库未变。"""
    assert_test_env_enabled()
    logger.info(
        "测试会话开始 | APP_ENV=%s | 测试库=%s | 测试上传目录=%s",
        os.environ.get("APP_ENV"),
        TEST_DB_PATH,
        TEST_UPLOAD_DIR_RAW,
    )

    from app.database.init_db import init_database
    from app.database.session import engine

    TEST_UPLOAD_DIR_RAW.mkdir(parents=True, exist_ok=True)

    # 会话开始：先释放旧连接，再逐个删除白名单里的 3 个文件，然后按 Alembic 迁移重建表结构
    engine.dispose()
    deleted = delete_all_test_db_files(action="会话开始时重建测试库")
    logger.info("会话开始删除的测试库文件：%s", deleted or "（无，首次运行）")
    init_database()

    try:
        yield
    finally:
        # 会话结束：同样先释放连接再按 P1~P9 删除（仓库不残留测试库文件）
        engine.dispose()
        delete_all_test_db_files(action="会话结束时清理测试库")
        _cleanup_test_upload_dir()
        snapshot_after = dev_db_snapshot()
        if snapshot_after != DEV_DB_SNAPSHOT_AT_IMPORT:
            raise TestDatabaseProtectionError(
                "开发库指纹在测试会话期间发生变化！"
                f" before={DEV_DB_SNAPSHOT_AT_IMPORT} after={snapshot_after}"
            )
        logger.info("开发库指纹会话前后一致（未被触碰）：%s", snapshot_after)


@pytest.fixture(scope="session")
def fastapi_app():
    """导入并返回 FastAPI 应用实例（此时环境变量早已指向测试库）。"""
    from app.main import app

    return app


@pytest.fixture(scope="session")
def client(fastapi_app) -> Iterator[TestClient]:
    """带 lifespan 的测试客户端（``with`` 会触发启动/关闭生命周期）。"""
    with TestClient(fastapi_app, raise_server_exceptions=False) as test_client:
        yield test_client


@pytest.fixture()
def db_session() -> Iterator[Session]:
    """直连测试库的 Session（用完一定 rollback + close）。"""
    from app.database.session import SessionLocal

    session = SessionLocal()
    try:
        yield session
    finally:
        session.rollback()
        session.close()


# --------------------------------------------------------------------------- 8. 逐用例数据隔离（阶段2）
def truncate_business_tables() -> None:
    """清空业务表里的**数据**，但保留表结构、索引与 ``alembic_version``。

    为什么不用"删表重建"：每个用例都建一次表会把测试时间拉长好几倍；
    为什么不用"事务回滚隔离"：请求走的是 ``get_db()`` 自己的连接，
    把测试连接硬塞进去会绕开真实请求路径，测出来的东西不可信。
    因此选择"按外键依赖逆序 DELETE"，简单、可预测，也不碰 P1~P9 的任何约束。
    """
    from sqlalchemy import text

    from app import models  # noqa: F401  确保全部模型已注册到 Base.metadata
    from app.database.base import Base
    from app.database.session import SessionLocal

    session = SessionLocal()
    try:
        for table in reversed(Base.metadata.sorted_tables):
            session.execute(table.delete())
        has_sequence = session.execute(
            text("SELECT 1 FROM sqlite_master WHERE type='table' AND name='sqlite_sequence'")
        ).first()
        if has_sequence:  # AUTOINCREMENT 表的自增计数也归零，让用例之间的 id 可预测
            session.execute(text("DELETE FROM sqlite_sequence"))
        session.commit()
    except OperationalError as exc:  # 仍有连接持锁时不掩盖，只记录（避免污染后续用例）
        session.rollback()
        logger.warning("用例结束清理业务数据失败（数据库被占用）：%s", exc)
    finally:
        session.close()

    # 分类是启动时写入的种子数据：逐用例清理后立即恢复，
    # 让每个用例都从"生产环境启动后"的同一初始状态开始（分类 id 也保持 1~6）。
    from app.database.init_db import seed_categories

    seed_categories()


@pytest.fixture(autouse=True)
def clean_business_data() -> Iterator[None]:
    """每个用例结束后清空业务数据，避免"上个用例注册的账号"污染下个用例。"""
    yield
    truncate_business_tables()
