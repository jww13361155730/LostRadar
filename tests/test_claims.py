"""阶段4 认领接口测试（docs/04 §6、docs/06 阶段4 验收标准 1~6、10~15）。

覆盖点：
- 提交（未登录 / 认领自己的 / 非 PUBLISHED / 重复进行中 / 成功 + 通知）
- 验证信息可见性（本人、发布者可见；第三方 404；管理员可见记录但字段为空）
- 同意（物品 PROCESSING、其他 PENDING 联动拒绝、时间字段、二次同意 409、非发布者 403）
- 拒绝（必填原因、时间字段）、撤回（只写 terminal_at）、再次申请（新建记录）
- 确认归还（物品 RETURNED、认领仍 APPROVED 且 terminal_at 为空）
- 关闭：PUBLISHED（联动拒绝）/ PROCESSING（认领 CANCELLED、保留 handled_at）
- 8 条数据不变式 + 时间断言 T1~T3
- 数据不一致 → 500 且物品/认领/通知均不变
- 删除有认领记录的物品 → 400
"""
from __future__ import annotations

import sqlite3
import threading
from datetime import datetime

import pytest
from sqlalchemy import text
from sqlalchemy.orm import sessionmaker

from app.core.exceptions import BusinessError, ConflictError
from app.database.session import SessionLocal, build_engine, engine, get_db
from app.models.claim import Claim
from app.models.item import Item
from app.models.user import User
from app.schemas.claim import ClaimCreateRequest, ItemCloseResponse
from app.services import claim_service, notification_service

ITEMS_URL = "/api/v1/items"
CLAIMS_URL = "/api/v1/claims"
ME_CLAIMS_URL = "/api/v1/me/claims"
REGISTER_URL = "/api/v1/auth/register"
LOGIN_URL = "/api/v1/auth/login"

PASSWORD = "abc12345"
MESSAGE = "这个充电宝是我上周五在图书馆三楼丢的，麻烦确认一下"
VERIFICATION = "背面左下角有一道 2cm 划痕，贴了蓝色柯南贴纸"


# --------------------------------------------------------------------------- 工具
def _register(client, username: str) -> tuple[dict[str, str], int]:
    """注册并登录，返回（请求头, 用户 id）。"""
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


def _register_admin(client, db_session, username: str = "admin1") -> tuple[dict[str, str], int]:
    from app.core.security import hash_password

    admin = User(
        username=username,
        email=f"{username}@stu.edu.cn",
        password_hash=hash_password(PASSWORD),
        nickname=username,
        role="ADMIN",
    )
    db_session.add(admin)
    db_session.commit()
    db_session.refresh(admin)
    token = client.post(
        LOGIN_URL, json={"account": username, "password": PASSWORD}
    ).json()["data"]["access_token"]
    return {"Authorization": f"Bearer {token}"}, admin.id


def _db_item(
    db_session,
    owner_id: int,
    *,
    status: str = "PUBLISHED",
    item_type: str = "FOUND",
    title: str = "黑色小米充电宝",
) -> Item:
    now = datetime(2026, 12, 20, 12, 0, 0)
    item = Item(
        item_type=item_type,
        title=title,
        description="10000mAh，背面有一道划痕，贴了一张蓝色贴纸",
        category_id=1,
        user_id=owner_id,
        location="图书馆三楼自习区",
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


def _create_claim(client, headers, item_id: int) -> dict:
    response = client.post(
        f"{ITEMS_URL}/{item_id}/claims",
        json={"message": MESSAGE, "verification_info": VERIFICATION},
        headers=headers,
    )
    assert response.status_code == 201, response.text
    return response.json()["data"]


def _notifications(db_session, user_id: int) -> list:
    """直接查表（客户端接口只返回自己的通知，测试需要按接收者断言）。"""
    db_session.expire_all()
    return list(
        db_session.execute(
            text(
                "SELECT type, title, related_item_id, related_claim_id, is_read "
                "FROM notifications WHERE user_id = :uid ORDER BY id"
            ),
            {"uid": user_id},
        ).all()
    )


def _claim_row(db_session, claim_id: int):
    db_session.expire_all()
    return db_session.execute(
        text(
            "SELECT status, reject_reason, handled_at, terminal_at "
            "FROM claims WHERE id = :cid"
        ),
        {"cid": claim_id},
    ).first()


def _item_row(db_session, item_id: int):
    db_session.expire_all()
    return db_session.execute(
        text("SELECT status, returned_at, reject_reason FROM items WHERE id = :iid"),
        {"iid": item_id},
    ).first()


def _assert_invariants(db_session) -> None:
    """断言 8 条数据不变式 + 时间字段 T1~T3（docs/01 §5.4、docs/09 §2.7）。"""
    db_session.expire_all()
    claims = db_session.execute(
        text("SELECT id, item_id, status, handled_at, terminal_at FROM claims")
    ).all()
    items = {
        row[0]: row[1]
        for row in db_session.execute(text("SELECT id, status FROM items")).all()
    }
    by_item: dict[int, list] = {}
    for claim in claims:
        by_item.setdefault(claim.item_id, []).append(claim)

        # 不变式 1 / 2 / 6
        item_status = items[claim.item_id]
        if claim.status == "APPROVED":
            assert item_status in ("PROCESSING", "RETURNED"), claim
        elif claim.status == "CANCELLED":
            assert item_status == "CLOSED", claim
        elif claim.status == "PENDING":
            assert item_status == "PUBLISHED", claim

        # T1 / T2 / T3
        if claim.status in ("PENDING", "WITHDRAWN"):
            assert claim.handled_at is None, claim
        else:
            assert claim.handled_at is not None, claim
        if claim.status in ("PENDING", "APPROVED"):
            assert claim.terminal_at is None, claim
        else:
            assert claim.terminal_at is not None, claim
        if claim.status in ("REJECTED", "CANCELLED"):
            assert claim.terminal_at >= claim.handled_at, claim

    for item_id, item_status in items.items():
        group = by_item.get(item_id, [])
        approved = [c for c in group if c.status == "APPROVED"]
        cancelled = [c for c in group if c.status == "CANCELLED"]
        pending = [c for c in group if c.status == "PENDING"]

        # 不变式 8：任何物品最多 1 条 APPROVED
        assert len(approved) <= 1, group
        if item_status == "CLOSED":  # 不变式 3
            assert not pending and not approved and len(cancelled) <= 1, group
        if item_status in ("PROCESSING", "RETURNED"):  # 不变式 4 / 5
            assert len(approved) == 1 and not cancelled, group
        if item_status in ("PENDING", "REJECTED"):  # 不变式 7
            assert not pending and not approved, group


# --------------------------------------------------------------------------- 提交认领
def test_claim_requires_login(client, db_session):
    owner_headers, owner_id = _register(client, "owner")
    item = _db_item(db_session, owner_id)
    response = client.post(
        f"{ITEMS_URL}/{item.id}/claims",
        json={"message": MESSAGE, "verification_info": VERIFICATION},
    )
    assert response.status_code == 401
    assert response.json()["code"] == 1001


def test_cannot_claim_own_item(client, db_session):
    headers, user_id = _register(client, "owner")
    item = _db_item(db_session, user_id)
    response = client.post(
        f"{ITEMS_URL}/{item.id}/claims",
        json={"message": MESSAGE, "verification_info": VERIFICATION},
        headers=headers,
    )
    assert response.status_code == 400
    assert response.json()["code"] == 1000


def test_claim_requires_published_item(client, db_session):
    owner_headers, owner_id = _register(client, "owner")
    applicant_headers, _ = _register(client, "applicant")
    item = _db_item(db_session, owner_id, status="PENDING")

    response = client.post(
        f"{ITEMS_URL}/{item.id}/claims",
        json={"message": MESSAGE, "verification_info": VERIFICATION},
        headers=applicant_headers,
    )
    assert response.status_code == 400
    assert _item_row(db_session, item.id).status == "PENDING"


def test_claim_validation_message_too_short(client, db_session):
    _, owner_id = _register(client, "owner")
    applicant_headers, _ = _register(client, "applicant")
    item = _db_item(db_session, owner_id)

    response = client.post(
        f"{ITEMS_URL}/{item.id}/claims",
        json={"message": "太短", "verification_info": VERIFICATION},
        headers=applicant_headers,
    )
    assert response.status_code == 422
    assert response.json()["code"] == 1006


def test_duplicate_active_claim_conflict(client, db_session):
    _, owner_id = _register(client, "owner")
    applicant_headers, _ = _register(client, "applicant")
    item = _db_item(db_session, owner_id)

    _create_claim(client, applicant_headers, item.id)
    response = client.post(
        f"{ITEMS_URL}/{item.id}/claims",
        json={"message": MESSAGE, "verification_info": VERIFICATION},
        headers=applicant_headers,
    )
    assert response.status_code == 409
    assert response.json()["code"] == 1005


def test_submit_claim_success_and_notify_publisher(client, db_session):
    _, owner_id = _register(client, "owner")
    applicant_headers, applicant_id = _register(client, "applicant")
    item = _db_item(db_session, owner_id)

    data = _create_claim(client, applicant_headers, item.id)

    assert data["status"] == "PENDING"
    assert data["handled_at"] is None and data["terminal_at"] is None
    assert data["verification_info"] == VERIFICATION
    assert data["item"]["id"] == item.id
    assert data["applicant"]["id"] == applicant_id
    assert _item_row(db_session, item.id).status == "PUBLISHED"  # 物品状态不变

    rows = _notifications(db_session, owner_id)
    assert len(rows) == 1
    assert rows[0].type == "CLAIM_RECEIVED"
    assert rows[0].related_item_id == item.id
    assert rows[0].related_claim_id == data["id"]
    assert not rows[0].is_read  # SQLite 用 0/1 存布尔


# --------------------------------------------------------------------------- 验证信息可见性
def test_verification_info_visibility(client, db_session):
    _, owner_id = _register(client, "owner")
    applicant_headers, _ = _register(client, "applicant")
    third_headers, _ = _register(client, "third")
    admin_headers, _ = _register_admin(client, db_session)
    item = _db_item(db_session, owner_id)
    claim = _create_claim(client, applicant_headers, item.id)
    owner_headers, _ = _login_existing(client, "owner")

    # 申请人本人可见
    own = client.get(f"{CLAIMS_URL}/{claim['id']}", headers=applicant_headers).json()["data"]
    assert own["verification_info"] == VERIFICATION
    # 发布者可见
    received = client.get(f"{ME_CLAIMS_URL}/received", headers=owner_headers).json()["data"]
    assert received["items"][0]["verification_info"] == VERIFICATION
    # 第三方看不到该申请（404，不泄露存在性）
    assert client.get(f"{CLAIMS_URL}/{claim['id']}", headers=third_headers).status_code == 404
    # 管理员能看记录，但 verification_info 必须被置空
    admin_view = client.get(f"{CLAIMS_URL}/{claim['id']}", headers=admin_headers).json()["data"]
    assert admin_view["verification_info"] is None


def _login_existing(client, username: str) -> tuple[dict[str, str], int]:
    token = client.post(
        LOGIN_URL, json={"account": username, "password": PASSWORD}
    ).json()["data"]["access_token"]
    headers = {"Authorization": f"Bearer {token}"}
    user_id = client.get("/api/v1/auth/me", headers=headers).json()["data"]["id"]
    return headers, user_id


# --------------------------------------------------------------------------- 同意
def test_approve_flow(client, db_session):
    owner_headers, owner_id = _register(client, "owner")
    first_headers, first_id = _register(client, "applicant1")
    second_headers, second_id = _register(client, "applicant2")
    item = _db_item(db_session, owner_id)
    first_claim = _create_claim(client, first_headers, item.id)
    second_claim = _create_claim(client, second_headers, item.id)

    response = client.post(
        f"{CLAIMS_URL}/{first_claim['id']}/approve", headers=owner_headers
    )
    assert response.status_code == 200, response.text
    data = response.json()["data"]
    assert data["status"] == "APPROVED"
    assert data["handled_at"] is not None
    assert data["terminal_at"] is None  # APPROVED 不是终态

    # 物品 → PROCESSING
    assert _item_row(db_session, item.id).status == "PROCESSING"

    # 其他 PENDING 申请被联动拒绝，且 handled_at == terminal_at
    other = _claim_row(db_session, second_claim["id"])
    assert other.status == "REJECTED"
    assert other.reject_reason == "该物品已同意其他认领申请"
    assert other.handled_at is not None
    assert other.handled_at == other.terminal_at

    # 通知：通过的人收到 CLAIM_APPROVED，被联动拒绝的人收到 CLAIM_REJECTED
    first_notifications = [row.type for row in _notifications(db_session, first_id)]
    second_notifications = [row.type for row in _notifications(db_session, second_id)]
    assert "CLAIM_APPROVED" in first_notifications
    assert "CLAIM_REJECTED" in second_notifications

    _assert_invariants(db_session)


def test_approve_twice_conflict(client, db_session):
    owner_headers, owner_id = _register(client, "owner")
    applicant_headers, _ = _register(client, "applicant")
    item = _db_item(db_session, owner_id)
    claim = _create_claim(client, applicant_headers, item.id)

    assert (
        client.post(f"{CLAIMS_URL}/{claim['id']}/approve", headers=owner_headers).status_code
        == 200
    )
    second = client.post(f"{CLAIMS_URL}/{claim['id']}/approve", headers=owner_headers)
    assert second.status_code == 409
    assert second.json()["code"] == 1005


def test_approve_by_non_owner_forbidden(client, db_session):
    _, owner_id = _register(client, "owner")
    applicant_headers, _ = _register(client, "applicant")
    other_headers, _ = _register(client, "other")
    item = _db_item(db_session, owner_id)
    claim = _create_claim(client, applicant_headers, item.id)

    response = client.post(f"{CLAIMS_URL}/{claim['id']}/approve", headers=other_headers)
    assert response.status_code == 403
    assert response.json()["code"] == 1002


# --------------------------------------------------------------------------- 拒绝 / 撤回
def test_reject_requires_reason_and_writes_times(client, db_session):
    owner_headers, owner_id = _register(client, "owner")
    applicant_headers, applicant_id = _register(client, "applicant")
    item = _db_item(db_session, owner_id)
    claim = _create_claim(client, applicant_headers, item.id)

    missing = client.post(f"{CLAIMS_URL}/{claim['id']}/reject", json={}, headers=owner_headers)
    assert missing.status_code == 422

    response = client.post(
        f"{CLAIMS_URL}/{claim['id']}/reject",
        json={"reason": "描述的特征不符"},
        headers=owner_headers,
    )
    assert response.status_code == 200, response.text
    data = response.json()["data"]
    assert data["status"] == "REJECTED"
    assert data["reject_reason"] == "描述的特征不符"
    assert data["handled_at"] is not None
    assert data["handled_at"] == data["terminal_at"]

    assert "CLAIM_REJECTED" in [row.type for row in _notifications(db_session, applicant_id)]
    assert _item_row(db_session, item.id).status == "PUBLISHED"  # 物品不变
    _assert_invariants(db_session)


def test_withdraw_and_reapply(client, db_session):
    owner_headers, owner_id = _register(client, "owner")
    applicant_headers, applicant_id = _register(client, "applicant")
    item = _db_item(db_session, owner_id)
    claim = _create_claim(client, applicant_headers, item.id)

    response = client.post(f"{CLAIMS_URL}/{claim['id']}/withdraw", headers=applicant_headers)
    assert response.status_code == 200, response.text
    data = response.json()["data"]
    assert data["status"] == "WITHDRAWN"
    assert data["handled_at"] is None  # 发布者没处理过
    assert data["terminal_at"] is not None

    assert "CLAIM_WITHDRAWN" in [row.type for row in _notifications(db_session, owner_id)]

    # 撤回后允许再次申请：新建一条，旧记录保留
    again = _create_claim(client, applicant_headers, item.id)
    assert again["id"] != claim["id"]
    assert again["status"] == "PENDING"
    assert again["handled_at"] is None and again["terminal_at"] is None
    assert _claim_row(db_session, claim["id"]).status == "WITHDRAWN"
    _assert_invariants(db_session)


# --------------------------------------------------------------------------- 确认归还
def test_complete_flow(client, db_session):
    owner_headers, owner_id = _register(client, "owner")
    applicant_headers, applicant_id = _register(client, "applicant")
    item = _db_item(db_session, owner_id)
    claim = _create_claim(client, applicant_headers, item.id)
    approved = client.post(
        f"{CLAIMS_URL}/{claim['id']}/approve", headers=owner_headers
    ).json()["data"]

    response = client.post(f"{CLAIMS_URL}/{claim['id']}/complete", headers=owner_headers)
    assert response.status_code == 200, response.text
    data = response.json()["data"]
    assert data["status"] == "APPROVED"  # 认领保持 APPROVED
    assert data["handled_at"] == approved["handled_at"]  # 保留原同意时间
    assert data["terminal_at"] is None

    item_row = _item_row(db_session, item.id)
    assert item_row.status == "RETURNED"
    assert item_row.returned_at is not None
    assert "ITEM_STATUS_CHANGED" in [row.type for row in _notifications(db_session, applicant_id)]
    _assert_invariants(db_session)


def test_complete_without_approval_returns_400(client, db_session):
    owner_headers, owner_id = _register(client, "owner")
    applicant_headers, _ = _register(client, "applicant")
    item = _db_item(db_session, owner_id)
    claim = _create_claim(client, applicant_headers, item.id)

    response = client.post(f"{CLAIMS_URL}/{claim['id']}/complete", headers=owner_headers)
    assert response.status_code == 400
    assert response.json()["code"] == 1000


# --------------------------------------------------------------------------- 关闭信息
def test_close_published_item_rejects_pending_claims(client, db_session):
    owner_headers, owner_id = _register(client, "owner")
    first_headers, first_id = _register(client, "applicant1")
    second_headers, second_id = _register(client, "applicant2")
    item = _db_item(db_session, owner_id)
    first_claim = _create_claim(client, first_headers, item.id)
    second_claim = _create_claim(client, second_headers, item.id)

    response = client.post(f"{ITEMS_URL}/{item.id}/close", json={}, headers=owner_headers)
    assert response.status_code == 200, response.text
    data = response.json()["data"]
    assert data["status"] == "CLOSED"
    assert data["cancelled_claim_id"] is None
    assert data["rejected_claim_count"] == 2

    for claim_id in (first_claim["id"], second_claim["id"]):
        row = _claim_row(db_session, claim_id)
        assert row.status == "REJECTED"
        assert row.handled_at is not None and row.handled_at == row.terminal_at

    for user_id in (first_id, second_id):
        assert "CLAIM_REJECTED" in [row.type for row in _notifications(db_session, user_id)]
    _assert_invariants(db_session)


def test_close_processing_item_cancels_approved_claim(client, db_session):
    owner_headers, owner_id = _register(client, "owner")
    applicant_headers, applicant_id = _register(client, "applicant")
    item = _db_item(db_session, owner_id)
    claim = _create_claim(client, applicant_headers, item.id)
    approved = client.post(
        f"{CLAIMS_URL}/{claim['id']}/approve", headers=owner_headers
    ).json()["data"]

    response = client.post(
        f"{ITEMS_URL}/{item.id}/close",
        json={"reason": "已线下归还，关闭信息"},
        headers=owner_headers,
    )
    assert response.status_code == 200, response.text
    data = response.json()["data"]
    assert data["status"] == "CLOSED"
    assert data["cancelled_claim_id"] == claim["id"]
    assert data["rejected_claim_count"] == 0

    row = _claim_row(db_session, claim["id"])
    assert row.status == "CANCELLED"
    assert row.reject_reason == "发布者关闭信息（未完成交接）"
    assert row.terminal_at is not None

    detail = client.get(f"{CLAIMS_URL}/{claim['id']}", headers=owner_headers).json()["data"]
    assert detail["handled_at"] == approved["handled_at"]  # 未被覆盖
    assert detail["terminal_at"] is not None

    assert "CLAIM_CANCELLED" in [row.type for row in _notifications(db_session, applicant_id)]
    assert _item_row(db_session, item.id).status == "CLOSED"

    # 关闭后无法再确认归还；也删除不了（有认领记录）
    assert (
        client.post(f"{CLAIMS_URL}/{claim['id']}/complete", headers=owner_headers).status_code
        == 400
    )
    assert client.delete(f"{ITEMS_URL}/{item.id}", headers=owner_headers).status_code == 400
    _assert_invariants(db_session)


def test_close_by_non_owner_forbidden(client, db_session):
    _, owner_id = _register(client, "owner")
    other_headers, _ = _register(client, "other")
    item = _db_item(db_session, owner_id)

    response = client.post(f"{ITEMS_URL}/{item.id}/close", json={}, headers=other_headers)
    assert response.status_code == 403
    assert _item_row(db_session, item.id).status == "PUBLISHED"


def test_close_already_closed_conflict(client, db_session):
    owner_headers, owner_id = _register(client, "owner")
    item = _db_item(db_session, owner_id)
    assert (
        client.post(f"{ITEMS_URL}/{item.id}/close", json={}, headers=owner_headers).status_code
        == 200
    )
    again = client.post(f"{ITEMS_URL}/{item.id}/close", json={}, headers=owner_headers)
    assert again.status_code == 409
    assert again.json()["code"] == 1005


# --------------------------------------------------------------------------- 数据不一致
def test_close_rolls_back_on_missing_approved_claim(client, db_session):
    """① PROCESSING 物品的 APPROVED 认领被删掉（模拟数据损坏）→ 500，什么都不变。"""
    owner_headers, owner_id = _register(client, "owner")
    applicant_headers, _ = _register(client, "applicant")
    item = _db_item(db_session, owner_id)
    claim = _create_claim(client, applicant_headers, item.id)
    client.post(f"{CLAIMS_URL}/{claim['id']}/approve", headers=owner_headers)

    db_session.execute(text("DELETE FROM claims WHERE id = :cid"), {"cid": claim["id"]})
    db_session.commit()
    notifications_before = db_session.execute(
        text("SELECT COUNT(*) FROM notifications")
    ).scalar()

    response = client.post(f"{ITEMS_URL}/{item.id}/close", json={}, headers=owner_headers)
    assert response.status_code == 500
    assert response.json()["code"] == 2000

    assert _item_row(db_session, item.id).status == "PROCESSING"
    notifications_after = db_session.execute(
        text("SELECT COUNT(*) FROM notifications")
    ).scalar()
    assert notifications_after == notifications_before


def test_close_rolls_back_on_unexpected_approved_claim(client, db_session):
    """② PUBLISHED 物品上直接插一条 APPROVED 认领 → 500，物品与通知均不变。"""
    owner_headers, owner_id = _register(client, "owner")
    applicant_headers, applicant_id = _register(client, "applicant")
    item = _db_item(db_session, owner_id)
    db_session.add(
        Claim(
            item_id=item.id,
            applicant_id=applicant_id,
            message=MESSAGE,
            verification_info=VERIFICATION,
            status="APPROVED",
            handled_at=datetime.now(),
            created_at=datetime.now(),
            updated_at=datetime.now(),
        )
    )
    db_session.commit()
    notifications_before = db_session.execute(
        text("SELECT COUNT(*) FROM notifications")
    ).scalar()

    response = client.post(f"{ITEMS_URL}/{item.id}/close", json={}, headers=owner_headers)
    assert response.status_code == 500
    assert response.json()["code"] == 2000
    assert _item_row(db_session, item.id).status == "PUBLISHED"
    notifications_after = db_session.execute(
        text("SELECT COUNT(*) FROM notifications")
    ).scalar()
    assert notifications_after == notifications_before


def test_delete_item_with_claims_returns_400(client, db_session):
    owner_headers, owner_id = _register(client, "owner")
    applicant_headers, _ = _register(client, "applicant")
    item = _db_item(db_session, owner_id, status="PENDING")
    # PENDING 物品不能提交认领，直接写库制造"有认领记录的物品"
    db_session.add(
        Claim(
            item_id=item.id,
            applicant_id=_db_user_id(db_session, applicant_headers, client),
            message=MESSAGE,
            verification_info=VERIFICATION,
            status="WITHDRAWN",
            terminal_at=datetime.now(),
            created_at=datetime.now(),
            updated_at=datetime.now(),
        )
    )
    db_session.commit()

    response = client.delete(f"{ITEMS_URL}/{item.id}", headers=owner_headers)
    assert response.status_code == 400
    assert response.json()["code"] == 1000
    assert _item_row(db_session, item.id) is not None


def _db_user_id(db_session, headers, client) -> int:
    return client.get("/api/v1/auth/me", headers=headers).json()["data"]["id"]


# --------------------------------------------------------------------------- 列表
def test_my_claims_and_received_list(client, db_session):
    owner_headers, owner_id = _register(client, "owner")
    applicant_headers, _ = _register(client, "applicant")
    item = _db_item(db_session, owner_id)
    claim = _create_claim(client, applicant_headers, item.id)

    mine = client.get(ME_CLAIMS_URL, headers=applicant_headers).json()["data"]
    assert mine["total"] == 1
    assert mine["items"][0]["id"] == claim["id"]
    assert mine["items"][0]["verification_info"] == VERIFICATION

    received = client.get(f"{ME_CLAIMS_URL}/received", headers=owner_headers).json()["data"]
    assert received["total"] == 1
    assert received["items"][0]["id"] == claim["id"]

    filtered = client.get(
        f"{ME_CLAIMS_URL}?status=APPROVED", headers=applicant_headers
    ).json()["data"]
    assert filtered["total"] == 0


@pytest.mark.parametrize("status", ["PENDING", "APPROVED", "REJECTED", "WITHDRAWN", "CANCELLED"])
def test_claim_status_filter_accepts_all_five_states(client, status):
    """5 种状态都能作为筛选条件（未登录 401 前先确认参数合法 → 这里用登录用户验证 200）。"""
    headers, _ = _register(client, f"user_{status.lower()}")
    response = client.get(f"{ME_CLAIMS_URL}?status={status}", headers=headers)
    assert response.status_code == 200
    assert response.json()["data"]["total"] == 0


# --------------------------------------------------------------------------- C1 / D2：并发与竞态
def _claim_count(db_session, item_id: int, status: str | None = None) -> int:
    db_session.expire_all()
    sql = "SELECT COUNT(*) FROM claims WHERE item_id = :iid"
    params: dict[str, object] = {"iid": item_id}
    if status is not None:
        sql += " AND status = :st"
        params["st"] = status
    return int(db_session.execute(text(sql), params).scalar() or 0)


def _notification_count(db_session) -> int:
    db_session.expire_all()
    return int(db_session.execute(text("SELECT COUNT(*) FROM notifications")).scalar() or 0)


def test_submit_claim_rereads_status_after_lock(client, db_session):
    """C1 回归：加锁前读到的旧快照不得作为判断依据。

    确定性复现（不依赖线程时序）：
    1. 会话 A 先把物品读进 identity map（缓存 `PUBLISHED`，模拟"加锁前的读"）；
    2. 会话 B 走正常流程关闭该物品（`CLOSED` 已提交）；
    3. 会话 A 再提交认领 → 修复后是"拿锁后重新读" → 读到 `CLOSED` → 400，且不插入任何认领。
    """
    _, owner_id = _register(client, "owner")
    _, applicant_id = _register(client, "applicant")
    item = _db_item(db_session, owner_id)

    session_a = SessionLocal()
    session_b = SessionLocal()
    try:
        stale = session_a.get(Item, item.id)
        assert stale.status == "PUBLISHED"  # 旧快照已经进入 identity map

        owner = session_b.get(User, owner_id)
        claim_service.close_item_tx(session_b, item.id, actor=owner)

        applicant = session_a.get(User, applicant_id)
        with pytest.raises(BusinessError) as excinfo:
            claim_service.submit_claim(
                session_a,
                applicant,
                item.id,
                ClaimCreateRequest(message=MESSAGE, verification_info=VERIFICATION),
            )
        message = getattr(excinfo.value, "message", str(excinfo.value))
        assert "不允许" in message
    finally:
        session_a.close()
        session_b.close()

    assert _item_row(db_session, item.id).status == "CLOSED"
    assert _claim_count(db_session, item.id) == 0


def test_close_and_submit_claim_race(client, db_session):
    """D2：两个**独立 Session** + 两个线程同时"关闭物品"与"提交认领"。

    无论谁先拿到写锁，最终都必须是 `CLOSED` 且没有 `PENDING` 认领（不变式 3/6）。
    """
    _, owner_id = _register(client, "owner")
    _, applicant_id = _register(client, "applicant")
    item = _db_item(db_session, owner_id)

    barrier = threading.Barrier(2)
    results: dict[str, object] = {}

    def _close_worker() -> None:
        session = SessionLocal()
        try:
            actor = session.get(User, owner_id)
            barrier.wait(timeout=15)
            results["close"] = claim_service.close_item_tx(session, item.id, actor=actor)
        except BaseException as exc:  # noqa: BLE001 - 记录后在主线程断言
            results["close"] = exc
        finally:
            session.close()

    def _submit_worker() -> None:
        session = SessionLocal()
        try:
            actor = session.get(User, applicant_id)
            barrier.wait(timeout=15)
            results["submit"] = claim_service.submit_claim(
                session,
                actor,
                item.id,
                ClaimCreateRequest(message=MESSAGE, verification_info=VERIFICATION),
            )
        except BaseException as exc:  # noqa: BLE001 - 记录后在主线程断言
            results["submit"] = exc
        finally:
            session.close()

    threads = [
        threading.Thread(target=_close_worker, name="close"),
        threading.Thread(target=_submit_worker, name="submit"),
    ]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=25)
    assert not any(thread.is_alive() for thread in threads), "并发线程未在超时内结束"

    assert isinstance(results["close"], ItemCloseResponse), results["close"]
    # 提交方要么成功（随后被关闭方联动拒绝），要么直接收到 400
    assert isinstance(results["submit"], (Claim, BusinessError)), results["submit"]

    assert _item_row(db_session, item.id).status == "CLOSED"
    assert _claim_count(db_session, item.id, "PENDING") == 0
    _assert_invariants(db_session)


def test_concurrent_duplicate_submits_only_one_succeeds(client, db_session):
    """D2：同一申请人的两个并发提交 → 只成功一次，另一侧 409，库中只有 1 条认领。"""
    _, owner_id = _register(client, "owner")
    _, applicant_id = _register(client, "applicant")
    item = _db_item(db_session, owner_id)

    barrier = threading.Barrier(2)
    results: list[object] = []

    def _worker() -> None:
        session = SessionLocal()
        try:
            actor = session.get(User, applicant_id)
            barrier.wait(timeout=15)
            outcome: object = claim_service.submit_claim(
                session,
                actor,
                item.id,
                ClaimCreateRequest(message=MESSAGE, verification_info=VERIFICATION),
            )
        except BaseException as exc:  # noqa: BLE001 - 记录后在主线程断言
            outcome = exc
        finally:
            session.close()
        results.append(outcome)

    threads = [threading.Thread(target=_worker) for _ in range(2)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=25)
    assert not any(thread.is_alive() for thread in threads), "并发线程未在超时内结束"

    successes = [result for result in results if isinstance(result, Claim)]
    conflicts = [result for result in results if isinstance(result, ConflictError)]
    assert len(successes) == 1, results
    assert len(conflicts) == 1, results
    assert _claim_count(db_session, item.id) == 1
    assert _claim_count(db_session, item.id, "PENDING") == 1


# --------------------------------------------------------------------------- D3：通知写入失败必须整体回滚
def test_notification_failure_rolls_back_approval(client, db_session, monkeypatch):
    """D3：同意流程中"通知写入"抛异常 → 物品/认领/通知全部回滚，返回 500。"""
    owner_headers, owner_id = _register(client, "owner")
    applicant_headers, _ = _register(client, "applicant")
    item = _db_item(db_session, owner_id)
    claim = _create_claim(client, applicant_headers, item.id)
    notifications_before = _notification_count(db_session)

    def _boom(*args, **kwargs):
        raise RuntimeError("模拟通知写入失败")

    monkeypatch.setattr(notification_service, "create_notification", _boom)

    response = client.post(f"{CLAIMS_URL}/{claim['id']}/approve", headers=owner_headers)
    assert response.status_code == 500
    assert response.json()["code"] == 2000

    assert _item_row(db_session, item.id).status == "PUBLISHED"  # 未变成 PROCESSING
    row = _claim_row(db_session, claim["id"])
    assert row.status == "PENDING"  # 未变成 APPROVED
    assert row.handled_at is None and row.terminal_at is None
    assert _notification_count(db_session) == notifications_before


# --------------------------------------------------------------------------- B8：PROCESSING 缺 APPROVED 但存在 PENDING
def test_close_fails_when_processing_item_has_pending_claim_only(client, db_session):
    """B8：PROCESSING 物品没有 APPROVED 认领、却有 PENDING 认领 → 关闭 500，且 PENDING 原样保留。"""
    owner_headers, owner_id = _register(client, "owner")
    _, applicant_id = _register(client, "applicant")
    item = _db_item(db_session, owner_id, status="PROCESSING")
    now = datetime.now()
    orphan = Claim(
        item_id=item.id,
        applicant_id=applicant_id,
        message=MESSAGE,
        verification_info=VERIFICATION,
        status="PENDING",
        created_at=now,
        updated_at=now,
    )
    db_session.add(orphan)
    db_session.commit()
    db_session.refresh(orphan)
    notifications_before = _notification_count(db_session)

    response = client.post(f"{ITEMS_URL}/{item.id}/close", json={}, headers=owner_headers)
    assert response.status_code == 500
    assert response.json()["code"] == 2000

    assert _item_row(db_session, item.id).status == "PROCESSING"
    row = _claim_row(db_session, orphan.id)
    assert row.status == "PENDING"
    assert row.handled_at is None and row.terminal_at is None
    assert row.reject_reason is None
    assert _notification_count(db_session) == notifications_before


# --------------------------------------------------------------------------- 权限与状态边界（docs/04 §6）
def test_reject_by_non_owner_forbidden(client, db_session):
    """非发布者拒绝 → 403/1002，且认领保持 PENDING。"""
    _, owner_id = _register(client, "owner")
    applicant_headers, _ = _register(client, "applicant")
    other_headers, _ = _register(client, "other")
    item = _db_item(db_session, owner_id)
    claim = _create_claim(client, applicant_headers, item.id)

    response = client.post(
        f"{CLAIMS_URL}/{claim['id']}/reject", json={"reason": "特征不符"}, headers=other_headers
    )
    assert response.status_code == 403
    assert response.json()["code"] == 1002
    assert _claim_row(db_session, claim["id"]).status == "PENDING"


def test_complete_by_non_owner_forbidden(client, db_session):
    """非发布者确认归还 → 403/1002，物品保持 PROCESSING。"""
    owner_headers, owner_id = _register(client, "owner")
    applicant_headers, _ = _register(client, "applicant")
    other_headers, _ = _register(client, "other")
    item = _db_item(db_session, owner_id)
    claim = _create_claim(client, applicant_headers, item.id)
    assert (
        client.post(f"{CLAIMS_URL}/{claim['id']}/approve", headers=owner_headers).status_code
        == 200
    )

    response = client.post(f"{CLAIMS_URL}/{claim['id']}/complete", headers=other_headers)
    assert response.status_code == 403
    assert response.json()["code"] == 1002
    assert _item_row(db_session, item.id).status == "PROCESSING"
    assert _claim_row(db_session, claim["id"]).status == "APPROVED"


def test_withdraw_by_non_applicant_forbidden(client, db_session):
    """撤回只能由申请人本人发起：发布者与第三方都是 403，认领保持 PENDING。"""
    owner_headers, owner_id = _register(client, "owner")
    applicant_headers, _ = _register(client, "applicant")
    other_headers, _ = _register(client, "other")
    item = _db_item(db_session, owner_id)
    claim = _create_claim(client, applicant_headers, item.id)

    for headers in (owner_headers, other_headers):
        response = client.post(f"{CLAIMS_URL}/{claim['id']}/withdraw", headers=headers)
        assert response.status_code == 403
        assert response.json()["code"] == 1002
    assert _claim_row(db_session, claim["id"]).status == "PENDING"


def test_reject_non_pending_conflict(client, db_session):
    """已通过的申请不能再拒绝 → 409/1005，时间字段不变。"""
    owner_headers, owner_id = _register(client, "owner")
    applicant_headers, _ = _register(client, "applicant")
    item = _db_item(db_session, owner_id)
    claim = _create_claim(client, applicant_headers, item.id)
    assert (
        client.post(f"{CLAIMS_URL}/{claim['id']}/approve", headers=owner_headers).status_code
        == 200
    )

    response = client.post(
        f"{CLAIMS_URL}/{claim['id']}/reject", json={"reason": "特征不符"}, headers=owner_headers
    )
    assert response.status_code == 409
    assert response.json()["code"] == 1005
    row = _claim_row(db_session, claim["id"])
    assert row.status == "APPROVED"
    assert row.handled_at is not None  # 仍是当初同意的时间
    assert row.reject_reason is None
    assert row.terminal_at is None


def test_withdraw_non_pending_conflict(client, db_session):
    """重复撤回 → 409/1005，第一次的 terminal_at 不被覆盖。"""
    _, owner_id = _register(client, "owner")
    applicant_headers, _ = _register(client, "applicant")
    item = _db_item(db_session, owner_id)
    claim = _create_claim(client, applicant_headers, item.id)

    first = client.post(f"{CLAIMS_URL}/{claim['id']}/withdraw", headers=applicant_headers)
    assert first.status_code == 200
    terminal_at = _claim_row(db_session, claim["id"]).terminal_at

    second = client.post(f"{CLAIMS_URL}/{claim['id']}/withdraw", headers=applicant_headers)
    assert second.status_code == 409
    assert second.json()["code"] == 1005
    row = _claim_row(db_session, claim["id"])
    assert row.status == "WITHDRAWN"
    assert row.terminal_at == terminal_at


@pytest.mark.parametrize("status", ["PENDING", "RETURNED", "REJECTED"])
def test_close_non_closable_item_conflict(client, db_session, status):
    """只有 PUBLISHED/PROCESSING 能关闭；其他状态 → 409/1005，状态与通知均不变。"""
    owner_headers, owner_id = _register(client, "owner")
    item = _db_item(db_session, owner_id, status=status)
    notifications_before = _notification_count(db_session)

    response = client.post(f"{ITEMS_URL}/{item.id}/close", json={}, headers=owner_headers)
    assert response.status_code == 409
    assert response.json()["code"] == 1005
    assert _item_row(db_session, item.id).status == status
    assert _notification_count(db_session) == notifications_before


def test_reapply_after_rejection_creates_new_pending(client, db_session):
    """被拒绝后允许再次申请：新记录 PENDING，旧记录保持 REJECTED 与原拒绝原因。"""
    owner_headers, owner_id = _register(client, "owner")
    applicant_headers, _ = _register(client, "applicant")
    item = _db_item(db_session, owner_id)
    claim = _create_claim(client, applicant_headers, item.id)
    assert (
        client.post(
            f"{CLAIMS_URL}/{claim['id']}/reject",
            json={"reason": "信息不足"},
            headers=owner_headers,
        ).status_code
        == 200
    )

    again = _create_claim(client, applicant_headers, item.id)
    assert again["id"] != claim["id"]
    assert again["status"] == "PENDING"
    assert again["handled_at"] is None and again["terminal_at"] is None

    old = _claim_row(db_session, claim["id"])
    assert old.status == "REJECTED"
    assert old.reject_reason == "信息不足"
    assert old.terminal_at is not None
    _assert_invariants(db_session)


def test_received_claims_filter_by_item_id(client, db_session):
    """``/me/claims/received?item_id=`` 只返回该物品下的申请。"""
    owner_headers, owner_id = _register(client, "owner")
    first_headers, _ = _register(client, "applicant1")
    second_headers, _ = _register(client, "applicant2")
    first_item = _db_item(db_session, owner_id, title="黑色充电宝")
    second_item = _db_item(db_session, owner_id, title="蓝色雨伞")
    first_claim = _create_claim(client, first_headers, first_item.id)
    second_claim = _create_claim(client, second_headers, second_item.id)

    filtered = client.get(
        f"{ME_CLAIMS_URL}/received?item_id={first_item.id}", headers=owner_headers
    ).json()["data"]
    assert filtered["total"] == 1
    assert [row["id"] for row in filtered["items"]] == [first_claim["id"]]
    assert filtered["items"][0]["item"]["id"] == first_item.id

    # 未加筛选时两条都在
    all_received = client.get(f"{ME_CLAIMS_URL}/received", headers=owner_headers).json()["data"]
    assert all_received["total"] == 2
    assert {row["id"] for row in all_received["items"]} == {first_claim["id"], second_claim["id"]}


def test_detail_my_claim_status(client, db_session):
    """详情派生字段 ``my_claim_status``：申请人看到最新状态，其他人/游客为 None。"""
    owner_headers, owner_id = _register(client, "owner")
    applicant_headers, _ = _register(client, "applicant")
    item = _db_item(db_session, owner_id)
    claim = _create_claim(client, applicant_headers, item.id)

    detail = client.get(f"{ITEMS_URL}/{item.id}", headers=applicant_headers).json()["data"]
    assert detail["my_claim_status"] == "PENDING"
    # 发布者不是申请人，游客未登录 → None
    assert client.get(f"{ITEMS_URL}/{item.id}", headers=owner_headers).json()["data"]["my_claim_status"] is None
    assert client.get(f"{ITEMS_URL}/{item.id}").json()["data"]["my_claim_status"] is None

    # 撤回后回落到最近一条历史申请
    client.post(f"{CLAIMS_URL}/{claim['id']}/withdraw", headers=applicant_headers)
    detail = client.get(f"{ITEMS_URL}/{item.id}", headers=applicant_headers).json()["data"]
    assert detail["my_claim_status"] == "WITHDRAWN"


# --------------------------------------------------------------------------- 锁等待 503（docs/02 §10.2）
def test_close_returns_503_when_write_lock_times_out(client, db_session, fastapi_app):
    """锁等待超时 → 503/2001，且失败请求不留任何写入。

    不依赖线程时序的确定性做法：
    1. 用一条**独立 sqlite3 连接**执行 ``BEGIN IMMEDIATE``，真实持有写锁；
    2. 把请求用的 ``get_db`` 临时换成 ``busy_timeout=100ms`` 的引擎，
       让服务端真实的 ``BEGIN IMMEDIATE`` 在锁等待超时后抛 ``database is locked``；
    3. 断言全局处理器返回 503/2001，物品仍为 PUBLISHED，且没有认领/通知写入。
    """
    owner_headers, owner_id = _register(client, "owner")
    item = _db_item(db_session, owner_id)

    short_engine = build_engine(busy_timeout_ms=100)
    short_session_factory = sessionmaker(bind=short_engine, autoflush=False)

    def _short_db():
        session = short_session_factory()
        try:
            yield session
        finally:
            session.close()

    fastapi_app.dependency_overrides[get_db] = _short_db
    holder = sqlite3.connect(engine.url.database, timeout=1.0, isolation_level=None)
    try:
        holder.execute("BEGIN IMMEDIATE")  # 持有写锁，直到 ROLLBACK
        response = client.post(f"{ITEMS_URL}/{item.id}/close", json={}, headers=owner_headers)
    finally:
        holder.execute("ROLLBACK")
        holder.close()
        fastapi_app.dependency_overrides.pop(get_db, None)
        short_engine.dispose()

    assert response.status_code == 503
    assert response.json()["code"] == 2001
    assert _item_row(db_session, item.id).status == "PUBLISHED"
    assert _claim_count(db_session, item.id) == 0
    assert _notification_count(db_session) == 0
