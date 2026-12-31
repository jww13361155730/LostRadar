"""模型注册入口。

**所有 ORM 模型都必须在本文件里导入一次**，否则
``Base.metadata`` 里看不到它们（Alembic 自动生成迁移与应用建表都依赖这份元数据）。
"""
from __future__ import annotations

from app.models.announcement import Announcement
from app.models.audit_log import AuditLog
from app.models.category import Category
from app.models.claim import Claim
from app.models.favorite import Favorite
from app.models.item import Item
from app.models.item_image import ItemImage
from app.models.notification import Notification
from app.models.report import Report
from app.models.user import User

__all__ = [
    "Announcement",
    "AuditLog",
    "Category",
    "Claim",
    "Favorite",
    "Item",
    "ItemImage",
    "Notification",
    "Report",
    "User",
]
