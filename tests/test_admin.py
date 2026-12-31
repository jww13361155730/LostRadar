"""阶段6 管理端验收测试（docs/06 阶段6 第 1~14 条）。

只使用 ``database/test_lostradar.db``；用户、物品、认领均通过 API 或测试 ORM 构造，
不读取、不修改开发库。并发用例使用独立 Session 与真实 ``BEGIN IMMEDIATE`` 事务。
"""
from __future__ import annotations

import threading
from datetime import datetime, timedelta

import pytest
from sqlalchemy import func, select, text

from app.core.exceptions import ConflictError
from app.core.security import hash_password
from app.database.session import SessionLocal
from app.models.audit_log import AuditLog
from app.models.claim import Claim
from app.models.item import Item
from app.models.report import Report
from app.models.user import User
from app.services import admin_service, claim_service

API = "/api/v1"
ADMIN = f"{API}/admin"
REGISTER_URL = f"{API}/auth/register"
LOGIN_URL = f"{API}/auth/login"
ME_URL = f"{API}/auth/me"
ITEMS_URL = f"{API}/items"
CLAIMS_URL = f"{API}/claims"
PASSWORD = "abc12345"
MESSAGE = "这个物品是我在图书馆丢失的，想申请认领，请核对验证信息"
VERIFICATION = "背面左下角有一道两厘米划痕，并贴有蓝色贴纸"

EXPECTED_ADMIN_OPERATIONS = {
    ("get", f"{ADMIN}/users"),
    ("get", f"{ADMIN}/users/{{user_id}}"),
    ("put", f"{ADMIN}/users/{{user_id}}/status"),
    ("put", f"{ADMIN}/users/{{user_id}}/role"),
    ("get", f"{ADMIN}/items"),
    ("post", f"{ADMIN}/items/{{item_id}}/approve"),
    ("post", f"{ADMIN}/items/{{item_id}}/reject"),
    ("post", f"{ADMIN}/items/{{item_id}}/takedown"),
    ("get", f"{ADMIN}/reports"),
    ("post", f"{ADMIN}/reports/{{report_id}}/resolve"),
    ("post", f"{ADMIN}/reports/{{report_id}}/dismiss"),
    ("get", f"{ADMIN}/categories"),
    ("post", f"{ADMIN}/categories"),
    ("put", f"{ADMIN}/categories/{{category_id}}"),
    ("delete", f"{ADMIN}/categories/{{category_id}}"),
    ("get", f"{ADMIN}/announcements"),
    ("post", f"{ADMIN}/announcements"),
    ("put", f"{ADMIN}/announcements/{{announcement_id}}"),
    ("delete", f"{ADMIN}/announcements/{{announcement_id}}"),
    ("get", f"{ADMIN}/statistics"),
    ("get", f"{ADMIN}/audit-logs"),
}

ADMIN_REQUEST_BODIES = {
    ("put", f"{ADMIN}/users/{{user_id}}/status"): {"status": "DISABLED"},
    ("put", f"{ADMIN}/users/{{user_id}}/role"): {"role": "USER"},
    ("post", f"{ADMIN}/items/{{item_id}}/reject"): {"reason": "信息不完整"},
    ("post", f"{ADMIN}/items/{{item_id}}/takedown"): {"reason": "违规信息"},
    ("post", f"{ADMIN}/reports/{{report_id}}/resolve"): {"action": "ignore"},
    ("post", f"{ADMIN}/reports/{{report_id}}/dismiss"): {"note": "证据不足"},
    ("post", f"{ADMIN}/categories"): {"name": "权限测试分类"},
    ("put", f"{ADMIN}/categories/{{category_id}}"): {"name": "权限测试分类改"},
    ("post", f"{ADMIN}/announcements"): {"title": "权限测试", "content": "权限测试公告"},
    ("put", f"{ADMIN}/announcements/{{announcement_id}}"): {"title": "权限测试改"},
}


# --------------------------------------------------------------------------- 公共工具
def _auth(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def _login(client, username: str, password: str = PASSWORD) -> dict[str, str]:
    response = client.post(LOGIN_URL, json={"account": username, "password": password})
    assert response.status_code == 200, response.text
    return _auth(response.json()["data"]["access_token"])


def _register(client, username: str) -> tuple[dict[str, str], int]:
    response = client.post(
        REGISTER_URL,
        json={"username": username, "email": f"{username}@stu.edu.cn", "password": PASSWORD},
    )
    assert response.status_code == 201, response.text
    headers = _login(client, username)
    user_id = client.get(ME_URL, headers=headers).json()["data"]["id"]
    return headers, user_id


def _insert_user(
    db_session,
    username: str,
    *,
    role: str = "USER",
    status: str = "ACTIVE",
    must_change_password: bool = False,
) -> User:
    user = User(
        username=username,
        email=f"{username}@stu.edu.cn",
        password_hash=hash_password(PASSWORD),
        nickname=username,
        role=role,
        status=status,
        must_change_password=must_change_password,
    )
    db_session.add(user)
    db_session.commit()
    db_session.refresh(user)
    return user


def _make_admin(
    client,
    db_session,
    username: str = "admin",
    *,
    must_change_password: bool = False,
) -> tuple[dict[str, str], int]:
    admin = _insert_user(
        db_session, username, role="ADMIN", must_change_password=must_change_password
    )
    return _login(client, username), admin.id


def _db_item(
    db_session,
    owner_id: int,
    *,
    status: str = "PENDING",
    item_type: str = "LOST",
    title: str = "黑色小米充电宝",
    category_id: int = 1,
    created_at: datetime | None = None,
) -> Item:
    now = datetime.now()
    item = Item(
        item_type=item_type,
        title=title,
        description="10000mAh，背面有划痕和蓝色贴纸，联系方式仅本人可见",
        category_id=category_id,
        user_id=owner_id,
        location="图书馆三楼自习区",
        event_time=now,
        contact="微信 abc123",
        status=status,
        returned_at=now if status == "RETURNED" else None,
        created_at=created_at or now,
        updated_at=now,
    )
    db_session.add(item)
    db_session.commit()
    db_session.refresh(item)
    return item


def _create_claim(client, headers: dict[str, str], item_id: int) -> dict:
    response = client.post(
        f"{ITEMS_URL}/{item_id}/claims",
        json={"message": MESSAGE, "verification_info": VERIFICATION},
        headers=headers,
    )
    assert response.status_code == 201, response.text
    return response.json()["data"]


def _create_report(client, headers: dict[str, str], item_id: int) -> dict:
    response = client.post(
        f"{ITEMS_URL}/{item_id}/reports",
        json={"reason": "FAKE", "description": "疑似虚假信息，请管理员核实"},
        headers=headers,
    )
    assert response.status_code == 201, response.text
    return response.json()["data"]


def _db_claim(
    db_session,
    item_id: int,
    applicant_id: int,
    status: str,
    *,
    created_at: datetime | None = None,
) -> Claim:
    now = datetime.now()
    handled_at = now if status in ("APPROVED", "REJECTED", "CANCELLED") else None
    terminal_at = now if status in ("REJECTED", "WITHDRAWN", "CANCELLED") else None
    claim = Claim(
        item_id=item_id,
        applicant_id=applicant_id,
        message=MESSAGE,
        verification_info=VERIFICATION,
        status=status,
        reject_reason="测试终态原因" if terminal_at else None,
        handled_at=handled_at,
        terminal_at=terminal_at,
        created_at=created_at or now,
        updated_at=now,
    )
    db_session.add(claim)
    db_session.commit()
    db_session.refresh(claim)
    return claim


def _notifications(db_session, user_id: int) -> list:
    db_session.expire_all()
    return list(
        db_session.execute(
            text(
                "SELECT type, title, related_item_id, related_claim_id "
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
        text("SELECT status, reject_reason, returned_at FROM items WHERE id = :iid"),
        {"iid": item_id},
    ).first()


def _audit_rows(db_session, action: str | None = None) -> list[AuditLog]:
    db_session.expire_all()
    query = select(AuditLog).order_by(AuditLog.id)
    if action is not None:
        query = query.where(AuditLog.action == action)
    return list(db_session.scalars(query).all())


def _admin_operations(fastapi_app) -> set[tuple[str, str]]:
    """从 OpenAPI 提取真实管理接口，避免延迟路由对象导致漏统计。"""
    operations = set()
    for path, path_item in fastapi_app.openapi()["paths"].items():
        if not path.startswith(f"{ADMIN}/") and path != ADMIN:
            continue
        for method in ("get", "post", "put", "delete", "patch"):
            if method in path_item:
                operations.add((method, path))
    return operations


def _call_admin_operation(client, headers, method: str, path: str):
    concrete_path = path
    for parameter in ("user_id", "item_id", "report_id", "category_id", "announcement_id"):
        concrete_path = concrete_path.replace("{" + parameter + "}", "1")
    payload = ADMIN_REQUEST_BODIES.get((method, path))
    kwargs = {"json": payload} if payload is not None else {}
    return client.request(method.upper(), concrete_path, headers=headers, **kwargs)


# --------------------------------------------------------------------------- 接口清单与权限（验收 8、12、13）
def test_admin_route_manifest_has_21_endpoints_and_no_claim_data_routes(fastapi_app):
    operations = _admin_operations(fastapi_app)
    assert operations == EXPECTED_ADMIN_OPERATIONS
    assert len(operations) == 21
    assert not [path for _, path in operations if "claim" in path.lower()]


def test_normal_user_gets_403_on_all_21_admin_endpoints(client, fastapi_app):
    headers, _ = _register(client, "ordinary")
    operations = _admin_operations(fastapi_app)
    assert operations == EXPECTED_ADMIN_OPERATIONS

    for method, path in sorted(operations):
        response = _call_admin_operation(client, headers, method, path)
        assert response.status_code == 403, f"{method} {path}: {response.text}"


def test_must_change_password_admin_blocked_on_all_admin_endpoints(
    client, db_session, fastapi_app
):
    headers, _ = _make_admin(
        client, db_session, "forced_admin", must_change_password=True
    )
    operations = _admin_operations(fastapi_app)
    assert operations == EXPECTED_ADMIN_OPERATIONS

    for method, path in sorted(operations):
        response = _call_admin_operation(client, headers, method, path)
        assert response.status_code == 403, f"{method} {path}: {response.text}"
        assert response.json()["code"] == 1002
        assert response.json()["message"] == "请先修改初始密码"

    # 白名单 3 接口不受强制改密限制；logout 不使 token 失效，随后仍可改密。
    assert client.get(ME_URL, headers=headers).status_code == 200
    assert client.post(f"{API}/auth/logout", headers=headers).status_code == 200
    changed = client.put(
        f"{API}/auth/me/password",
        headers=headers,
        json={"old_password": PASSWORD, "new_password": "newpass123"},
    )
    assert changed.status_code == 200, changed.text
    new_headers = _auth(changed.json()["data"]["access_token"])
    assert client.get(f"{ADMIN}/statistics", headers=new_headers).status_code == 200


def test_admin_claim_detail_hides_verification_info(client, db_session, fastapi_app):
    _, owner_id = _register(client, "owner")
    applicant_headers, _ = _register(client, "applicant")
    admin_headers, _ = _make_admin(client, db_session)
    item = _db_item(db_session, owner_id, status="PUBLISHED")
    claim = _create_claim(client, applicant_headers, item.id)

    response = client.get(f"{CLAIMS_URL}/{claim['id']}", headers=admin_headers)
    assert response.status_code == 200, response.text
    assert response.json()["data"]["verification_info"] is None
    assert not [path for _, path in _admin_operations(fastapi_app) if "claim" in path.lower()]


# --------------------------------------------------------------------------- 审核与下架（验收 1、2、10）
def test_approve_item_writes_notification_and_audit(client, db_session):
    _, owner_id = _register(client, "owner")
    admin_headers, admin_id = _make_admin(client, db_session)
    item = _db_item(db_session, owner_id)

    response = client.post(f"{ADMIN}/items/{item.id}/approve", headers=admin_headers)
    assert response.status_code == 200, response.text
    assert response.json()["data"]["status"] == "PUBLISHED"
    assert _item_row(db_session, item.id).status == "PUBLISHED"

    notices = _notifications(db_session, owner_id)
    assert [(row.type, row.related_item_id) for row in notices] == [
        ("ITEM_STATUS_CHANGED", item.id)
    ]
    logs = _audit_rows(db_session, "ITEM_APPROVE")
    assert len(logs) == 1
    assert logs[0].operator_id == admin_id
    assert logs[0].target_type == "ITEM" and logs[0].target_id == item.id


def test_reject_item_requires_reason_and_writes_notification_and_audit(client, db_session):
    _, owner_id = _register(client, "owner")
    admin_headers, _ = _make_admin(client, db_session)
    item = _db_item(db_session, owner_id)

    missing = client.post(f"{ADMIN}/items/{item.id}/reject", json={}, headers=admin_headers)
    assert missing.status_code == 422
    response = client.post(
        f"{ADMIN}/items/{item.id}/reject",
        json={"reason": "地点与描述不清晰，请补充后重新提交"},
        headers=admin_headers,
    )
    assert response.status_code == 200, response.text
    assert response.json()["data"]["status"] == "REJECTED"
    row = _item_row(db_session, item.id)
    assert row.status == "REJECTED"
    assert row.reject_reason == "地点与描述不清晰，请补充后重新提交"
    assert "信息审核未通过" in _notifications(db_session, owner_id)[0].title
    assert len(_audit_rows(db_session, "ITEM_REJECT")) == 1


def test_admin_cannot_approve_or_reject_own_item(client, db_session):
    admin_headers, admin_id = _make_admin(client, db_session)
    item = _db_item(db_session, admin_id)

    approve = client.post(f"{ADMIN}/items/{item.id}/approve", headers=admin_headers)
    reject = client.post(
        f"{ADMIN}/items/{item.id}/reject", json={"reason": "自我审核"}, headers=admin_headers
    )
    assert approve.status_code == 403
    assert reject.status_code == 403
    assert _item_row(db_session, item.id).status == "PENDING"
    assert _audit_rows(db_session) == []


def test_takedown_published_item_rejects_pending_claims_and_hides_public_list(
    client, db_session
):
    _, owner_id = _register(client, "owner")
    first_headers, first_id = _register(client, "applicant1")
    second_headers, second_id = _register(client, "applicant2")
    admin_headers, _ = _make_admin(client, db_session)
    item = _db_item(db_session, owner_id, status="PUBLISHED")
    first = _create_claim(client, first_headers, item.id)
    second = _create_claim(client, second_headers, item.id)

    response = client.post(
        f"{ADMIN}/items/{item.id}/takedown",
        json={"reason": "经核实为违规发布"},
        headers=admin_headers,
    )
    assert response.status_code == 200, response.text
    data = response.json()["data"]
    assert data["status"] == "CLOSED"
    assert data["cancelled_claim_id"] is None
    assert data["rejected_claim_count"] == 2

    for claim_id in (first["id"], second["id"]):
        claim = _claim_row(db_session, claim_id)
        assert claim.status == "REJECTED"
        assert claim.reject_reason == "信息已被管理员下架"
        assert claim.handled_at is not None and claim.handled_at == claim.terminal_at
    for applicant_id in (first_id, second_id):
        assert "CLAIM_REJECTED" in [row.type for row in _notifications(db_session, applicant_id)]
    assert "ITEM_STATUS_CHANGED" in [row.type for row in _notifications(db_session, owner_id)]

    public = client.get(f"{ITEMS_URL}?page_size=50").json()["data"]
    assert item.id not in [entry["id"] for entry in public["items"]]
    assert len(_audit_rows(db_session, "ITEM_TAKEDOWN")) == 1


@pytest.mark.parametrize("via_report", [False, True], ids=["direct-takedown", "report-takedown"])
def test_takedown_processing_item_cancels_approved_claim_and_complete_fails(
    client, db_session, via_report
):
    owner_headers, owner_id = _register(client, "owner")
    applicant_headers, applicant_id = _register(client, "applicant")
    admin_headers, admin_id = _make_admin(client, db_session)
    item = _db_item(db_session, owner_id, status="PUBLISHED")
    claim = _create_claim(client, applicant_headers, item.id)
    approved_response = client.post(
        f"{CLAIMS_URL}/{claim['id']}/approve", headers=owner_headers
    )
    assert approved_response.status_code == 200, approved_response.text
    original_handled_at = approved_response.json()["data"]["handled_at"]

    report = None
    if via_report:
        reporter_headers, _ = _register(client, "reporter")
        report = _create_report(client, reporter_headers, item.id)
        response = client.post(
            f"{ADMIN}/reports/{report['id']}/resolve",
            json={"action": "takedown", "note": "举报属实，下架并终止认领"},
            headers=admin_headers,
        )
    else:
        response = client.post(
            f"{ADMIN}/items/{item.id}/takedown",
            json={"reason": "举报属实，下架并终止认领"},
            headers=admin_headers,
        )
    assert response.status_code == 200, response.text
    if via_report:
        data = response.json()["data"]
        assert data["status"] == "RESOLVED"
        assert data["handled_by"] == admin_id
        assert data["item"]["status"] == "CLOSED"
    else:
        assert response.json()["data"]["cancelled_claim_id"] == claim["id"]
        assert response.json()["data"]["rejected_claim_count"] == 0

    item_row = _item_row(db_session, item.id)
    assert item_row.status == "CLOSED"
    claim_row = _claim_row(db_session, claim["id"])
    assert claim_row.status == "CANCELLED"
    assert claim_row.reject_reason == "信息已被管理员下架"
    assert claim_row.terminal_at is not None

    detail = client.get(f"{CLAIMS_URL}/{claim['id']}", headers=owner_headers).json()["data"]
    assert detail["handled_at"] == original_handled_at
    assert detail["terminal_at"] is not None
    assert "CLAIM_CANCELLED" in [row.type for row in _notifications(db_session, applicant_id)]
    assert "ITEM_STATUS_CHANGED" in [row.type for row in _notifications(db_session, owner_id)]
    assert (
        client.post(f"{CLAIMS_URL}/{claim['id']}/complete", headers=owner_headers).status_code
        == 400
    )
    public = client.get(f"{ITEMS_URL}?page_size=50&include_finished=true").json()["data"]
    assert item.id not in [entry["id"] for entry in public["items"]]
    assert len(_audit_rows(db_session, "ITEM_TAKEDOWN")) == 1
    assert len(_audit_rows(db_session, "CLAIM_CANCEL")) == 1
    if via_report:
        assert len(_audit_rows(db_session, "REPORT_RESOLVE")) == 1


# --------------------------------------------------------------------------- 举报（验收 3、10）
def test_report_deduplicate_resolve_ignore_and_dismiss(client, db_session):
    _, owner_id = _register(client, "owner")
    first_headers, _ = _register(client, "reporter1")
    second_headers, _ = _register(client, "reporter2")
    admin_headers, admin_id = _make_admin(client, db_session)
    item = _db_item(db_session, owner_id, status="PUBLISHED")

    own_report = client.post(
        f"{ITEMS_URL}/{item.id}/reports",
        json={"reason": "OTHER"},
        headers=_login(client, "owner"),
    )
    assert own_report.status_code == 400

    first = _create_report(client, first_headers, item.id)
    duplicate = client.post(
        f"{ITEMS_URL}/{item.id}/reports",
        json={"reason": "FAKE", "description": "重复举报"},
        headers=first_headers,
    )
    assert duplicate.status_code == 409
    second = _create_report(client, second_headers, item.id)

    pending = client.get(
        f"{ADMIN}/reports?status=PENDING&page_size=50", headers=admin_headers
    ).json()["data"]
    assert pending["total"] == 2
    assert {entry["id"] for entry in pending["items"]} == {first["id"], second["id"]}

    resolved = client.post(
        f"{ADMIN}/reports/{first['id']}/resolve",
        json={"action": "ignore", "note": "已核实，无需下架"},
        headers=admin_headers,
    )
    assert resolved.status_code == 200, resolved.text
    assert resolved.json()["data"]["status"] == "RESOLVED"
    assert resolved.json()["data"]["handled_by"] == admin_id
    assert _item_row(db_session, item.id).status == "PUBLISHED"

    dismissed = client.post(
        f"{ADMIN}/reports/{second['id']}/dismiss",
        json={"note": "证据不足"},
        headers=admin_headers,
    )
    assert dismissed.status_code == 200, dismissed.text
    assert dismissed.json()["data"]["status"] == "DISMISSED"
    assert (
        client.post(
            f"{ADMIN}/reports/{second['id']}/dismiss", json={}, headers=admin_headers
        ).status_code
        == 409
    )

    mine = client.get(f"{API}/me/reports", headers=first_headers).json()["data"]
    assert mine["total"] == 1 and mine["items"][0]["status"] == "RESOLVED"
    assert len(_audit_rows(db_session, "REPORT_RESOLVE")) == 1
    assert len(_audit_rows(db_session, "REPORT_DISMISS")) == 1


def test_report_takedown_rolls_back_when_processing_claim_data_is_inconsistent(
    client, db_session
):
    owner_headers, owner_id = _register(client, "owner")
    applicant_headers, _ = _register(client, "applicant")
    reporter_headers, _ = _register(client, "reporter")
    admin_headers, _ = _make_admin(client, db_session)
    item = _db_item(db_session, owner_id, status="PUBLISHED")
    claim = _create_claim(client, applicant_headers, item.id)
    client.post(f"{CLAIMS_URL}/{claim['id']}/approve", headers=owner_headers)
    report = _create_report(client, reporter_headers, item.id)

    # 模拟数据损坏：PROCESSING 物品失去唯一 APPROVED 认领。
    db_session.execute(text("DELETE FROM claims WHERE id = :cid"), {"cid": claim["id"]})
    db_session.commit()
    notifications_before = db_session.scalar(text("SELECT COUNT(*) FROM notifications"))
    audits_before = db_session.scalar(text("SELECT COUNT(*) FROM audit_logs"))

    response = client.post(
        f"{ADMIN}/reports/{report['id']}/resolve",
        json={"action": "takedown", "note": "尝试下架"},
        headers=admin_headers,
    )
    assert response.status_code == 500
    assert response.json()["code"] == 2000
    assert _item_row(db_session, item.id).status == "PROCESSING"
    db_session.expire_all()
    stored_report = db_session.get(Report, report["id"])
    assert stored_report.status == "PENDING"
    assert stored_report.handled_by is None and stored_report.handled_at is None
    assert db_session.scalar(text("SELECT COUNT(*) FROM notifications")) == notifications_before
    assert db_session.scalar(text("SELECT COUNT(*) FROM audit_logs")) == audits_before


# --------------------------------------------------------------------------- 分类与公告（验收 4、5）
def test_category_crud_delete_restriction_and_disable(client, db_session):
    _, owner_id = _register(client, "owner")
    admin_headers, _ = _make_admin(client, db_session)

    created = client.post(
        f"{ADMIN}/categories",
        json={"name": "测试证件", "icon": "id-card", "description": "测试分类", "sort_order": 9},
        headers=admin_headers,
    )
    assert created.status_code == 201, created.text
    category_id = created.json()["data"]["id"]
    duplicate = client.post(
        f"{ADMIN}/categories", json={"name": "测试证件"}, headers=admin_headers
    )
    assert duplicate.status_code == 409

    _db_item(db_session, owner_id, category_id=category_id)
    blocked = client.delete(f"{ADMIN}/categories/{category_id}", headers=admin_headers)
    assert blocked.status_code == 400
    assert "无法删除" in blocked.json()["message"]

    disabled = client.put(
        f"{ADMIN}/categories/{category_id}",
        json={"is_active": False, "description": "有物品，仅停用"},
        headers=admin_headers,
    )
    assert disabled.status_code == 200, disabled.text
    assert disabled.json()["data"]["is_active"] is False
    assert disabled.json()["data"]["item_count"] == 1
    public_categories = client.get(f"{API}/categories").json()["data"]
    assert category_id not in [entry["id"] for entry in public_categories]
    admin_categories = client.get(f"{ADMIN}/categories", headers=admin_headers).json()["data"]
    target = next(entry for entry in admin_categories if entry["id"] == category_id)
    assert target["is_active"] is False and target["item_count"] == 1

    empty = client.post(
        f"{ADMIN}/categories", json={"name": "空分类"}, headers=admin_headers
    ).json()["data"]
    deleted = client.delete(f"{ADMIN}/categories/{empty['id']}", headers=admin_headers)
    assert deleted.status_code == 200
    assert client.get(f"{ADMIN}/categories", headers=admin_headers).status_code == 200
    assert len(_audit_rows(db_session, "CATEGORY_CREATE")) == 2
    assert len(_audit_rows(db_session, "CATEGORY_DISABLE")) == 1


def test_announcement_draft_publish_visibility_and_delete(client, db_session):
    admin_headers, admin_id = _make_admin(client, db_session)
    draft = client.post(
        f"{ADMIN}/announcements",
        json={
            "title": "寒假失物领取安排",
            "content": "请携带有效证件到服务台领取。",
            "is_pinned": True,
            "is_published": False,
        },
        headers=admin_headers,
    )
    assert draft.status_code == 201, draft.text
    announcement = draft.json()["data"]
    assert announcement["publisher_id"] == admin_id
    assert announcement["published_at"] is None
    assert client.get(f"{API}/announcements").json()["data"]["total"] == 0
    assert client.get(f"{API}/announcements/{announcement['id']}").status_code == 404

    published = client.put(
        f"{ADMIN}/announcements/{announcement['id']}",
        json={"is_published": True},
        headers=admin_headers,
    )
    assert published.status_code == 200, published.text
    first_published_at = published.json()["data"]["published_at"]
    assert first_published_at is not None
    public_list = client.get(f"{API}/announcements").json()["data"]
    assert public_list["total"] == 1
    assert public_list["items"][0]["id"] == announcement["id"]
    assert client.get(f"{API}/announcements/{announcement['id']}").status_code == 200
    home = client.get(f"{API}/home/overview").json()["data"]
    assert announcement["id"] in [entry["id"] for entry in home["announcements"]]

    unpublished = client.put(
        f"{ADMIN}/announcements/{announcement['id']}",
        json={"is_published": False},
        headers=admin_headers,
    )
    assert unpublished.status_code == 200
    assert unpublished.json()["data"]["published_at"] == first_published_at
    assert client.get(f"{API}/announcements/{announcement['id']}").status_code == 404
    admin_list = client.get(f"{ADMIN}/announcements", headers=admin_headers).json()["data"]
    assert admin_list["total"] == 1

    deleted = client.delete(
        f"{ADMIN}/announcements/{announcement['id']}", headers=admin_headers
    )
    assert deleted.status_code == 200
    assert client.get(f"{ADMIN}/announcements", headers=admin_headers).json()["data"]["total"] == 0
    assert len(_audit_rows(db_session, "ANNOUNCEMENT_CREATE")) == 1
    assert len(_audit_rows(db_session, "ANNOUNCEMENT_UPDATE")) == 2
    assert len(_audit_rows(db_session, "ANNOUNCEMENT_DELETE")) == 1


# --------------------------------------------------------------------------- 用户管理（验收 9、11）
def test_user_list_detail_filters_and_role_update(client, db_session):
    _, owner_id = _register(client, "owner")
    alice_headers, alice_id = _register(client, "alice")
    _, bob_id = _register(client, "bob")
    admin_headers, _ = _make_admin(client, db_session)
    item = _db_item(db_session, owner_id, status="PUBLISHED")
    _create_claim(client, alice_headers, item.id)
    _db_item(db_session, alice_id, title="Alice 发布的物品")

    filtered = client.get(
        f"{ADMIN}/users?keyword=ali&role=USER&status=ACTIVE", headers=admin_headers
    ).json()["data"]
    assert filtered["total"] == 1 and filtered["items"][0]["id"] == alice_id
    detail = client.get(f"{ADMIN}/users/{alice_id}", headers=admin_headers).json()["data"]
    assert detail["item_count"] == 1 and detail["claim_count"] == 1
    assert "password_hash" not in detail and "password" not in detail

    promoted = client.put(
        f"{ADMIN}/users/{bob_id}/role", json={"role": "ADMIN"}, headers=admin_headers
    )
    assert promoted.status_code == 200, promoted.text
    assert promoted.json()["data"]["role"] == "ADMIN"
    assert len(_audit_rows(db_session, "USER_SET_ROLE")) == 1


def test_disable_user_withdraws_only_pending_claims_and_old_token_is_rejected(
    client, db_session
):
    owner_headers, owner_id = _register(client, "owner")
    applicant_headers, applicant_id = _register(client, "applicant")
    admin_headers, _ = _make_admin(client, db_session)
    pending_item = _db_item(
        db_session, owner_id, status="PUBLISHED", title="有待处理认领的物品"
    )
    processing_item = _db_item(
        db_session, owner_id, status="PUBLISHED", title="有已通过认领的物品"
    )
    pending = _create_claim(client, applicant_headers, pending_item.id)
    approved = _create_claim(client, applicant_headers, processing_item.id)
    approve_response = client.post(
        f"{CLAIMS_URL}/{approved['id']}/approve", headers=owner_headers
    )
    assert approve_response.status_code == 200
    original_handled_at = approve_response.json()["data"]["handled_at"]

    response = client.put(
        f"{ADMIN}/users/{applicant_id}/status",
        json={"status": "DISABLED"},
        headers=admin_headers,
    )
    assert response.status_code == 200, response.text
    assert response.json()["data"]["status"] == "DISABLED"

    pending_row = _claim_row(db_session, pending["id"])
    assert pending_row.status == "WITHDRAWN"
    assert pending_row.reject_reason == "账号已被禁用"
    assert pending_row.handled_at is None and pending_row.terminal_at is not None
    approved_row = _claim_row(db_session, approved["id"])
    assert approved_row.status == "APPROVED"
    assert approved_row.terminal_at is None
    assert _item_row(db_session, processing_item.id).status == "PROCESSING"
    approved_detail = client.get(
        f"{CLAIMS_URL}/{approved['id']}", headers=owner_headers
    ).json()["data"]
    assert approved_detail["handled_at"] == original_handled_at

    withdrawn_notices = [
        row
        for row in _notifications(db_session, owner_id)
        if row.type == "CLAIM_WITHDRAWN" and row.related_claim_id == pending["id"]
    ]
    assert len(withdrawn_notices) == 1
    blocked = client.get(ME_URL, headers=applicant_headers)
    assert blocked.status_code == 403
    assert blocked.json()["message"] == "账号已被禁用"

    # 已被撤回的申请随后不能再被同意。
    conflict = client.post(f"{CLAIMS_URL}/{pending['id']}/approve", headers=owner_headers)
    assert conflict.status_code == 409
    assert len(_audit_rows(db_session, "USER_DISABLE")) == 1

    enabled = client.put(
        f"{ADMIN}/users/{applicant_id}/status",
        json={"status": "ACTIVE"},
        headers=admin_headers,
    )
    assert enabled.status_code == 200
    assert enabled.json()["data"]["status"] == "ACTIVE"
    assert len(_audit_rows(db_session, "USER_ENABLE")) == 1


def test_cannot_disable_or_demote_self_and_always_keep_active_admin(client, db_session):
    first_headers, first_id = _make_admin(client, db_session, "admin1")
    _, second_id = _make_admin(client, db_session, "admin2")

    disable_self = client.put(
        f"{ADMIN}/users/{first_id}/status",
        json={"status": "DISABLED"},
        headers=first_headers,
    )
    demote_self = client.put(
        f"{ADMIN}/users/{first_id}/role", json={"role": "USER"}, headers=first_headers
    )
    assert disable_self.status_code == 400
    assert demote_self.status_code == 400
    db_session.expire_all()
    assert db_session.get(User, first_id).status == "ACTIVE"
    assert db_session.get(User, first_id).role == "ADMIN"

    # 禁用/降级另一名管理员后，当前操作管理员仍保持启用，系统不会失去最后管理员。
    assert client.put(
        f"{ADMIN}/users/{second_id}/status",
        json={"status": "DISABLED"},
        headers=first_headers,
    ).status_code == 200
    assert client.put(
        f"{ADMIN}/users/{second_id}/role", json={"role": "USER"}, headers=first_headers
    ).status_code == 200
    active_admins = db_session.scalar(
        select(func.count()).select_from(User).where(User.role == "ADMIN", User.status == "ACTIVE")
    )
    assert active_admins == 1
    assert client.put(
        f"{ADMIN}/users/{first_id}/status",
        json={"status": "DISABLED"},
        headers=first_headers,
    ).status_code == 400


# --------------------------------------------------------------------------- 统计与日志（验收 6、7）
def test_statistics_match_database_counts_and_seven_day_trend(client, db_session):
    admin_headers, admin_id = _make_admin(client, db_session)
    owner = _insert_user(db_session, "stats_owner")
    applicant = _insert_user(db_session, "stats_applicant")
    reporter = _insert_user(db_session, "stats_reporter")
    _insert_user(db_session, "stats_disabled", status="DISABLED")
    now = datetime.now()

    pending = _db_item(db_session, owner.id, status="PENDING", item_type="LOST", created_at=now)
    published = _db_item(
        db_session, owner.id, status="PUBLISHED", item_type="FOUND", created_at=now
    )
    processing = _db_item(
        db_session,
        owner.id,
        status="PROCESSING",
        item_type="LOST",
        created_at=now - timedelta(days=1),
    )
    returned = _db_item(
        db_session,
        owner.id,
        status="RETURNED",
        item_type="FOUND",
        created_at=now - timedelta(days=2),
    )
    closed = _db_item(
        db_session,
        owner.id,
        status="CLOSED",
        item_type="LOST",
        created_at=now - timedelta(days=7),
    )
    rejected = _db_item(
        db_session, owner.id, status="REJECTED", item_type="FOUND", created_at=now
    )
    assert all(item.id for item in (pending, published, processing, returned, closed, rejected))

    _db_claim(db_session, published.id, applicant.id, "PENDING")
    _db_claim(db_session, published.id, applicant.id, "WITHDRAWN")
    _db_claim(db_session, processing.id, applicant.id, "APPROVED")
    _db_claim(db_session, returned.id, applicant.id, "APPROVED")
    _db_claim(db_session, closed.id, applicant.id, "REJECTED")
    _db_claim(db_session, closed.id, applicant.id, "CANCELLED")

    for item, status in (
        (published, "PENDING"),
        (processing, "RESOLVED"),
        (returned, "DISMISSED"),
    ):
        db_session.add(
            Report(
                item_id=item.id,
                reporter_id=reporter.id,
                reason="OTHER",
                status=status,
                handled_by=admin_id if status != "PENDING" else None,
                handled_at=now if status != "PENDING" else None,
                created_at=now,
                updated_at=now,
            )
        )
    db_session.commit()

    response = client.get(f"{ADMIN}/statistics", headers=admin_headers)
    assert response.status_code == 200, response.text
    stats = response.json()["data"]
    assert stats["users"] == {"total": 5, "active": 4, "disabled": 1, "admins": 1}
    assert stats["items"] == {
        "total": 6,
        "pending": 1,
        "published": 1,
        "processing": 1,
        "returned": 1,
        "closed": 1,
        "rejected": 1,
        "lost": 3,
        "found": 3,
    }
    assert stats["claims"] == {
        "total": 6,
        "pending": 1,
        "approved": 2,
        "rejected": 1,
        "withdrawn": 1,
        "cancelled": 1,
        "approval_rate": 0.5,
    }
    assert stats["reports"] == {"total": 3, "pending": 1, "resolved": 1, "dismissed": 1}

    # 响应中的每组数字再与测试库实时 COUNT 对照，而非只验证手写期望值。
    for status_key in ("pending", "published", "processing", "returned", "closed", "rejected"):
        actual = db_session.scalar(
            select(func.count()).select_from(Item).where(Item.status == status_key.upper())
        )
        assert stats["items"][status_key] == actual
    for status_key in ("pending", "approved", "rejected", "withdrawn", "cancelled"):
        actual = db_session.scalar(
            select(func.count()).select_from(Claim).where(Claim.status == status_key.upper())
        )
        assert stats["claims"][status_key] == actual

    trend = stats["trend_last_7_days"]
    assert len(trend) == 7
    expected_dates = [(now.date() - timedelta(days=offset)).isoformat() for offset in range(6, -1, -1)]
    assert [point["date"] for point in trend] == expected_dates
    assert sum(point["items_published"] for point in trend) == 5
    for point in trend:
        actual = db_session.scalar(
            text("SELECT COUNT(*) FROM items WHERE date(created_at) = :day"),
            {"day": point["date"]},
        )
        assert point["items_published"] == actual


def test_audit_log_pagination_and_filters(client, db_session):
    _, owner_id = _register(client, "owner")
    _, target_user_id = _register(client, "target_user")
    admin_headers, admin_id = _make_admin(client, db_session)
    first = _db_item(db_session, owner_id, title="审核通过日志")
    second = _db_item(db_session, owner_id, title="审核驳回日志")
    client.post(f"{ADMIN}/items/{first.id}/approve", headers=admin_headers)
    client.post(
        f"{ADMIN}/items/{second.id}/reject",
        json={"reason": "测试驳回日志"},
        headers=admin_headers,
    )
    client.put(
        f"{ADMIN}/users/{target_user_id}/status",
        json={"status": "DISABLED"},
        headers=admin_headers,
    )

    page1 = client.get(
        f"{ADMIN}/audit-logs?page=1&page_size=2", headers=admin_headers
    ).json()["data"]
    page2 = client.get(
        f"{ADMIN}/audit-logs?page=2&page_size=2", headers=admin_headers
    ).json()["data"]
    assert page1["total"] == 3 and page1["total_pages"] == 2
    assert len(page1["items"]) == 2 and len(page2["items"]) == 1
    all_ids = [entry["id"] for entry in page1["items"] + page2["items"]]
    assert len(set(all_ids)) == 3
    assert page1["items"][0]["id"] > page1["items"][1]["id"]

    approve = client.get(
        f"{ADMIN}/audit-logs?action=ITEM_APPROVE", headers=admin_headers
    ).json()["data"]
    assert approve["total"] == 1
    assert approve["items"][0]["target_id"] == first.id
    assert approve["items"][0]["operator_username"] == "admin"

    user_logs = client.get(
        f"{ADMIN}/audit-logs?target_type=USER", headers=admin_headers
    ).json()["data"]
    assert user_logs["total"] == 1 and user_logs["items"][0]["action"] == "USER_DISABLE"
    operator = client.get(
        f"{ADMIN}/audit-logs?operator_id={admin_id}", headers=admin_headers
    ).json()["data"]
    assert operator["total"] == 3
    other_operator = client.get(
        f"{ADMIN}/audit-logs?operator_id={target_user_id}", headers=admin_headers
    ).json()["data"]
    assert other_operator["total"] == 0


# --------------------------------------------------------------------------- 并发（验收 14；详细串行化规则见 docs/09 §2.6）
def test_disable_and_approve_race_never_approves_withdrawn_claim(client, db_session):
    _, owner_id = _register(client, "owner")
    applicant_headers, applicant_id = _register(client, "applicant")
    admin_headers, _ = _make_admin(client, db_session)
    item = _db_item(db_session, owner_id, status="PUBLISHED")
    claim = _create_claim(client, applicant_headers, item.id)

    barrier = threading.Barrier(2)
    results: dict[str, object] = {}

    def _disable_worker() -> None:
        session = SessionLocal()
        try:
            actor = session.get(User, _admin_id)
            barrier.wait(timeout=15)
            results["disable"] = admin_service.set_user_status(
                session, actor, applicant_id, "DISABLED"
            )
        except BaseException as exc:  # noqa: BLE001 - 主线程统一断言
            results["disable"] = exc
        finally:
            session.close()

    def _approve_worker() -> None:
        session = SessionLocal()
        try:
            actor = session.get(User, owner_id)
            barrier.wait(timeout=15)
            results["approve"] = claim_service.approve_claim(session, actor, claim["id"])
        except BaseException as exc:  # noqa: BLE001 - 主线程统一断言
            results["approve"] = exc
        finally:
            session.close()

    # 从当前请求会话取管理员 id，只用于另一独立 Session 加载操作者。
    _admin_id = db_session.scalar(select(User.id).where(User.username == "admin"))
    threads = [
        threading.Thread(target=_disable_worker, name="disable-user"),
        threading.Thread(target=_approve_worker, name="approve-claim"),
    ]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=25)
    assert not any(thread.is_alive() for thread in threads), "并发线程未在超时内结束"

    disable_result = results.get("disable")
    approve_result = results.get("approve")
    assert isinstance(disable_result, User), results
    assert disable_result.status == "DISABLED"
    final_claim = _claim_row(db_session, claim["id"])

    if final_claim.status == "WITHDRAWN":
        # 禁用先提交：同意方后读到 WITHDRAWN，必须 409。
        assert isinstance(approve_result, ConflictError), results
        assert final_claim.handled_at is None and final_claim.terminal_at is not None
        assert _item_row(db_session, item.id).status == "PUBLISHED"
    else:
        # docs/09 §2.6：同意先提交时，禁用成功但不撤回 APPROVED；随后可下架终止。
        assert final_claim.status == "APPROVED", results
        assert isinstance(approve_result, Claim), results
        assert _item_row(db_session, item.id).status == "PROCESSING"
        takedown = client.post(
            f"{ADMIN}/items/{item.id}/takedown",
            json={"reason": "并发验收后终止认领"},
            headers=admin_headers,
        )
        assert takedown.status_code == 200, takedown.text
        assert _claim_row(db_session, claim["id"]).status == "CANCELLED"

    db_session.expire_all()
    assert db_session.get(User, applicant_id).status == "DISABLED"
