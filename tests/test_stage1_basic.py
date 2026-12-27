"""阶段1 自检用例：测试库保护（docs/09 §3.5 的 7 条）+ P1~P9 补充用例。

这些用例证明：测试进程只可能碰 ``database/test_lostradar.db``（及 ``-wal``/``-shm``），
任何非法路径、符号链接、目录联接、非 test 环境都会被立即拒绝。
"""
from __future__ import annotations

import logging
import os
import subprocess
from pathlib import Path

import pytest

import conftest as guard

logger = logging.getLogger(__name__)


def _make_junction(link: Path, target: Path) -> bool:
    """Windows 下用 ``mklink /J`` 创建目录联接（不需要管理员权限）。成功返回 True。"""
    result = subprocess.run(  # noqa: S603
        ["cmd", "/c", "mklink", "/J", str(link), str(target)],
        capture_output=True,
        text=True,
        encoding="mbcs",
        errors="replace",
    )
    if result.returncode != 0:
        logger.warning("创建目录联接失败 | link=%s | stderr=%s", link, result.stderr.strip())
    return result.returncode == 0


# --------------------------------------------------------------------------- §3.5 用例 1
def test_01_session_fixture_rebuilds_test_database(test_environment):
    """会话 fixture 能重建 test_lostradar.db，并已切到 WAL。"""
    assert guard.TEST_DB_PATH.is_file(), "测试库文件应由会话 fixture 重建"
    assert not guard._is_link_or_junction(guard.TEST_DB_PATH)

    from app.database.session import engine

    with engine.connect() as connection:
        mode = connection.exec_driver_sql("PRAGMA journal_mode").scalar()
        foreign_keys = connection.exec_driver_sql("PRAGMA foreign_keys").scalar()
    assert str(mode).lower() == "wal"
    assert int(foreign_keys) == 1


# --------------------------------------------------------------------------- §3.5 用例 2（P6）
@pytest.mark.parametrize(
    "raw_path",
    [
        r"E:\projects\LostRadar\database\lostradar.db",
        r"E:\projects\LostRadar\database\lostradar.db-wal",
        r"E:\projects\LostRadar\database\LOSTRADAR.DB",  # Windows 下不区分大小写，同样必须拒绝
    ],
)
def test_02_dev_database_path_is_rejected(raw_path):
    """开发库（含旁文件）传给断言函数 → 必须抛异常（P6 生效）。"""
    with pytest.raises(guard.TestDatabaseProtectionError):
        guard.validate_test_file_path(raw_path)
    with pytest.raises(guard.TestDatabaseProtectionError):
        guard.delete_test_db_file(raw_path, action="反向用例：尝试删除开发库")


# --------------------------------------------------------------------------- §3.5 用例 3（P1/P3/P4/P5/P7）
@pytest.mark.parametrize(
    "raw_path,expected_marker",
    [
        (r"E:\projects\LostRadar\database\sub\test_lostradar.db", "P3"),  # 父目录不对
        (r"E:\projects\LostRadar\database\test_lostradar.db.bak", "P4"),  # 文件名不在白名单
        (r"E:\projects\LostRadar\database\..\database\test_lostradar.db", "P1"),  # 含 ..
        (r"database\test_lostradar.db", "P1"),  # 相对路径
        (r"E:\projects\LostRadar\database\backup\test_lostradar.db", "P3"),  # 备份目录
        (r"E:\projects\LostRadar\backend\uploads_test\test_lostradar.db", "P3"),  # 不在 database 目录
    ],
)
def test_03_illegal_paths_are_rejected(raw_path, expected_marker):
    """非法路径传入 → 必须抛异常，且错误信息能对应到具体检查项。"""
    with pytest.raises(guard.TestDatabaseProtectionError) as exc_info:
        guard.validate_test_file_path(raw_path)
    assert expected_marker in str(exc_info.value)


def test_03b_whitelist_paths_pass_validation():
    """白名单内的 3 个路径（主库 + 旁文件）必须通过 P1~P7。"""
    for filename in guard.ALLOWED_DB_FILENAMES:
        resolved = guard.validate_test_file_path(guard.DATABASE_DIR_RAW / filename)
        assert resolved == guard.TEST_DB_PATH.parent / filename


# --------------------------------------------------------------------------- §3.5 用例 4
def test_04_enable_assertion_rejects_non_test_env():
    """APP_ENV 不是 test 时，启用断言必须报错（§3.2 生效）。"""
    with pytest.raises(guard.TestDatabaseProtectionError):
        guard.assert_test_env_enabled("development")
    with pytest.raises(guard.TestDatabaseProtectionError):
        guard.assert_test_env_enabled("production")
    # 当前测试进程是 test，不应报错
    guard.assert_test_env_enabled()
    assert os.environ["APP_ENV"] == "test"


# --------------------------------------------------------------------------- §3.5 用例 5
def test_05_dev_database_stat_unchanged():
    """不变量：测试运行前后 database/lostradar.db 的存在性/大小/修改时间完全未变化。"""
    snapshot_now = guard.dev_db_snapshot()
    logger.info("开发库指纹 | 进入本用例时=%s | 现在=%s", guard.DEV_DB_SNAPSHOT_AT_IMPORT, snapshot_now)
    assert snapshot_now == guard.DEV_DB_SNAPSHOT_AT_IMPORT


# --------------------------------------------------------------------------- §3.5 用例 6（P2：父目录是目录联接）
def test_06_junction_parent_directory_is_rejected(tmp_path):
    """database\\_link_probe 是指向临时目录的目录联接 → 其下路径必须被 P2 拒绝。"""
    link = guard.DATABASE_DIR_RAW / "_link_probe"
    assert not os.path.lexists(link), f"前置条件失败：{link} 已存在（上次运行残留？请人工确认后清理）"

    target = tmp_path / "junction_target"
    target.mkdir()
    if not _make_junction(link, target):
        pytest.skip("当前系统无法创建目录联接（mklink /J 失败），跳过 P2 联接用例")

    try:
        assert guard._is_link_or_junction(link), "刚创建的目录联接应被识别为链接"
        with pytest.raises(guard.TestDatabaseProtectionError) as exc_info:
            # 传白名单测试库在联接目录下的同名路径：resolve() 前就必须被 P2 拦下
            guard.validate_test_file_path(str(link / "test_lostradar.db"))
        assert "P2" in str(exc_info.value)

        with pytest.raises(guard.TestDatabaseProtectionError):
            guard.delete_test_db_file(str(link / "test_lostradar.db"), action="反向用例：经联接目录删除")

        # 联接目录下的文件根本没被删：目标目录仍是空的
        assert list(target.iterdir()) == []
    finally:
        # 只删除联接本身（os.rmdir 对目录联接只移除链接，不会删除目标目录里的内容）
        assert guard._is_link_or_junction(link)
        link.rmdir()
        assert target.is_dir()
        assert list(target.iterdir()) == []


# --------------------------------------------------------------------------- §3.5 用例 7（P2/P7：目标文件本身是链接）
def test_07_symlinked_target_file_is_rejected(tmp_path):
    """把 database\\test_lostradar.db 做成指向临时文件的符号链接 → 必须被拒绝。"""
    from app.database.init_db import init_database
    from app.database.session import engine

    real_dir = tmp_path / "real"
    real_dir.mkdir()
    real_file = real_dir / "test_lostradar.db"
    real_file.write_bytes(b"")  # 临时目录里的“真实”文件（不是项目库文件）

    # 先安全地移除测试库（仍走 P1~P9），再建立符号链接；结束后无论如何都要还原测试库
    engine.dispose()
    guard.delete_all_test_db_files(action="用例7：临时移除测试库以建立符号链接")
    try:
        os.symlink(real_file, guard.TEST_DB_PATH)
    except OSError as exc:
        # Windows 未开开发者模式时 os.symlink 常见 WinError 1314 → 用文档允许的目录联接兜底
        logger.warning("os.symlink 不可用（%s），改用文档允许的目录联接兜底方案", exc)
        init_database()
        _assert_junction_fallback_rejected(tmp_path)
        return

    try:
        assert guard._is_link_or_junction(guard.TEST_DB_PATH), "刚创建的符号链接应被识别"
        with pytest.raises(guard.TestDatabaseProtectionError) as exc_info:
            guard.validate_test_file_path(str(guard.TEST_DB_PATH))
        message = str(exc_info.value)
        assert "P2" in message or "P7" in message
        with pytest.raises(guard.TestDatabaseProtectionError):
            guard.delete_test_db_file(str(guard.TEST_DB_PATH), action="反向用例：删除符号链接目标")
        # 指向的临时文件不能被动到
        assert real_file.is_file()
    finally:
        # 只移除符号链接本身（unlink 删的是链接，不是它指向的文件），然后重建测试库
        guard.TEST_DB_PATH.unlink()
        assert real_file.is_file()
        init_database()


def _assert_junction_fallback_rejected(tmp_path: Path) -> None:
    """os.symlink 不可用时的兜底：用目录联接模拟“路径链里有链接”的情形。"""
    target = tmp_path / "fallback_target"
    target.mkdir()
    (target / "lostradar.db").write_bytes(b"")
    link = guard.DATABASE_DIR_RAW / "_link_probe"
    assert not os.path.lexists(link), f"前置条件失败：{link} 已存在"
    if not _make_junction(link, target):
        pytest.skip("当前系统既不能 os.symlink 也不能 mklink /J，无法运行链接用例")
    try:
        with pytest.raises(guard.TestDatabaseProtectionError) as exc_info:
            guard.validate_test_file_path(str(link / "lostradar.db"))
        assert "P2" in str(exc_info.value) or "P6" in str(exc_info.value)
    finally:
        assert guard._is_link_or_junction(link)
        link.rmdir()


# --------------------------------------------------------------------------- P8 / P9 补充
def test_08_delete_only_touches_single_whitelisted_file(tmp_path):
    """P8：删除函数只接受白名单里的单个普通文件，其它一切路径都拒绝。"""
    outside = tmp_path / "test_lostradar.db"  # 名字合法但不在 database 目录
    outside.write_bytes(b"keep me")
    with pytest.raises(guard.TestDatabaseProtectionError):
        guard.delete_test_db_file(outside)
    assert outside.is_file(), "不在白名单目录的文件绝不能被删除"

    assert guard.DATABASE_DIR_RAW.is_dir(), "删除动作绝不能删除目录"


def test_09_guard_constants_are_not_overridable_by_env(monkeypatch):
    """白名单常量是模块级常量：环境变量写什么都改变不了它（防止被环境变量引导去删开发库）。"""
    monkeypatch.setenv("DATABASE_URL", "sqlite:///E:/projects/LostRadar/database/lostradar.db")
    monkeypatch.setenv("TEST_DB_PATH", r"E:\projects\LostRadar\database\lostradar.db")
    assert guard.TEST_DB_PATH == Path(r"E:\projects\LostRadar\database\test_lostradar.db")
    with pytest.raises(guard.TestDatabaseProtectionError):
        guard.validate_test_file_path(r"E:\projects\LostRadar\database\lostradar.db")
