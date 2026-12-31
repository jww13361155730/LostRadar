"""阶段3 分类接口测试（docs/04 §4、docs/03 §14）。

分类是启动时写入的种子数据（6 条），逐用例清理后由 conftest 自动恢复，
因此每个用例开始时分类 id 固定为 1~6（电子设备、证件卡片、钱包钥匙、学习用品、衣物配饰、其他）。
"""
from __future__ import annotations

from datetime import datetime

from app.models.category import Category
from app.models.item import Item
from app.models.user import User

CATEGORIES_URL = "/api/v1/categories"
SEED_NAMES = ["电子设备", "证件卡片", "钱包钥匙", "学习用品", "衣物配饰", "其他"]


def _db_user(db_session, username="publisher") -> User:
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
    db_session, owner: User, *, status: str, category_id: int = 1, title: str = "黑色钱包"
) -> Item:
    now = datetime.now()
    item = Item(
        item_type="LOST",
        title=title,
        description="黑色 pu 钱包，内有一张校园卡和少量现金",
        category_id=category_id,
        user_id=owner.id,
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


def test_seeded_categories_listed_in_sort_order(client):
    response = client.get(CATEGORIES_URL)
    assert response.status_code == 200
    data = response.json()["data"]
    assert [category["name"] for category in data] == SEED_NAMES
    assert all(category["item_count"] == 0 for category in data)
    assert set(data[0]) == {"id", "name", "icon", "item_count"}


def test_item_count_only_counts_public_items(client, db_session):
    owner = _db_user(db_session)
    _db_item(db_session, owner, status="PUBLISHED")
    _db_item(db_session, owner, status="PROCESSING")
    _db_item(db_session, owner, status="PENDING")
    _db_item(db_session, owner, status="RETURNED")

    data = client.get(CATEGORIES_URL).json()["data"]
    assert data[0]["item_count"] == 2  # 只有 PUBLISHED + PROCESSING 计入


def test_inactive_category_is_hidden(client, db_session):
    category = db_session.get(Category, 2)
    category.is_active = False
    db_session.commit()

    data = client.get(CATEGORIES_URL).json()["data"]
    assert len(data) == 5
    assert "证件卡片" not in [item["name"] for item in data]
