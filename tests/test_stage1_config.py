"""阶段1 配置自检：docs/02 §7.1 的 3 条启动自检 + SQLITE_BUSY_TIMEOUT_MS 范围 + 只允许 SQLite。"""
from __future__ import annotations

import pytest
from pydantic import ValidationError

import conftest as guard
from app.core.config import Settings, settings, sqlite_database_path

TEST_DB_URL = "sqlite:///E:/projects/LostRadar/database/test_lostradar.db"
DEV_DB_URL = "sqlite:///E:/projects/LostRadar/database/lostradar.db"
TEST_UPLOAD_DIR = "E:/projects/LostRadar/backend/uploads_test"
DEV_UPLOAD_DIR = "E:/projects/LostRadar/backend/uploads"
SECRET = "unit-test-secret-0123456789abcdef"


def _settings(**overrides) -> Settings:
    """按“测试环境合法值”构造 Settings，再用 overrides 覆写个别字段。"""
    values = {
        "APP_ENV": "test",
        "DATABASE_URL": TEST_DB_URL,
        "UPLOAD_DIR": TEST_UPLOAD_DIR,
        "JWT_SECRET_KEY": SECRET,
    }
    values.update(overrides)
    return Settings(**values)


# --------------------------------------------------------------------------- 正常路径
def test_test_environment_settings_are_isolated():
    """测试进程的 settings 指向测试库 / 测试上传目录，且用的是测试密钥（不读 backend/.env）。"""
    assert settings.APP_ENV == "test"
    assert settings.is_test is True
    assert settings.database_path.as_posix().casefold() == guard.TEST_DB_PATH.as_posix().casefold()
    assert settings.upload_path.as_posix().casefold() == guard.TEST_UPLOAD_DIR_RAW.as_posix().casefold()
    assert settings.JWT_SECRET_KEY == guard.TEST_JWT_SECRET
    assert settings.SQLITE_BUSY_TIMEOUT_MS == 5000  # 默认值
    # 测试环境构建 Settings 时不加载 .env 文件
    assert Settings.model_config["env_file"] is None


def test_development_environment_settings_are_valid():
    dev = _settings(APP_ENV="development", DATABASE_URL=DEV_DB_URL, UPLOAD_DIR=DEV_UPLOAD_DIR)
    assert dev.is_test is False
    assert dev.database_path.as_posix().casefold() == "e:/projects/lostradar/database/lostradar.db"
    assert dev.cors_origin_list == ["http://localhost:3000", "http://127.0.0.1:8000"]


# --------------------------------------------------------------------------- §3.2 自检
def test_test_env_rejects_dev_database():
    """APP_ENV=test 但 DATABASE_URL 指向开发库 → 启动即报错。"""
    with pytest.raises(ValidationError):
        _settings(DATABASE_URL=DEV_DB_URL)


def test_test_env_rejects_dev_upload_dir():
    with pytest.raises(ValidationError):
        _settings(UPLOAD_DIR=DEV_UPLOAD_DIR)


def test_dev_env_rejects_test_database():
    """APP_ENV≠test 却指向测试库 → 启动即报错（防止开发进程误连测试库）。"""
    with pytest.raises(ValidationError):
        _settings(APP_ENV="development", DATABASE_URL=TEST_DB_URL, UPLOAD_DIR=DEV_UPLOAD_DIR)


def test_dev_env_rejects_test_upload_dir():
    with pytest.raises(ValidationError):
        _settings(APP_ENV="production", DATABASE_URL=DEV_DB_URL, UPLOAD_DIR=TEST_UPLOAD_DIR)


def test_unknown_app_env_is_rejected():
    with pytest.raises(ValidationError):
        _settings(APP_ENV="staging")


# --------------------------------------------------------------------------- 其它自检
@pytest.mark.parametrize("bad_timeout", [200, 999, 10001, 20000])
def test_busy_timeout_out_of_range_is_rejected(bad_timeout):
    with pytest.raises(ValidationError):
        _settings(SQLITE_BUSY_TIMEOUT_MS=bad_timeout)


@pytest.mark.parametrize("good_timeout", [1000, 5000, 10000])
def test_busy_timeout_within_range_is_accepted(good_timeout):
    assert _settings(SQLITE_BUSY_TIMEOUT_MS=good_timeout).SQLITE_BUSY_TIMEOUT_MS == good_timeout


def test_empty_jwt_secret_is_rejected():
    with pytest.raises(ValidationError):
        _settings(JWT_SECRET_KEY="   ")


def test_placeholder_jwt_secret_is_rejected_outside_test():
    with pytest.raises(ValidationError):
        _settings(
            APP_ENV="development",
            DATABASE_URL=DEV_DB_URL,
            UPLOAD_DIR=DEV_UPLOAD_DIR,
            JWT_SECRET_KEY="请替换为随机字符串",
        )


@pytest.mark.parametrize(
    "bad_url",
    [
        "mysql+pymysql://root:123456@localhost/lostradar",  # 只允许 SQLite
        "sqlite:///:memory:",  # 不允许内存库
        "sqlite:///relative/path/lostradar.db",  # 必须绝对路径
    ],
)
def test_only_absolute_sqlite_file_is_allowed(bad_url):
    with pytest.raises(ValidationError):
        _settings(DATABASE_URL=bad_url)
    with pytest.raises(ValueError):
        sqlite_database_path(bad_url)
