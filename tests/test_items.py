"""阶段3 物品接口测试（docs/04 §5、docs/06 阶段3 验收标准 1~5）。

测试策略：能用接口造数据的走接口（发布/编辑/删除），需要特殊状态（PUBLISHED/REJECTED/
PROCESSING/RETURNED/CLOSED）的直接写库 —— 阶段3 还没有管理端审核接口，审核在阶段6。
"""
from __future__ import annotations

from datetime import datetime, timedelta

from app.core.security import hash_password
from app.models.item import Item
from app.models.user import User

ITEMS_URL = "/api/v1/items"
REGISTER_URL = "/api/v1/auth/register"
LOGIN_URL = "/api/v1/auth/login"

PASSWORD = "abc12345"
TITLE = "黑色小米充电宝"
DESCRIPTION = "10000mAh，背面有一道划痕，贴了一张蓝色贴纸"


# --------------------------------------------------------------------------- 工具
def _register_and_login(client, username="zhangsan", email="zhangsan@stu.edu.cn") -> dict[str, str]:
    client.post(REGISTER_URL, json={"username": username, "email": email, "password": PASSWORD})
    token = client.post(
        LOGIN_URL, json={"account": username, "password": PASSWORD}
    ).json()["data"]["access_token"]
    return {"Authorization": f"Bearer {token}"}


def _create_admin_and_login(client, db_session, username="admin1") -> dict[str, str]:
    db_session.add(
        User(
            username=username,
            email=f"{username}@stu.edu.cn",
            password_hash=hash_password(PASSWORD),
            nickname=username,
            role="ADMIN",
        )
    )
    db_session.commit()
    token = client.post(
        LOGIN_URL, json={"account": username, "password": PASSWORD}
    ).json()["data"]["access_token"]
    return {"Authorization": f"Bearer {token}"}


def _current_user_id(client, headers) -> int:
    return client.get("/api/v1/auth/me", headers=headers).json()["data"]["id"]


def _db_user(db_session, username="owner") -> User:
    user = User(
        username=username,
        email=f"{username}@stu.edu.cn",
        password_hash="x",
        nickname=username,
    )
    db_session.add(user)
    db_session.commit()
    db_session.refresh(user)
    return user


def _db_item(
    db_session,
    owner: User,
    *,
    status: str = "PUBLISHED",
    title: str = "黑色钱包",
    description: str = "黑色 pu 钱包，内有一张校园卡和少量现金",
    item_type: str = "LOST",
    category_id: int = 1,
    location: str = "图书馆三楼",
    event_time: datetime | None = None,
    created_at: datetime | None = None,
) -> Item:
    now = datetime(2026, 12, 20, 12, 0, 0)
    item = Item(
        item_type=item_type,
        title=title,
        description=description,
        category_id=category_id,
        user_id=owner.id,
        location=location,
        event_time=event_time or now,
        contact="微信 abc123",
        status=status,
        created_at=created_at or now,
        updated_at=created_at or now,
    )
    db_session.add(item)
    db_session.commit()
    db_session.refresh(item)
    return item


def _payload(**overrides) -> dict:
    data = {
        "item_type": "LOST",
        "title": TITLE,
        "description": DESCRIPTION,
        "category_id": 1,
        "location": "图书馆三楼自习区",
        "event_time": "2026-12-25T14:30:00",
        "contact": "微信 xiaoming_2026",
    }
    data.update(overrides)
    return data


def _create_item(client, headers, **overrides) -> dict:
    response = client.post(ITEMS_URL, json=_payload(**overrides), headers=headers)
    assert response.status_code == 201, response.text
    return response.json()["data"]


# --------------------------------------------------------------------------- 发布
def test_publish_requires_login(client):
    assert client.post(ITEMS_URL, json=_payload()).status_code == 401


def test_create_item_is_pending_and_hidden_from_public_list(client):
    headers = _register_and_login(client)
    created = _create_item(client, headers)
    assert created["status"] == "PENDING"
    assert created["category"]["name"] == "电子设备"
    assert created["image_count"] == 0

    public_list = client.get(ITEMS_URL).json()["data"]
    assert public_list["total"] == 0

    assert client.get(f"{ITEMS_URL}/{created['id']}").status_code == 404
    owner_view = client.get(f"{ITEMS_URL}/{created['id']}", headers=headers)
    assert owner_view.status_code == 200
    assert owner_view.json()["data"]["status"] == "PENDING"


def test_create_with_unknown_category_returns_400(client):
    headers = _register_and_login(client)
    response = client.post(ITEMS_URL, json=_payload(category_id=999), headers=headers)
    assert response.status_code == 400
    assert response.json()["code"] == 1000


def test_create_with_disabled_category_returns_400(client, db_session):
    from app.models.category import Category

    category = db_session.get(Category, 3)
    category.is_active = False
    db_session.commit()

    headers = _register_and_login(client)
    response = client.post(ITEMS_URL, json=_payload(category_id=3), headers=headers)
    assert response.status_code == 400


def test_create_missing_field_returns_422(client):
    headers = _register_and_login(client)
    payload = _payload()
    payload.pop("title")
    response = client.post(ITEMS_URL, json=payload, headers=headers)
    assert response.status_code == 422
    assert response.json()["code"] == 1006


def test_create_title_too_short_returns_422(client):
    headers = _register_and_login(client)
    assert client.post(ITEMS_URL, json=_payload(title="短"), headers=headers).status_code == 422


def test_create_invalid_item_type_returns_422(client):
    headers = _register_and_login(client)
    response = client.post(ITEMS_URL, json=_payload(item_type="OTHER"), headers=headers)
    assert response.status_code == 422


# --------------------------------------------------------------------------- 列表
def test_public_list_only_contains_public_statuses(client, db_session):
    owner = _db_user(db_session)
    for status in ("PUBLISHED", "PROCESSING", "PENDING", "REJECTED", "CLOSED", "RETURNED"):
        _db_item(db_session, owner, status=status)

    data = client.get(ITEMS_URL).json()["data"]
    assert data["total"] == 2  # PUBLISHED + PROCESSING
    assert {item["status"] for item in data["items"]} == {"PUBLISHED", "PROCESSING"}

    with_finished = client.get(ITEMS_URL, params={"include_finished": "true"}).json()["data"]
    assert with_finished["total"] == 3  # 增加 RETURNED；CLOSED 永不出现
    assert "CLOSED" not in {item["status"] for item in with_finished["items"]}


def test_public_list_pagination(client, db_session):
    owner = _db_user(db_session)
    base = datetime(2026, 12, 1, 8, 0, 0)
    for index in range(12):
        _db_item(db_session, owner, title=f"物品{index}", created_at=base + timedelta(hours=index))

    first = client.get(ITEMS_URL, params={"page": 1, "page_size": 5}).json()["data"]
    assert first["total"] == 12
    assert first["total_pages"] == 3
    assert len(first["items"]) == 5

    last = client.get(ITEMS_URL, params={"page": 3, "page_size": 5}).json()["data"]
    assert len(last["items"]) == 2


def test_public_list_keyword_and_filters(client, db_session):
    owner = _db_user(db_session)
    wallet = _db_item(
        db_session,
        owner,
        title="黑色钱包",
        description="黑色 pu 钱包，内有一张校园卡",
        category_id=1,
        location="图书馆三楼",
        event_time=datetime(2026, 12, 20, 9, 0, 0),
        created_at=datetime(2026, 12, 20, 10, 0, 0),
    )
    umbrella = _db_item(
        db_session,
        owner,
        title="蓝色雨伞",
        description="长柄雨伞，伞面上有一只小猫图案",
        item_type="FOUND",
        category_id=2,
        location="一食堂门口",
        event_time=datetime(2026, 12, 21, 9, 0, 0),
        created_at=datetime(2026, 12, 21, 10, 0, 0),
    )
    earphone = _db_item(
        db_session,
        owner,
        title="白色耳机",
        description="无线耳机，充电盒上贴了红色贴纸",
        category_id=1,
        location="图书馆二楼",
        event_time=datetime(2026, 12, 22, 9, 0, 0),
        created_at=datetime(2026, 12, 22, 10, 0, 0),
    )

    def ids(data):
        return [item["id"] for item in data["items"]]

    assert ids(client.get(ITEMS_URL, params={"keyword": "钱包"}).json()["data"]) == [wallet.id]
    assert ids(client.get(ITEMS_URL, params={"keyword": "贴纸"}).json()["data"]) == [earphone.id]
    assert ids(client.get(ITEMS_URL, params={"item_type": "FOUND"}).json()["data"]) == [umbrella.id]
    assert set(ids(client.get(ITEMS_URL, params={"category_id": 1}).json()["data"])) == {
        wallet.id,
        earphone.id,
    }
    assert set(ids(client.get(ITEMS_URL, params={"location": "图书馆"}).json()["data"])) == {
        wallet.id,
        earphone.id,
    }
    assert ids(
        client.get(ITEMS_URL, params={"start_time": "2026-12-21T00:00:00"}).json()["data"]
    ) == [earphone.id, umbrella.id]
    assert ids(
        client.get(ITEMS_URL, params={"end_time": "2026-12-21T23:59:59"}).json()["data"]
    ) == [umbrella.id, wallet.id]


def test_public_list_sort(client, db_session):
    owner = _db_user(db_session)
    first = _db_item(
        db_session,
        owner,
        title="A",
        event_time=datetime(2026, 12, 22, 9, 0, 0),
        created_at=datetime(2026, 12, 20, 9, 0, 0),
    )
    second = _db_item(
        db_session,
        owner,
        title="B",
        event_time=datetime(2026, 12, 20, 9, 0, 0),
        created_at=datetime(2026, 12, 21, 9, 0, 0),
    )
    third = _db_item(
        db_session,
        owner,
        title="C",
        event_time=datetime(2026, 12, 21, 9, 0, 0),
        created_at=datetime(2026, 12, 22, 9, 0, 0),
    )

    def ids(sort):
        data = client.get(ITEMS_URL, params={"sort": sort}).json()["data"]
        return [item["id"] for item in data["items"]]

    assert ids("latest") == [third.id, second.id, first.id]
    assert ids("oldest") == [first.id, second.id, third.id]
    assert ids("event_time") == [first.id, third.id, second.id]


# --------------------------------------------------------------------------- 详情
def test_detail_visibility(client, db_session):
    owner = _db_user(db_session, "owner")
    other_headers = _register_and_login(client, "other2", "other2@stu.edu.cn")

    public = _db_item(db_session, owner, status="PUBLISHED")
    returned = _db_item(db_session, owner, status="RETURNED")
    hidden = [
        _db_item(db_session, owner, status=status)
        for status in ("PENDING", "REJECTED", "CLOSED")
    ]

    assert client.get(f"{ITEMS_URL}/{public.id}").status_code == 200
    assert client.get(f"{ITEMS_URL}/{returned.id}").status_code == 200
    for item in hidden:
        assert client.get(f"{ITEMS_URL}/{item.id}").status_code == 404
        assert client.get(f"{ITEMS_URL}/{item.id}", headers=other_headers).status_code == 404


def test_detail_increments_view_count(client, db_session):
    owner = _db_user(db_session, "owner")
    item = _db_item(db_session, owner, status="PUBLISHED")

    first = client.get(f"{ITEMS_URL}/{item.id}").json()["data"]
    second = client.get(f"{ITEMS_URL}/{item.id}").json()["data"]
    assert first["view_count"] == 1
    assert second["view_count"] == 2


def test_detail_visible_to_owner_and_admin(client, db_session):
    owner = _db_user(db_session, "owner")
    pending = _db_item(db_session, owner, status="PENDING")

    owner_headers = _register_and_login(client, "owner_api", "owner_api@stu.edu.cn")
    # 把直接写库的物品转给接口注册的用户，才能用该用户 token 访问
    pending.user_id = _current_user_id(client, owner_headers)
    db_session.commit()
    assert client.get(f"{ITEMS_URL}/{pending.id}", headers=owner_headers).status_code == 200

    admin_headers = _create_admin_and_login(client, db_session)
    assert client.get(f"{ITEMS_URL}/{pending.id}", headers=admin_headers).status_code == 200


def test_detail_returns_contract_fields(client, db_session):
    owner = _db_user(db_session)
    item = _db_item(db_session, owner, status="PUBLISHED")
    data = client.get(f"{ITEMS_URL}/{item.id}").json()["data"]

    assert data["description"]
    assert data["contact"] == "微信 abc123"
    assert data["images"] == []
    assert data["cover_image"] is None
    assert data["is_favorited"] is False
    assert data["my_claim_status"] is None
    # 阶段4 起 match_hint 是派生对象（PUBLISHED 物品会实时计算；此用例没有候选，故 has_match=False）
    assert data["match_hint"] == {
        "has_match": False,
        "candidate_count": 0,
        "top_score": None,
    }
    assert data["publisher"]["nickname"] == "owner"
    assert set(data["category"]) == {"id", "name", "icon"}


def test_detail_missing_item_returns_404(client):
    response = client.get(f"{ITEMS_URL}/9999")
    assert response.status_code == 404
    assert response.json()["code"] == 1004


# --------------------------------------------------------------------------- 编辑
def test_update_pending_item_back_to_pending(client):
    headers = _register_and_login(client)
    created = _create_item(client, headers)

    response = client.put(
        f"{ITEMS_URL}/{created['id']}", json={"title": "黑色小米充电宝（已补充）"}, headers=headers
    )
    assert response.status_code == 200
    data = response.json()["data"]
    assert data["status"] == "PENDING"
    assert data["title"] == "黑色小米充电宝（已补充）"


def test_update_rejected_item_resubmits_and_clears_reason(client, db_session):
    owner = _db_user(db_session, "owner")
    item = _db_item(db_session, owner, status="REJECTED")
    item.reject_reason = "描述不清晰"
    db_session.commit()

    headers = _register_and_login(client, "owner_api", "owner_api@stu.edu.cn")
    item.user_id = _current_user_id(client, headers)
    db_session.commit()

    response = client.put(
        f"{ITEMS_URL}/{item.id}", json={"description": "重新补充后的详细描述，超过十个字"}, headers=headers
    )
    assert response.status_code == 200
    data = response.json()["data"]
    assert data["status"] == "PENDING"
    detail = client.get(f"{ITEMS_URL}/{item.id}", headers=headers).json()["data"]
    assert detail["reject_reason"] is None


def test_update_published_item_goes_back_to_pending(client, db_session):
    owner = _db_user(db_session, "owner")
    item = _db_item(db_session, owner, status="PUBLISHED")
    headers = _register_and_login(client, "owner_api", "owner_api@stu.edu.cn")
    item.user_id = _current_user_id(client, headers)
    db_session.commit()

    response = client.put(f"{ITEMS_URL}/{item.id}", json={"title": "新标题"}, headers=headers)
    assert response.status_code == 200
    assert response.json()["data"]["status"] == "PENDING"


def test_update_forbidden_statuses_return_400(client, db_session):
    owner = _db_user(db_session, "owner")
    headers = _register_and_login(client, "owner_api", "owner_api@stu.edu.cn")
    user_id = _current_user_id(client, headers)
    for status in ("PROCESSING", "RETURNED", "CLOSED"):
        item = _db_item(db_session, owner, status=status)
        item.user_id = user_id
        db_session.commit()
        response = client.put(f"{ITEMS_URL}/{item.id}", json={"title": "新标题"}, headers=headers)
        assert response.status_code == 400, status


def test_update_others_item_returns_403(client, db_session):
    owner = _db_user(db_session, "owner")
    item = _db_item(db_session, owner, status="PENDING")
    headers = _register_and_login(client, "intruder", "intruder@stu.edu.cn")
    response = client.put(f"{ITEMS_URL}/{item.id}", json={"title": "新标题"}, headers=headers)
    assert response.status_code == 403


def test_update_with_invalid_category_returns_400(client):
    headers = _register_and_login(client)
    created = _create_item(client, headers)
    response = client.put(
        f"{ITEMS_URL}/{created['id']}", json={"category_id": 999}, headers=headers
    )
    assert response.status_code == 400


def test_update_empty_payload_returns_422(client):
    headers = _register_and_login(client)
    created = _create_item(client, headers)
    assert client.put(f"{ITEMS_URL}/{created['id']}", json={}, headers=headers).status_code == 422


# --------------------------------------------------------------------------- 删除
def test_delete_pending_item(client):
    headers = _register_and_login(client)
    created = _create_item(client, headers)
    response = client.delete(f"{ITEMS_URL}/{created['id']}", headers=headers)
    assert response.status_code == 200
    assert client.get(f"{ITEMS_URL}/{created['id']}", headers=headers).status_code == 404


def test_delete_rejected_item(client, db_session):
    owner = _db_user(db_session, "owner")
    item = _db_item(db_session, owner, status="REJECTED")
    headers = _register_and_login(client, "owner_api", "owner_api@stu.edu.cn")
    item.user_id = _current_user_id(client, headers)
    db_session.commit()
    assert client.delete(f"{ITEMS_URL}/{item.id}", headers=headers).status_code == 200


def test_delete_public_item_returns_400(client, db_session):
    owner = _db_user(db_session, "owner")
    item = _db_item(db_session, owner, status="PUBLISHED")
    headers = _register_and_login(client, "owner_api", "owner_api@stu.edu.cn")
    item.user_id = _current_user_id(client, headers)
    db_session.commit()
    assert client.delete(f"{ITEMS_URL}/{item.id}", headers=headers).status_code == 400


def test_delete_others_item_returns_403(client, db_session):
    owner = _db_user(db_session, "owner")
    item = _db_item(db_session, owner, status="PENDING")
    headers = _register_and_login(client, "intruder", "intruder@stu.edu.cn")
    assert client.delete(f"{ITEMS_URL}/{item.id}", headers=headers).status_code == 403


def test_delete_missing_item_returns_404(client):
    headers = _register_and_login(client)
    assert client.delete(f"{ITEMS_URL}/9999", headers=headers).status_code == 404


# --------------------------------------------------------------------------- 我的发布 / 统计
def test_my_items_lists_all_statuses_of_current_user(client, db_session):
    assert client.get("/api/v1/me/items").status_code == 401

    headers = _register_and_login(client, "owner_api", "owner_api@stu.edu.cn")
    user_id = _current_user_id(client, headers)
    other = _db_user(db_session, "other")

    for status in ("PENDING", "PUBLISHED", "CLOSED"):
        placeholder = _db_user(db_session, f"placeholder_{status}")
        item = _db_item(db_session, placeholder, status=status)
        item.user_id = user_id
        db_session.commit()
    _db_item(db_session, other, status="PUBLISHED", title="别人的信息")

    data = client.get("/api/v1/me/items", headers=headers).json()["data"]
    assert data["total"] == 3
    assert {item["status"] for item in data["items"]} == {"PENDING", "PUBLISHED", "CLOSED"}

    only_pending = client.get(
        "/api/v1/me/items", params={"status": "PENDING"}, headers=headers
    ).json()["data"]
    assert only_pending["total"] == 1


def test_user_stats_reflect_items(client, db_session):
    headers = _register_and_login(client, "owner_api", "owner_api@stu.edu.cn")
    user_id = _current_user_id(client, headers)
    for status in ("PUBLISHED", "RETURNED"):
        placeholder = _db_user(db_session, f"placeholder_{status}")
        item = _db_item(db_session, placeholder, status=status)
        item.user_id = user_id
        db_session.commit()

    stats = client.get("/api/v1/users/me/stats", headers=headers).json()["data"]
    assert stats["published_count"] == 2
    assert stats["returned_count"] == 1
