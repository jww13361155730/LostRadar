"""阶段4 收藏接口测试（docs/04 §5、docs/06 阶段4 验收标准 7）。"""
from __future__ import annotations

from datetime import datetime

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.models.item import Item
from app.models.user import User
from app.services import favorite_service

ITEMS_URL = "/api/v1/items"
ME_FAVORITES_URL = "/api/v1/me/favorites"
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


def _db_item(db_session, owner_id: int, *, status: str = "PUBLISHED") -> Item:
    now = datetime(2026, 12, 20, 12, 0, 0)
    item = Item(
        item_type="LOST",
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


def test_favorites_require_login(client, db_session):
    _, owner_id = _register(client, "owner")
    item = _db_item(db_session, owner_id)

    assert client.post(f"{ITEMS_URL}/{item.id}/favorite").status_code == 401
    assert client.delete(f"{ITEMS_URL}/{item.id}/favorite").status_code == 401
    assert client.get(ME_FAVORITES_URL).status_code == 401


def test_favorite_and_unfavorite_reflect_in_detail(client, db_session):
    _, owner_id = _register(client, "owner")
    user_headers, _ = _register(client, "user1")
    item = _db_item(db_session, owner_id)

    assert client.post(f"{ITEMS_URL}/{item.id}/favorite", headers=user_headers).status_code == 200
    detail = client.get(f"{ITEMS_URL}/{item.id}", headers=user_headers).json()["data"]
    assert detail["is_favorited"] is True

    assert (
        client.delete(f"{ITEMS_URL}/{item.id}/favorite", headers=user_headers).status_code == 200
    )
    detail = client.get(f"{ITEMS_URL}/{item.id}", headers=user_headers).json()["data"]
    assert detail["is_favorited"] is False

    # 未登录访问同一详情：不返回个性化收藏状态
    assert client.get(f"{ITEMS_URL}/{item.id}").json()["data"]["is_favorited"] is False


def test_duplicate_favorite_is_idempotent(client, db_session):
    _, owner_id = _register(client, "owner")
    user_headers, user_id = _register(client, "user1")
    item = _db_item(db_session, owner_id)

    assert client.post(f"{ITEMS_URL}/{item.id}/favorite", headers=user_headers).status_code == 200
    assert client.post(f"{ITEMS_URL}/{item.id}/favorite", headers=user_headers).status_code == 200

    db_session.expire_all()
    rows = db_session.execute(
        text("SELECT COUNT(*) FROM favorites WHERE user_id = :uid AND item_id = :iid"),
        {"uid": user_id, "iid": item.id},
    ).scalar()
    assert rows == 1


def test_remove_when_not_favorited_is_idempotent(client, db_session):
    _, owner_id = _register(client, "owner")
    user_headers, _ = _register(client, "user1")
    item = _db_item(db_session, owner_id)

    response = client.delete(f"{ITEMS_URL}/{item.id}/favorite", headers=user_headers)
    assert response.status_code == 200
    assert response.json()["code"] == 0


def test_cannot_favorite_non_public_item(client, db_session):
    _, owner_id = _register(client, "owner")
    user_headers, _ = _register(client, "user1")
    pending = _db_item(db_session, owner_id, status="PENDING")

    response = client.post(f"{ITEMS_URL}/{pending.id}/favorite", headers=user_headers)
    assert response.status_code == 404
    assert response.json()["code"] == 1004


def test_favorite_missing_item_returns_404(client):
    user_headers, _ = _register(client, "user1")
    response = client.post(f"{ITEMS_URL}/9999/favorite", headers=user_headers)
    assert response.status_code == 404


def test_my_favorites_list(client, db_session):
    _, owner_id = _register(client, "owner")
    user_headers, _ = _register(client, "user1")
    first = _db_item(db_session, owner_id)
    second = _db_item(db_session, owner_id)

    client.post(f"{ITEMS_URL}/{second.id}/favorite", headers=user_headers)
    client.post(f"{ITEMS_URL}/{first.id}/favorite", headers=user_headers)

    data = client.get(ME_FAVORITES_URL, headers=user_headers).json()["data"]
    assert data["total"] == 2
    assert [row["id"] for row in data["items"]] == [first.id, second.id]  # 后收藏的在前
    assert all(row["is_favorited"] is True for row in data["items"])


def test_closed_item_disappears_from_favorites(client, db_session):
    owner_headers, owner_id = _register(client, "owner")
    user_headers, _ = _register(client, "user1")
    item = _db_item(db_session, owner_id)
    client.post(f"{ITEMS_URL}/{item.id}/favorite", headers=user_headers)

    assert (
        client.post(f"{ITEMS_URL}/{item.id}/close", json={}, headers=owner_headers).status_code
        == 200
    )
    data = client.get(ME_FAVORITES_URL, headers=user_headers).json()["data"]
    assert data["total"] == 0


def test_item_list_marks_is_favorited(client, db_session):
    """公开列表带 token 时逐条标记 ``is_favorited``；游客访问一律 False。"""
    _, owner_id = _register(client, "owner")
    headers, _ = _register(client, "user1")
    favored = _db_item(db_session, owner_id)
    other = _db_item(db_session, owner_id)
    client.post(f"{ITEMS_URL}/{favored.id}/favorite", headers=headers)

    data = client.get(ITEMS_URL, headers=headers).json()["data"]
    flags = {row["id"]: row["is_favorited"] for row in data["items"]}
    assert flags == {favored.id: True, other.id: False}

    guest = client.get(ITEMS_URL).json()["data"]
    assert all(row["is_favorited"] is False for row in guest["items"])


# --------------------------------------------------------------------------- C5：只对唯一约束幂等
def _favorite_count(db_session, user_id: int, item_id: int) -> int:
    db_session.expire_all()
    return int(
        db_session.execute(
            text("SELECT COUNT(*) FROM favorites WHERE user_id = :uid AND item_id = :iid"),
            {"uid": user_id, "iid": item_id},
        ).scalar()
        or 0
    )


def test_unique_violation_is_still_idempotent(client, db_session, monkeypatch):
    """C5：预检查与插入之间的并发窗口里撞到唯一约束 → 仍然幂等成功，且只留 1 行。

    用"让预检查失效"的方式确定性复现该窗口（真实插入仍会撞上数据库唯一约束）。
    """
    _, owner_id = _register(client, "owner")
    headers, user_id = _register(client, "user1")
    item = _db_item(db_session, owner_id)
    assert client.post(f"{ITEMS_URL}/{item.id}/favorite", headers=headers).status_code == 200

    user = db_session.get(User, user_id)
    assert user is not None

    # 只影响"存在性预检查"这一次查询；真正的 INSERT 仍会触发唯一约束
    monkeypatch.setattr(Session, "scalar", lambda self, *args, **kwargs: None)
    favorite_service.add_favorite(db_session, user, item.id)  # 不应抛异常

    assert _favorite_count(db_session, user_id, item.id) == 1


def test_non_unique_integrity_error_is_not_swallowed(client, db_session):
    """C5：非唯一约束的完整性错误（这里用触发器模拟外键类错误）必须抛出去，不能被吞掉。"""
    _, owner_id = _register(client, "owner")
    headers, user_id = _register(client, "user1")
    item = _db_item(db_session, owner_id)

    db_session.execute(
        text(
            "CREATE TRIGGER trg_favorites_integrity_probe BEFORE INSERT ON favorites "
            "BEGIN SELECT RAISE(ABORT, 'FOREIGN KEY constraint failed (probe)'); END"
        )
    )
    db_session.commit()
    try:
        response = client.post(f"{ITEMS_URL}/{item.id}/favorite", headers=headers)
    finally:
        db_session.execute(text("DROP TRIGGER trg_favorites_integrity_probe"))
        db_session.commit()

    # 全局处理器把未被吞掉的 IntegrityError 映射为 409/1005（详细原因只进日志）
    assert response.status_code == 409
    assert response.json()["code"] == 1005
    assert _favorite_count(db_session, user_id, item.id) == 0
