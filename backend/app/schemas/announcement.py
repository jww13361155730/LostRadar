"""系统公告请求 / 响应模型（依据 docs/04 §9、§11.5）。

公开接口只返回 ``is_published=1`` 的公告；管理端列表包含草稿。
"""
from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class AnnouncementCreateRequest(BaseModel):
    title: str = Field(min_length=1, max_length=100)
    content: str = Field(min_length=1)
    is_pinned: bool = False
    is_published: bool = True


class AnnouncementUpdateRequest(BaseModel):
    """全字段可选：只更新传入的字段（``model_fields_set`` 判断）。"""

    title: str | None = Field(default=None, min_length=1, max_length=100)
    content: str | None = Field(default=None, min_length=1)
    is_pinned: bool | None = None
    is_published: bool | None = None


class AnnouncementOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    content: str
    publisher_id: int | None = None
    is_pinned: bool
    is_published: bool
    published_at: datetime | None = None
    created_at: datetime
    updated_at: datetime
