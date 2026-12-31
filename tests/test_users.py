"""阶段2 用户接口测试（docs/04 §3：公开信息只 4 个字段；我的统计需登录）。"""
from __future__ import annotations

import pytest

from app.core.exceptions import PermissionDeniedError
from app.core.dependencies import require_admin
from app.models.user import User

REGISTER_URL = "/api/v1/auth/register"
LOGIN_URL = "/api/v1/auth/login"


def _register_and_login(client, username="zhangsan", email="zhangsan@stu.edu.cn"):
    client.post(
        REGISTER_URL,
        json={"username": username, "email": email, "password": "abc12345"},
    )
    token = client.post(
        LOGIN_URL, json={"account": username, "password": "abc12345"}
    ).json()["data"]["access_token"]
    return {"Authorization": f"Bearer {token}"}


def test_public_user_info_has_only_four_fields(client, db_session):
    headers = _register_and_login(client)
    me = client.get("/api/v1/auth/me", headers=headers).json()["data"]
    response = client.get(f"/api/v1/users/{me['id']}")
    assert response.status_code == 200
    data = response.json()["data"]
    assert set(data) == {"id", "nickname", "avatar_url", "created_at"}
    assert "email" not in data and "phone" not in data  # 隐私字段绝不能出现


def test_unknown_user_returns_404(client):
    response = client.get("/api/v1/users/9999")
    assert response.status_code == 404
    assert response.json()["code"] == 1004


def test_my_stats_requires_login(client):
    assert client.get("/api/v1/users/me/stats").status_code == 401


def test_my_stats_returns_zero_before_business_tables_exist(client):
    headers = _register_and_login(client)
    response = client.get("/api/v1/users/me/stats", headers=headers)
    assert response.status_code == 200
    data = response.json()["data"]
    assert data == {
        "published_count": 0,
        "returned_count": 0,
        "received_claim_count": 0,
        "unread_notification_count": 0,
    }


def test_require_admin_rejects_normal_user_and_accepts_admin():
    normal = User(username="u1", email="u1@stu.edu.cn", password_hash="x", nickname="u1", role="USER")
    admin = User(username="a1", email="a1@stu.edu.cn", password_hash="x", nickname="a1", role="ADMIN")

    with pytest.raises(PermissionDeniedError):
        require_admin(normal)
    assert require_admin(admin) is admin
