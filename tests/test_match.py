"""阶段4 智能匹配测试（docs/01 FR-05、docs/06 阶段4 验收标准 9）。

验证三件事：
1. 相反类型的相似信息能得高分（≥60）且 reasons 含可读原因；
2. 只读：调用匹配前后物品状态、通知数量都不变（不落库、不发通知）；
3. 详情派生字段 ``match_hint`` 与匹配接口结果一致，同类型/非公开状态不参与匹配。
"""
from __future__ import annotations

from datetime import datetime

from sqlalchemy import text

from app.models.item import Item

ITEMS_URL = "/api/v1/items"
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


def _db_item(
    db_session,
    owner_id: int,
    *,
    item_type: str = "LOST",
    title: str = "黑色小米充电宝",
    description: str = "10000mAh 充电宝，背面有一道划痕，贴了蓝色贴纸",
    category_id: int = 1,
    location: str = "图书馆三楼自习区",
    event_time: datetime | None = None,
    status: str = "PUBLISHED",
) -> Item:
    moment = event_time or datetime(2026, 12, 20, 12, 0, 0)
    item = Item(
        item_type=item_type,
        title=title,
        description=description,
        category_id=category_id,
        user_id=owner_id,
        location=location,
        event_time=moment,
        contact="微信 abc123",
        status=status,
        created_at=datetime(2026, 12, 20, 12, 0, 0),
        updated_at=datetime(2026, 12, 20, 12, 0, 0),
    )
    db_session.add(item)
    db_session.commit()
    db_session.refresh(item)
    return item


def test_matches_find_similar_opposite_type(client, db_session):
    _, owner_id = _register(client, "owner")
    source = _db_item(db_session, owner_id, item_type="LOST")
    candidate = _db_item(
        db_session,
        owner_id,
        item_type="FOUND",
        title="小米充电宝",
        description="捡到一个充电宝，10000mAh，背面有划痕",
        event_time=datetime(2026, 12, 21, 12, 0, 0),
    )

    data = client.get(f"{ITEMS_URL}/{source.id}/matches").json()["data"]
    assert data["item_id"] == source.id
    assert data["threshold_met"] is True
    assert data["disclaimer"]
    assert len(data["candidates"]) == 1

    top = data["candidates"][0]
    assert top["item"]["id"] == candidate.id
    assert top["score"] >= 60
    reasons = " | ".join(top["reasons"])
    assert "分类相同" in reasons
    assert "标题共同关键词" in reasons
    assert "地点相同" in reasons
    assert "时间接近" in reasons


def test_match_hint_in_detail_matches_endpoint(client, db_session):
    _, owner_id = _register(client, "owner")
    source = _db_item(db_session, owner_id, item_type="LOST")
    _db_item(
        db_session,
        owner_id,
        item_type="FOUND",
        title="小米充电宝",
        description="捡到一个充电宝，10000mAh，背面有划痕",
        event_time=datetime(2026, 12, 21, 12, 0, 0),
    )

    matches = client.get(f"{ITEMS_URL}/{source.id}/matches").json()["data"]
    detail = client.get(f"{ITEMS_URL}/{source.id}").json()["data"]

    assert detail["match_hint"]["has_match"] is True
    assert detail["match_hint"]["candidate_count"] == 1
    assert detail["match_hint"]["top_score"] == matches["candidates"][0]["score"]


def test_same_type_and_non_public_items_are_not_candidates(client, db_session):
    _, owner_id = _register(client, "owner")
    source = _db_item(db_session, owner_id, item_type="LOST")
    _db_item(db_session, owner_id, item_type="LOST", title="小米充电宝（同类型）")
    _db_item(db_session, owner_id, item_type="FOUND", status="PENDING", title="小米充电宝（待审核）")
    _db_item(db_session, owner_id, item_type="FOUND", status="CLOSED", title="小米充电宝（已关闭）")
    _db_item(db_session, owner_id, item_type="FOUND", status="RETURNED", title="小米充电宝（已归还）")

    data = client.get(f"{ITEMS_URL}/{source.id}/matches").json()["data"]
    assert data["candidates"] == []
    assert data["threshold_met"] is False

    hint = client.get(f"{ITEMS_URL}/{source.id}").json()["data"]["match_hint"]
    assert hint == {"has_match": False, "candidate_count": 0, "top_score": None}


def test_match_is_read_only(client, db_session):
    _, owner_id = _register(client, "owner")
    source = _db_item(db_session, owner_id, item_type="LOST")
    _db_item(
        db_session,
        owner_id,
        item_type="FOUND",
        title="小米充电宝",
        event_time=datetime(2026, 12, 21, 12, 0, 0),
    )

    def _snapshots():
        db_session.expire_all()
        statuses = db_session.execute(
            text("SELECT id, status, updated_at FROM items ORDER BY id")
        ).all()
        notifications = db_session.execute(text("SELECT COUNT(*) FROM notifications")).scalar()
        claims = db_session.execute(text("SELECT COUNT(*) FROM claims")).scalar()
        return statuses, notifications, claims

    before = _snapshots()
    response = client.get(f"{ITEMS_URL}/{source.id}/matches")
    assert response.status_code == 200
    client.get(f"{ITEMS_URL}/{source.id}")  # 详情（浏览量 +1 是详情接口的既有行为）
    after = _snapshots()

    statuses_before = [(row.id, row.status) for row in before[0]]
    statuses_after = [(row.id, row.status) for row in after[0]]
    assert statuses_before == statuses_after  # 物品状态不变
    assert before[1] == after[1]  # 通知数量不变
    assert before[2] == after[2]  # 认领数量不变


def test_match_hint_on_processing_item(client, db_session):
    """PROCESSING 物品同样计算 ``match_hint``（处理中仍可能对上另一条信息）。"""
    _, owner_id = _register(client, "owner")
    source = _db_item(db_session, owner_id, item_type="LOST", status="PROCESSING")
    candidate = _db_item(
        db_session,
        owner_id,
        item_type="FOUND",
        title="小米充电宝",
        description="捡到一个充电宝，10000mAh，背面有划痕",
        event_time=datetime(2026, 12, 21, 12, 0, 0),
    )

    detail = client.get(f"{ITEMS_URL}/{source.id}").json()["data"]
    assert detail["status"] == "PROCESSING"
    assert detail["match_hint"]["has_match"] is True
    assert detail["match_hint"]["candidate_count"] == 1

    matches = client.get(f"{ITEMS_URL}/{source.id}/matches").json()["data"]
    assert matches["candidates"][0]["item"]["id"] == candidate.id
    assert detail["match_hint"]["top_score"] == matches["candidates"][0]["score"]


def test_matches_on_non_public_item_is_404(client, db_session):
    _, owner_id = _register(client, "owner")
    pending = _db_item(db_session, owner_id, status="PENDING")
    assert client.get(f"{ITEMS_URL}/{pending.id}/matches").status_code == 404
