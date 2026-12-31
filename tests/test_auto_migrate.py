"""自动迁移开关自检（docs/02 §10.3）：测试环境=迁移，开发默认=不迁移，生产=永不自动迁移。"""
from __future__ import annotations

import pytest
from pydantic import ValidationError

from app.core.config import Settings

DEV_DB = "sqlite:///E:/projects/LostRadar/database/lostradar.db"
TEST_DB = "sqlite:///E:/projects/LostRadar/database/test_lostradar.db"
DEV_UPLOAD = "E:/projects/LostRadar/backend/uploads"
TEST_UPLOAD = "E:/projects/LostRadar/backend/uploads_test"
SECRET = "unit-test-secret-0123456789abcdef"


def _settings(app_env: str, **overrides) -> Settings:
    """按环境构造一份合法配置，再叠加个别字段覆写。"""
    values = {
        "APP_ENV": app_env,
        "DATABASE_URL": TEST_DB if app_env == "test" else DEV_DB,
        "UPLOAD_DIR": TEST_UPLOAD if app_env == "test" else DEV_UPLOAD,
        "JWT_SECRET_KEY": SECRET,
    }
    values.update(overrides)
    return Settings(**values)


@pytest.mark.parametrize(
    "app_env,flag,expected",
    [
        ("test", None, True),          # 测试环境必须自动迁移
        ("test", False, True),         # 测试环境不受开关影响
        ("development", None, False),  # 开发环境默认不迁移（本次改造的重点）
        ("development", False, False),
        ("development", True, True),   # 显式开启才迁移
        ("production", None, False),   # 生产默认不迁移
        ("production", False, False),
    ],
)
def test_auto_migrate_matrix(app_env, flag, expected):
    settings = _settings(app_env, DB_AUTO_MIGRATE=flag)
    assert settings.auto_migrate is expected


def test_production_with_auto_migrate_true_is_rejected():
    """生产环境写 DB_AUTO_MIGRATE=true 属于危险配置，启动即报错。"""
    with pytest.raises(ValidationError):
        _settings("production", DB_AUTO_MIGRATE=True)


def test_development_default_is_off_but_can_be_enabled_explicitly():
    assert _settings("development").auto_migrate is False
    assert _settings("development", DB_AUTO_MIGRATE=True).auto_migrate is True
