"""阶段4 通知接口测试（docs/04 §7、docs/06 阶段4 验收标准 8）。

通知由认领流程产生（"同意/拒绝/撤回/关闭"都会写通知），本文件只验证
"未读数 / 单条已读 / 全部已读 / 列表筛选 / 越权"这几件事。
"""
from __future__ import annotations

from datetime import datetime

from sqlalchemy import text

from app.models.item import Item

ITEMS_URL = "/api/v1/items"
CLAIMS_URL = "/api/v1/claims"
NOTIFICATIONS_URL = "/api/v1/notifications"
REGISTER_URL = "/api/v1/auth/register"
LOGIN_URL = "/api/v1/auth/login"

PASSWORD = "abc12345"
MESSAGE = "这个钱包是我今天中午在图书馆三楼丢的，麻烦确认一下"
VERIFICATION = "钱包内有一张尾号 1234 的校园卡和两张电影票"


def _register(client, username: str) -> tuple[dict[str, str], int]:
    client.post(
        REGISTER_URL,
        json={"username": username, "email": f"{username}@stu.edu.cn", "password": PASSWORD},
    )
    token = client.post(
        LOGIN_URL, json={"account": username, "password": PASSWORD}
    ).json()["data"]["access_token"]
    headers = {"Authorization": f"Bearer {token}"}
    user_id = client.get("/api/v1/auth/me", headers=headers).json()["data"]["id"]
    return headers, user_id


def _db_item(db_session, owner_id: int) -> Item:
    now = datetime(2026, 12, 20, 12, 0, 0)
    item = Item(
        item_type="FOUND",
        title="黑色钱包",
        description="黑色 pu 钱包，内有一张校园卡和少量现金",
        category_id=1,
        user_id=owner_id,
        location="图书馆三楼",
        event_time=now,
        contact="微信 abc123",
        status="PUBLISHED",
        created_at=now,
        updated_at=now,
    )
    db_session.add(item)
    db_session.commit()
    db_session.refresh(item)
    return item


def _submit_claim(client, applicant_headers, item_id: int) -> dict:
    response = client.post(
        f"{ITEMS_URL}/{item_id}/claims",
        json={"message": MESSAGE, "verification_info": VERIFICATION},
        headers=applicant_headers,
    )
    assert response.status_code == 201, response.text
    return response.json()["data"]


def test_notifications_require_login(client):
    assert client.get(NOTIFICATIONS_URL).status_code == 401
    assert client.get(f"{NOTIFICATIONS_URL}/unread-count").status_code == 401
    assert client.post(f"{NOTIFICATIONS_URL}/read-all").status_code == 401


def test_notifications_empty_at_start(client):
    headers, _ = _register(client, "user1")
    data = client.get(NOTIFICATIONS_URL, headers=headers).json()["data"]
    assert data["total"] == 0
    assert data["items"] == []
    assert client.get(f"{NOTIFICATIONS_URL}/unread-count", headers=headers).json()["data"] == {
        "unread_count": 0
    }


def test_claim_creates_unread_notification_for_publisher(client, db_session):
    _, owner_id = _register(client, "owner")
    applicant_headers, _ = _register(client, "applicant")
    owner_headers, _ = _login_existing(client, "owner")
    item = _db_item(db_session, owner_id)
    _submit_claim(client, applicant_headers, item.id)

    unread = client.get(f"{NOTIFICATIONS_URL}/unread-count", headers=owner_headers).json()["data"]
    assert unread["unread_count"] == 1

    data = client.get(NOTIFICATIONS_URL, headers=owner_headers).json()["data"]
    assert data["total"] == 1
    row = data["items"][0]
    assert row["type"] == "CLAIM_RECEIVED"
    assert row["is_read"] is False
    assert row["related_item_id"] == item.id
    assert row["related_claim_id"] is not None

    only_unread = client.get(
        f"{NOTIFICATIONS_URL}?unread_only=true", headers=owner_headers
    ).json()["data"]
    assert only_unread["total"] == 1

    filtered = client.get(
        f"{NOTIFICATIONS_URL}?type=CLAIM_APPROVED", headers=owner_headers
    ).json()["data"]
    assert filtered["total"] == 0


def test_mark_single_notification_read(client, db_session):
    _, owner_id = _register(client, "owner")
    applicant_headers, _ = _register(client, "applicant")
    owner_headers, _ = _login_existing(client, "owner")
    item = _db_item(db_session, owner_id)
    _submit_claim(client, applicant_headers, item.id)

    notification_id = client.get(NOTIFICATIONS_URL, headers=owner_headers).json()["data"][
        "items"
    ][0]["id"]
    response = client.post(
        f"{NOTIFICATIONS_URL}/{notification_id}/read", headers=owner_headers
    )
    assert response.status_code == 200, response.text
    data = response.json()["data"]
    assert data["is_read"] is True
    assert data["read_at"] is not None

    unread = client.get(f"{NOTIFICATIONS_URL}/unread-count", headers=owner_headers).json()["data"]
    assert unread["unread_count"] == 0

    # 重复标记已读：不报错，read_at 不变
    again = client.post(
        f"{NOTIFICATIONS_URL}/{notification_id}/read", headers=owner_headers
    ).json()["data"]
    assert again["read_at"] == data["read_at"]


def test_mark_all_read(client, db_session):
    _, owner_id = _register(client, "owner")
    first_headers, _ = _register(client, "applicant1")
    second_headers, _ = _register(client, "applicant2")
    owner_headers, _ = _login_existing(client, "owner")
    item = _db_item(db_session, owner_id)
    _submit_claim(client, first_headers, item.id)
    _submit_claim(client, second_headers, item.id)

    assert client.get(f"{NOTIFICATIONS_URL}/unread-count", headers=owner_headers).json()["data"] == {
        "unread_count": 2
    }

    response = client.post(f"{NOTIFICATIONS_URL}/read-all", headers=owner_headers)
    assert response.status_code == 200
    assert response.json()["data"] == {"updated": 2}

    # 再次调用：没有未读，updated=0
    assert client.post(f"{NOTIFICATIONS_URL}/read-all", headers=owner_headers).json()["data"] == {
        "updated": 0
    }
    assert client.get(f"{NOTIFICATIONS_URL}/unread-count", headers=owner_headers).json()["data"] == {
        "unread_count": 0
    }


def test_cannot_mark_others_notification(client, db_session):
    _, owner_id = _register(client, "owner")
    applicant_headers, _ = _register(client, "applicant")
    other_headers, _ = _register(client, "other")
    item = _db_item(db_session, owner_id)
    _submit_claim(client, applicant_headers, item.id)

    notification_id = db_session.execute(
        text("SELECT id FROM notifications ORDER BY id LIMIT 1")
    ).scalar()
    response = client.post(f"{NOTIFICATIONS_URL}/{notification_id}/read", headers=other_headers)
    assert response.status_code == 404
    assert response.json()["code"] == 1004


def test_claim_approved_notification_type(client, db_session):
    owner_headers, owner_id = _register(client, "owner")
    applicant_headers, _ = _register(client, "applicant")
    item = _db_item(db_session, owner_id)
    claim = _submit_claim(client, applicant_headers, item.id)

    assert (
        client.post(f"{CLAIMS_URL}/{claim['id']}/approve", headers=owner_headers).status_code
        == 200
    )
    data = client.get(NOTIFICATIONS_URL, headers=applicant_headers).json()["data"]
    assert data["items"][0]["type"] == "CLAIM_APPROVED"


def _login_existing(client, username: str) -> tuple[dict[str, str], int]:
    token = client.post(
        LOGIN_URL, json={"account": username, "password": PASSWORD}
    ).json()["data"]["access_token"]
    headers = {"Authorization": f"Bearer {token}"}
    user_id = client.get("/api/v1/auth/me", headers=headers).json()["data"]["id"]
    return headers, user_id
