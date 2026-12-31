"""应用配置模块（集中管理，业务代码只通过 ``settings`` 读取）。

依据：docs/02-系统架构设计.md §7（配置管理）、§7.1（测试环境配置约定）。

加载优先级（pydantic-settings 规则）：
    1. 进程环境变量（最高）
    2. ``backend/.env``（**仅当 APP_ENV != "test" 时读取**）
    3. 本文件的默认值

安全要点：
    - ``APP_ENV=test`` 时不读取 ``backend/.env``，避免测试拿到真实密钥与开发库配置；
    - 启动即自检（不满足直接报错，不允许带病启动）：环境取值、测试库/测试上传目录隔离、
      ``SQLITE_BUSY_TIMEOUT_MS`` 范围（1000~10000）、只允许 SQLite、JWT 密钥非空且不是占位值。
"""
from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

# --------------------------------------------------------------------------- 路径常量
BACKEND_DIR = Path(__file__).resolve().parents[2]  # E:\projects\LostRadar\backend
PROJECT_ROOT = BACKEND_DIR.parent  # E:\projects\LostRadar
ENV_FILE = BACKEND_DIR / ".env"  # 开发/生产读取；测试环境不读取
DATABASE_DIR = PROJECT_ROOT / "database"
TEST_DATABASE_PATH = DATABASE_DIR / "test_lostradar.db"  # 测试库（唯一允许自动重建的库）
DEV_DATABASE_PATH = DATABASE_DIR / "lostradar.db"  # 开发库（测试禁止触碰）
TEST_UPLOAD_DIR = BACKEND_DIR / "uploads_test"  # 测试专用上传目录

SQLITE_URL_PREFIX = "sqlite:///"
PLACEHOLDER_JWT_SECRET = "请替换为随机字符串"
BUSY_TIMEOUT_MIN_MS = 1000
BUSY_TIMEOUT_MAX_MS = 10000


def _resolve_env_file() -> Path | None:
    """决定是否读取 ``backend/.env``（测试环境绝不读取）。"""
    current_env = os.environ.get("APP_ENV", "").strip().lower()
    if current_env == "test":
        return None
    return ENV_FILE if ENV_FILE.is_file() else None


def sqlite_database_path(database_url: str) -> Path:
    """从 ``DATABASE_URL`` 解析出 SQLite 数据库文件路径（只接受 ``sqlite:///`` 绝对路径）。"""
    url = database_url.strip()
    if not url.startswith(SQLITE_URL_PREFIX):
        raise ValueError("本项目只使用 SQLite，DATABASE_URL 必须以 sqlite:/// 开头")
    raw_path = url[len(SQLITE_URL_PREFIX) :].split("?", 1)[0]
    if not raw_path or raw_path == ":memory:":
        raise ValueError("DATABASE_URL 必须指向磁盘上的 SQLite 文件，不能使用内存库")
    path = Path(raw_path)
    if not path.is_absolute():
        raise ValueError(f"DATABASE_URL 必须指向绝对路径：{database_url}")
    return path


def _same_path(left: Path, right: Path) -> bool:
    """比较两个路径是否相同（Windows 下不区分大小写，先解析再比较）。"""
    return left.resolve().as_posix().casefold() == right.resolve().as_posix().casefold()


class Settings(BaseSettings):
    """全部配置项；字段名与 ``.env`` / 环境变量名一致（不区分大小写）。"""

    model_config = SettingsConfigDict(
        env_file=_resolve_env_file(),
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    APP_NAME: str = "LostRadar"
    APP_ENV: Literal["development", "test", "production"] = "development"
    DEBUG: bool = True

    DATABASE_URL: str = "sqlite:///E:/projects/LostRadar/database/lostradar.db"
    SQLITE_BUSY_TIMEOUT_MS: int = 5000

    JWT_SECRET_KEY: str = ""
    JWT_ALGORITHM: str = "HS256"
    JWT_ACCESS_TOKEN_EXPIRE_MINUTES: int = 10080

    UPLOAD_DIR: str = "E:/projects/LostRadar/backend/uploads"
    MAX_UPLOAD_SIZE_MB: int = 5
    MAX_ITEM_IMAGES: int = 5
    MAX_AVATAR_SIZE_MB: int = 2

    CORS_ORIGINS: str = "http://localhost:3000,http://127.0.0.1:8000"

    MATCH_SCORE_THRESHOLD: int = 60

    # ------------------------------------------------------------------ 管理员初始化
    # 只用于定位管理员账号（用户名/邮箱）；密码绝不写在配置里，
    # 由脚本 backend/scripts/init_admin.py 用 getpass 交互输入（见 docs/03 §14、docs/09 S-2）。
    ADMIN_USERNAME: str = "admin"
    ADMIN_EMAIL: str = "admin@lostradar.local"

    # ------------------------------------------------------------------ 数据库迁移
    # None = 按环境取默认值：开发/测试自动迁移，生产**不**自动迁移（需人工执行 alembic upgrade head）。
    # 显式设置 DB_AUTO_MIGRATE=true/false 可覆盖默认行为。
    DB_AUTO_MIGRATE: bool | None = None


    @field_validator("SQLITE_BUSY_TIMEOUT_MS")
    @classmethod
    def _validate_busy_timeout(cls, value: int) -> int:
        if not BUSY_TIMEOUT_MIN_MS <= value <= BUSY_TIMEOUT_MAX_MS:
            raise ValueError(
                f"SQLITE_BUSY_TIMEOUT_MS 必须在 {BUSY_TIMEOUT_MIN_MS}~{BUSY_TIMEOUT_MAX_MS} 之间，"
                f"当前为 {value}"
            )
        return value

    @model_validator(mode="after")
    def _validate_environment(self) -> "Settings":
        """启动自检：不满足即报错，不允许带病启动。"""
        database_path = sqlite_database_path(self.DATABASE_URL)  # 内部已校验：SQLite + 绝对路径
        upload_path = Path(self.UPLOAD_DIR)

        if not upload_path.is_absolute():
            raise ValueError(f"UPLOAD_DIR 必须是绝对路径：{self.UPLOAD_DIR}")

        if self.APP_ENV == "test":
            # 测试环境：必须指向测试库与测试上传目录
            if not _same_path(database_path, TEST_DATABASE_PATH):
                raise ValueError(
                    f"APP_ENV=test 时 DATABASE_URL 必须指向测试库 {TEST_DATABASE_PATH}，"
                    f"当前为 {database_path}"
                )
            if not _same_path(upload_path, TEST_UPLOAD_DIR):
                raise ValueError(
                    f"APP_ENV=test 时 UPLOAD_DIR 必须指向测试上传目录 {TEST_UPLOAD_DIR}，"
                    f"当前为 {upload_path}"
                )
        else:
            # 开发/生产环境：不得指向测试库与测试上传目录（防止误连测试库）
            if _same_path(database_path, TEST_DATABASE_PATH):
                raise ValueError(
                    f"APP_ENV={self.APP_ENV} 时 DATABASE_URL 不得指向测试库 {TEST_DATABASE_PATH}"
                )
            if _same_path(upload_path, TEST_UPLOAD_DIR):
                raise ValueError(
                    f"APP_ENV={self.APP_ENV} 时 UPLOAD_DIR 不得指向测试上传目录 {TEST_UPLOAD_DIR}"
                )

        if not self.JWT_SECRET_KEY.strip():
            raise ValueError("JWT_SECRET_KEY 不能为空（开发/生产请在 backend/.env 中填写随机字符串）")
        if self.APP_ENV != "test" and self.JWT_SECRET_KEY.strip() == PLACEHOLDER_JWT_SECRET:
            raise ValueError("JWT_SECRET_KEY 仍是 .env.example 中的占位值，请替换为随机字符串")

        if self.APP_ENV == "production" and self.DB_AUTO_MIGRATE is True:
            raise ValueError(
                "生产环境不允许在应用启动时自动迁移：请人工确认后执行 alembic upgrade head，"
                "并把 DB_AUTO_MIGRATE 设为 false 或删除该项"
            )

        return self

    # ------------------------------------------------------------------ 便捷属性
    @property
    def is_test(self) -> bool:
        """当前是否为测试环境。"""
        return self.APP_ENV == "test"

    @property
    def database_path(self) -> Path:
        """SQLite 数据库文件的绝对路径。"""
        return sqlite_database_path(self.DATABASE_URL)

    @property
    def upload_path(self) -> Path:
        """上传目录路径。"""
        return Path(self.UPLOAD_DIR)

    @property
    def cors_origin_list(self) -> list[str]:
        """把 ``CORS_ORIGINS`` 逗号串拆成列表。"""
        return [item.strip() for item in self.CORS_ORIGINS.split(",") if item.strip()]

    @property
    def auto_migrate(self) -> bool:
        """应用启动时是否自动执行 ``alembic upgrade head``。

        - ``test``：**始终**自动迁移（测试库本来就要按 P1~P9 重建）；
        - ``production``：**始终不**自动迁移，必须人工执行（配置 ``DB_AUTO_MIGRATE=true`` 会在启动自检时报错）；
        - ``development``：默认**不**迁移，只有显式配置 ``DB_AUTO_MIGRATE=true`` 才迁移。

        即使关闭自动迁移，启动时仍会执行只读结构自检（见 ``init_db.assert_schema_current``），
        不会因为"不迁移"就跳过结构检查。
        """
        if self.APP_ENV == "test":
            return True
        if self.APP_ENV == "production":
            return False
        return self.DB_AUTO_MIGRATE is True


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """返回全局唯一的配置实例（首次调用时构建并执行启动自检）。"""
    return Settings()


# 业务代码统一用：from app.core.config import settings
settings = get_settings()
