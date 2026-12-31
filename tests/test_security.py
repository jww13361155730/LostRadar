"""密码哈希与 JWT 的单元测试（不经过 HTTP，直接测纯函数）。"""
from __future__ import annotations

import pytest

from app.core.security import (
    create_access_token,
    decode_token,
    hash_password,
    validate_password_strength,
    verify_password,
)


def test_hash_password_produces_bcrypt_hash():
    hashed = hash_password("abc12345")
    assert hashed.startswith("$2b$"), "必须是 bcrypt 哈希（$2b$ 前缀）"
    assert "abc12345" not in hashed, "哈希里不能出现明文"
    assert len(hashed) == 60


def test_verify_password_matches_only_correct_password():
    hashed = hash_password("abc12345")
    assert verify_password("abc12345", hashed) is True
    assert verify_password("abc12346", hashed) is False
    assert verify_password("abc12345", None) is False
    assert verify_password("abc12345", "not-a-bcrypt-hash") is False


@pytest.mark.parametrize("bad", ["abc12", "abcdefgh", "12345678", "abc 12345", "密码123456"])
def test_password_rules_reject_invalid(bad):
    with pytest.raises(ValueError):
        validate_password_strength(bad)


def test_password_rules_accept_valid():
    assert validate_password_strength("abc12345") == "abc12345"
    assert validate_password_strength("A1!b2@c3") == "A1!b2@c3"


def test_token_roundtrip_returns_user_id():
    token = create_access_token(123)
    assert decode_token(token) == 123


def test_expired_token_is_rejected():
    token = create_access_token(1, expires_minutes=-1)
    assert decode_token(token) is None


def test_tampered_token_is_rejected():
    token = create_access_token(1)
    assert decode_token(token + "x") is None
    assert decode_token("not-a-token") is None
