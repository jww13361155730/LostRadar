"""阶段4 首页接口测试（docs/04 §10、docs/01 FR-02）。"""
from __future__ import annotations

from datetime import datetime

from app.models.item import Item

HOME_URL = "/api/v1/home"
REGISTER_URL = "/api/v1/auth/register"
LOGIN_URL = "/api/v1/auth/login"

PASSWORD = "abc12345"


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


def _db_item(db_session, owner_id: int, *, status: str = "PUBLISHED", item_type: str = "LOST") -> Item:
    now = datetime(2026, 12, 20, 12, 0, 0)
    item = Item(
        item_type=item_type,
        title="黑色钱包",
        description="黑色 pu 钱包，内有一张校园卡和少量现金",
        category_id=1,
        user_id=owner_id,
        location="图书馆三楼",
        event_time=now,
        contact="微信 abc123",
        status=status,
        created_at=now,
        updated_at=now,
    )
    db_session.add(item)
    db_session.commit()
    db_session.refresh(item)
    return item


def test_home_overview_is_public_and_counts_items(client, db_session):
    _, owner_id = _register(client, "owner")
    _db_item(db_session, owner_id, item_type="LOST")
    _db_item(db_session, owner_id, item_type="FOUND")
    _db_item(db_session, owner_id, item_type="FOUND", status="RETURNED")
    _db_item(db_session, owner_id, item_type="FOUND", status="PENDING")  # 不计入统计

    response = client.get(f"{HOME_URL}/overview")
    assert response.status_code == 200, response.text
    data = response.json()["data"]

    assert data["stats"] == {"lost_count": 1, "found_count": 2, "returned_count": 1}
    assert len(data["categories"]) == 6
    assert data["categories"][0]["name"] == "电子设备"
    # 分类数量与公开列表口径一致：只计 PUBLISHED/PROCESSING（RETURNED 不计入）
    assert data["categories"][0]["item_count"] == 2
    # 最新发布只含 PUBLISHED/PROCESSING（PENDING、RETURNED 不进公开列表）
    assert len(data["latest_items"]) == 2
    assert "cover_image" in data["latest_items"][0]
    assert data["announcements"] == []  # 公告表阶段6 才有


def test_home_overview_latest_items_limit(client, db_session):
    _, owner_id = _register(client, "owner")
    for index in range(8):
        _db_item(db_session, owner_id)
    data = client.get(f"{HOME_URL}/overview").json()["data"]
    assert len(data["latest_items"]) == 6


def test_home_matches_requires_login(client):
    assert client.get(f"{HOME_URL}/matches").status_code == 401


def test_home_matches_based_on_my_items(client, db_session):
    headers, user_id = _register(client, "owner")
    mine = _db_item(db_session, user_id, item_type="LOST")
    _db_item(db_session, user_id, item_type="FOUND", status="PENDING")  # 我的待审核信息不参与
    _, other_id = _register(client, "other")
    _db_item(db_session, other_id, item_type="FOUND")

    data = client.get(f"{HOME_URL}/matches", headers=headers).json()["data"]
    assert data["disclaimer"]
    assert data["matches"]
    assert data["matches"][0]["source_item"]["id"] == mine.id
    assert data["matches"][0]["score"] > 0
    assert data["matches"][0]["candidate"]["id"] != mine.id


def test_home_matches_empty_without_published_items(client, db_session):
    headers, _ = _register(client, "owner")
    data = client.get(f"{HOME_URL}/matches", headers=headers).json()["data"]
    assert data["matches"] == []
