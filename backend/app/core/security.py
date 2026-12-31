"""密码哈希与 JWT 工具（依据 docs/02 §2 安全层、docs/02 §12 技术决策）。

- 密码哈希：直接调用 ``bcrypt``（不用 passlib：Python 3.13 下 passlib 兼容性差）；
- JWT：``PyJWT`` + HS256，``sub`` 存用户 ID 字符串，``exp`` 由配置决定（默认 7 天）；
- 本模块**不访问数据库**，只做纯计算，方便单元测试。
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

import bcrypt
import jwt

from app.core.config import settings

# 密码规则（docs/01 FR-01-01 的"≥6 位含字母数字"，细化后用常量集中管理）
PASSWORD_MIN_LENGTH = 6
PASSWORD_MAX_LENGTH = 32
# bcrypt 只处理前 72 字节；限制为 32 位可打印 ASCII 后，最多 32 字节，永远不会截断
_ASCII_PRINTABLE = frozenset(chr(code) for code in range(0x21, 0x7F))


def validate_password_strength(password: str) -> str:
    """校验密码是否符合规则，返回原密码；不符合时抛 ``ValueError``（由调用方转成业务错误）。"""
    if not PASSWORD_MIN_LENGTH <= len(password) <= PASSWORD_MAX_LENGTH:
        raise ValueError(
            f"密码长度必须为 {PASSWORD_MIN_LENGTH}~{PASSWORD_MAX_LENGTH} 位"
        )
    if any(char not in _ASCII_PRINTABLE for char in password):
        raise ValueError("密码只能包含英文字母、数字和英文标点，且不能有空格")
    if not any(char.isalpha() for char in password):
        raise ValueError("密码必须包含字母")
    if not any(char.isdigit() for char in password):
        raise ValueError("密码必须包含数字")
    return password


def hash_password(password: str) -> str:
    """把明文密码变成 bcrypt 哈希（数据库只存这个值，永远不存明文）。"""
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def verify_password(password: str, password_hash: str | None) -> bool:
    """校验明文密码与哈希是否匹配（哈希为空/格式损坏时返回 False，不抛异常）。"""
    if not password_hash:
        return False
    try:
        return bcrypt.checkpw(password.encode("utf-8"), password_hash.encode("utf-8"))
    except (ValueError, TypeError):
        return False


def create_access_token(
    user_id: int, expires_minutes: int | None = None
) -> str:
    """签发访问令牌（payload 里只放用户 ID 与时间，不放角色等可被篡改的信息）。"""
    minutes = (
        expires_minutes
        if expires_minutes is not None
        else settings.JWT_ACCESS_TOKEN_EXPIRE_MINUTES
    )
    now = datetime.now(timezone.utc)
    payload = {
        "sub": str(user_id),
        "iat": now,
        "exp": now + timedelta(minutes=minutes),
    }
    return jwt.encode(
        payload, settings.JWT_SECRET_KEY, algorithm=settings.JWT_ALGORITHM
    )


def decode_token(token: str) -> int | None:
    """解析令牌，成功返回用户 ID；签名错误/过期/格式不对一律返回 ``None``。"""
    try:
        payload = jwt.decode(
            token, settings.JWT_SECRET_KEY, algorithms=[settings.JWT_ALGORITHM]
        )
        return int(payload["sub"])
    except (jwt.PyJWTError, KeyError, TypeError, ValueError):
        return None
