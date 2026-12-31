"""阶段2 认证接口测试（对应 docs/06 阶段2 验收标准 1~9 与 docs/09 §4.5）。

约定：
- 所有请求都走真实 HTTP（TestClient）+ 真实 SQLite 测试库；
- 每个用例结束后 conftest 的 ``clean_business_data`` 会清空业务数据，用例之间互不影响；
- 需要伪造"被禁用""待改密"等状态时，直接用 Session 改测试库（等价于管理员操作）。
"""
from __future__ import annotations

import pytest
from sqlalchemy import func, select

from app.core.security import create_access_token, hash_password
from app.models.user import User

REGISTER_URL = "/api/v1/auth/register"
LOGIN_URL = "/api/v1/auth/login"
ME_URL = "/api/v1/auth/me"
LOGOUT_URL = "/api/v1/auth/logout"
PASSWORD_URL = "/api/v1/auth/me/password"
AVATAR_URL = "/api/v1/auth/me/avatar"

# 1x1 透明 PNG（真图片，魔数正确）
PNG_BYTES = bytes.fromhex(
    "89504e470d0a1a0a0000000d494844520000000100000001080600000"
    "01f15c4890000000d4944415478da63fcffff3f0300050001"
    "0d0a2db40000000049454e44ae426082"
)


def _register(client, username="zhangsan", email="zhangsan@stu.edu.cn", password="abc12345"):
    return client.post(
        REGISTER_URL,
        json={"username": username, "email": email, "password": password},
    )


def _login(client, account, password="abc12345"):
    return client.post(LOGIN_URL, json={"account": account, "password": password})


def _auth(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def _make_user(db_session, *, username="forced", must_change_password=True, status="ACTIVE"):
    """直接往测试库插入一个用户（用于构造禁用/待改密等特殊状态）。"""
    user = User(
        username=username,
        email=f"{username}@stu.edu.cn",
        password_hash=hash_password("abc12345"),
        nickname=username,
        status=status,
        must_change_password=must_change_password,
    )
    db_session.add(user)
    db_session.commit()
    db_session.refresh(user)
    return user


# --------------------------------------------------------------------------- 0. 用例隔离
def test_business_tables_are_empty_at_start(db_session):
    """证明"逐用例清理"生效：上个用例注册的账号不会留到下个用例。"""
    assert db_session.scalar(select(func.count()).select_from(User)) == 0


# --------------------------------------------------------------------------- 1. 注册
def test_register_success_returns_201_and_cannot_leak_password(client, db_session):
    response = _register(client)
    assert response.status_code == 201, response.text
    body = response.json()
    assert body["code"] == 0
    data = body["data"]
    assert data["username"] == "zhangsan"
    assert data["nickname"] == "zhangsan"
    assert data["role"] == "USER"
    assert data["status"] == "ACTIVE"
    assert data["must_change_password"] is False
    assert "password" not in data and "password_hash" not in data

    stored = db_session.scalar(select(User).where(User.username == "zhangsan"))
    assert stored is not None
    assert stored.password_hash.startswith("$2b$")
    assert stored.password_hash != "abc12345"


def test_register_duplicate_username_returns_409(client):
    _register(client)
    response = _register(client, email="other@stu.edu.cn")
    assert response.status_code == 409
    assert response.json()["code"] == 1005


def test_register_duplicate_email_returns_409(client):
    _register(client)
    response = _register(client, username="lisi", email="zhangsan@stu.edu.cn")
    assert response.status_code == 409


@pytest.mark.parametrize(
    "payload",
    [
        {"username": "ab", "email": "a@stu.edu.cn", "password": "abc12345"},  # 用户名太短
        {"username": "bad name", "email": "a@stu.edu.cn", "password": "abc12345"},  # 非法字符
        {"username": "okuser", "email": "not-an-email", "password": "abc12345"},  # 邮箱格式
        {"username": "okuser", "email": "a@stu.edu.cn", "password": "abcdefgh"},  # 缺数字
    ],
)
def test_register_invalid_payload_returns_422(client, payload):
    response = client.post(REGISTER_URL, json=payload)
    assert response.status_code == 422
    assert response.json()["code"] == 1006


# --------------------------------------------------------------------------- 2. 登录
def test_login_by_username_and_email(client):
    _register(client)
    by_username = _login(client, "zhangsan")
    assert by_username.status_code == 200
    data = by_username.json()["data"]
    assert data["token_type"] == "bearer"
    assert data["access_token"]
    assert data["user"]["username"] == "zhangsan"
    assert data["must_change_password"] is False

    by_email = _login(client, "ZHANGSAN@STU.EDU.CN")  # 邮箱大小写不敏感
    assert by_email.status_code == 200


def test_login_wrong_password_and_unknown_account_return_401(client):
    _register(client)
    assert _login(client, "zhangsan", "wrong1234").status_code == 401
    unknown = _login(client, "nobody")
    assert unknown.status_code == 401
    assert unknown.json()["code"] == 1001
    # 两种失败返回同样的提示，避免枚举账号
    assert unknown.json()["message"] == _login(client, "zhangsan", "wrong1234").json()["message"]


# --------------------------------------------------------------------------- 3. /auth/me
def test_me_requires_valid_token(client):
    assert client.get(ME_URL).status_code == 401
    assert client.get(ME_URL, headers=_auth("garbage")).status_code == 401

    _register(client)
    expired = create_access_token(1, expires_minutes=-1)
    assert client.get(ME_URL, headers=_auth(expired)).status_code == 401

    token = _login(client, "zhangsan").json()["data"]["access_token"]
    me = client.get(ME_URL, headers=_auth(token))
    assert me.status_code == 200
    assert me.json()["data"]["email"] == "zhangsan@stu.edu.cn"


def test_me_with_token_of_deleted_user_returns_401(client):
    token = create_access_token(9999)  # 库里不存在的用户
    assert client.get(ME_URL, headers=_auth(token)).status_code == 401


# --------------------------------------------------------------------------- 4. 修改资料
def test_update_profile_success(client):
    _register(client)
    token = _login(client, "zhangsan").json()["data"]["access_token"]
    response = client.put(
        ME_URL, headers=_auth(token), json={"nickname": "张三", "phone": "13800138000"}
    )
    assert response.status_code == 200
    data = response.json()["data"]
    assert data["nickname"] == "张三"
    assert data["phone"] == "13800138000"


def test_update_profile_email_conflict_returns_409(client):
    _register(client)
    _register(client, username="lisi", email="lisi@stu.edu.cn")
    token = _login(client, "lisi").json()["data"]["access_token"]
    response = client.put(ME_URL, headers=_auth(token), json={"email": "zhangsan@stu.edu.cn"})
    assert response.status_code == 409


def test_update_profile_empty_body_returns_422(client):
    _register(client)
    token = _login(client, "zhangsan").json()["data"]["access_token"]
    assert client.put(ME_URL, headers=_auth(token), json={}).status_code == 422


# --------------------------------------------------------------------------- 5. 修改密码
def test_change_password_flow(client):
    _register(client)
    token = _login(client, "zhangsan").json()["data"]["access_token"]

    wrong = client.put(
        PASSWORD_URL, headers=_auth(token), json={"old_password": "bad12345", "new_password": "xyz98765"}
    )
    assert wrong.status_code == 400

    same = client.put(
        PASSWORD_URL, headers=_auth(token), json={"old_password": "abc12345", "new_password": "abc12345"}
    )
    assert same.status_code == 400

    ok = client.put(
        PASSWORD_URL, headers=_auth(token), json={"old_password": "abc12345", "new_password": "xyz98765"}
    )
    assert ok.status_code == 200
    new_token = ok.json()["data"]["access_token"]
    assert client.get(ME_URL, headers=_auth(new_token)).status_code == 200

    assert _login(client, "zhangsan", "abc12345").status_code == 401  # 旧密码失效
    assert _login(client, "zhangsan", "xyz98765").status_code == 200  # 新密码可登录


# --------------------------------------------------------------------------- 6. 禁用用户
def test_disabled_user_cannot_login_and_old_token_is_rejected(client, db_session):
    _register(client)
    token = _login(client, "zhangsan").json()["data"]["access_token"]

    user = db_session.scalar(select(User).where(User.username == "zhangsan"))
    user.status = "DISABLED"
    db_session.commit()

    login = _login(client, "zhangsan")
    assert login.status_code == 403
    assert login.json()["code"] == 1002

    # 旧 token 立即失效（每次请求都会查库校验 status）
    blocked = client.get(ME_URL, headers=_auth(token))
    assert blocked.status_code == 403
    assert blocked.json()["message"] == "账号已被禁用"


# --------------------------------------------------------------------------- 7. 强制改密
def test_must_change_password_blocks_everything_except_whitelist(client, db_session):
    _make_user(db_session, username="forced")
    login = _login(client, "forced")
    assert login.status_code == 200
    assert login.json()["data"]["must_change_password"] is True
    token = login.json()["data"]["access_token"]

    # 白名单 3 个接口可用
    assert client.get(ME_URL, headers=_auth(token)).status_code == 200
    assert client.post(LOGOUT_URL, headers=_auth(token)).status_code == 200

    # 其余需登录接口一律 403 / 1002
    for method, url, kwargs in [
        ("put", ME_URL, {"json": {"nickname": "x"}}),
        ("post", AVATAR_URL, {"files": {"file": ("a.png", PNG_BYTES, "image/png")}}),
        ("get", "/api/v1/users/me/stats", {}),
    ]:
        response = getattr(client, method)(url, headers=_auth(token), **kwargs)
        assert response.status_code == 403, f"{method} {url} 应被拦截"
        assert response.json()["code"] == 1002
        assert response.json()["message"] == "请先修改初始密码"

    # 改密后恢复正常
    changed = client.put(
        PASSWORD_URL,
        headers=_auth(token),
        json={"old_password": "abc12345", "new_password": "newpass123"},
    )
    assert changed.status_code == 200
    new_token = changed.json()["data"]["access_token"]
    me = client.get(ME_URL, headers=_auth(new_token)).json()["data"]
    assert me["must_change_password"] is False
    assert client.put(ME_URL, headers=_auth(new_token), json={"nickname": "已改密"}).status_code == 200


def test_disabled_flag_wins_over_must_change_password(client, db_session):
    user = _make_user(db_session, username="both", must_change_password=True)
    user.status = "DISABLED"
    db_session.commit()
    token = create_access_token(user.id)

    response = client.get(ME_URL, headers=_auth(token))
    assert response.status_code == 403
    assert response.json()["message"] == "账号已被禁用"


# --------------------------------------------------------------------------- 8. 退出登录
def test_logout_returns_success_message(client):
    _register(client)
    token = _login(client, "zhangsan").json()["data"]["access_token"]
    response = client.post(LOGOUT_URL, headers=_auth(token))
    assert response.status_code == 200
    assert response.json()["data"]["message"] == "已退出登录"


# --------------------------------------------------------------------------- 9. 头像上传
def test_avatar_upload_success_and_file_is_served(client):
    _register(client)
    token = _login(client, "zhangsan").json()["data"]["access_token"]

    response = client.post(
        AVATAR_URL, headers=_auth(token), files={"file": ("me.png", PNG_BYTES, "image/png")}
    )
    assert response.status_code == 200, response.text
    avatar_url = response.json()["data"]["avatar_url"]
    assert avatar_url.startswith("/uploads/avatars/")

    served = client.get(avatar_url)
    assert served.status_code == 200
    assert served.content == PNG_BYTES

    me = client.get(ME_URL, headers=_auth(token)).json()["data"]
    assert me["avatar_url"] == avatar_url


def test_avatar_rejects_wrong_extension_and_fake_image(client):
    _register(client)
    token = _login(client, "zhangsan").json()["data"]["access_token"]

    bad_ext = client.post(
        AVATAR_URL, headers=_auth(token), files={"file": ("me.txt", PNG_BYTES, "text/plain")}
    )
    assert bad_ext.status_code == 400

    fake = client.post(
        AVATAR_URL,
        headers=_auth(token),
        files={"file": ("me.jpg", b"this is not an image", "image/jpeg")},
    )
    assert fake.status_code == 400


def test_avatar_rejects_oversized_file(client):
    _register(client)
    token = _login(client, "zhangsan").json()["data"]["access_token"]
    oversized = PNG_BYTES + b"\x00" * (2 * 1024 * 1024)
    response = client.post(
        AVATAR_URL, headers=_auth(token), files={"file": ("big.png", oversized, "image/png")}
    )
    assert response.status_code == 413
    assert response.json()["code"] == 1007


# --------------------------------------------------------------------------- 10. 未登录访问需登录接口
@pytest.mark.parametrize(
    "method,url",
    [
        ("get", ME_URL),
        ("put", ME_URL),
        ("put", PASSWORD_URL),
        ("post", AVATAR_URL),
        ("post", LOGOUT_URL),
        ("get", "/api/v1/users/me/stats"),
    ],
)
def test_login_required_endpoints_reject_anonymous(client, method, url):
    response = getattr(client, method)(url)
    assert response.status_code == 401
    assert response.json()["code"] == 1001
