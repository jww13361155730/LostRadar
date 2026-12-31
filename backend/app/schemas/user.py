"""用户相关响应模型（依据 docs/03 §3、docs/04 §2~§3）。

字段裁剪原则：
- ``UserMe``：本人可见，含邮箱/手机号；
- ``UserPublic``：任何人可见，**只有 4 个字段**（id、nickname、avatar_url、created_at），
  绝不返回邮箱、手机号（docs/04 §3）。
"""
from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict


class UserMe(BaseModel):
    """``GET /auth/me`` 与登录响应里的用户对象。"""

    model_config = ConfigDict(from_attributes=True)

    id: int
    username: str
    nickname: str
    email: str
    avatar_url: str | None = None
    phone: str | None = None
    role: str
    status: str
    must_change_password: bool
    created_at: datetime


class UserPublic(BaseModel):
    """``GET /users/{user_id}``：只暴露公开信息。"""

    model_config = ConfigDict(from_attributes=True)

    id: int
    nickname: str
    avatar_url: str | None = None
    created_at: datetime


class UserStats(BaseModel):
    """``GET /users/me/stats``：我的统计（阶段3~6 有表后数字才会非零）。"""

    published_count: int = 0
    returned_count: int = 0
    received_claim_count: int = 0
    unread_notification_count: int = 0
