"""站内通知请求/响应模型（依据 docs/03 §9、docs/04 §7）。

通知只读不写（写入口在服务层的 ``create_notification``），因此这里只有响应模型。
``related_item_id`` / ``related_claim_id`` 可能指向已删除的记录（通知是历史消息），
前端点击后若详情返回 404，提示"信息不存在"即可。
"""
from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict


class NotificationOut(BaseModel):
    """单条通知。"""

    model_config = ConfigDict(from_attributes=True)

    id: int
    type: str
    title: str
    content: str
    related_item_id: int | None = None
    related_claim_id: int | None = None
    is_read: bool = False
    read_at: datetime | None = None
    created_at: datetime


class UnreadCountOut(BaseModel):
    """未读数（底部导航红点用）。"""

    unread_count: int


class ReadAllOut(BaseModel):
    """全部标记已读的结果。"""

    updated: int
