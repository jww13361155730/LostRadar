"""管理端请求 / 响应模型（依据 docs/04 §11、docs/01 FR-09）。

所有 ``/admin/**`` 接口都要求 ``role=ADMIN``（路由层 ``require_admin`` 统一拦截），
这里只定义数据结构，不写权限逻辑。
"""
from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


# --------------------------------------------------------------------------- 用户管理
class UserStatusUpdateRequest(BaseModel):
    """禁用 / 启用用户。"""

    status: Literal["ACTIVE", "DISABLED"]


class UserRoleUpdateRequest(BaseModel):
    """设置角色（不能降级自己）。"""

    role: Literal["ADMIN", "USER"]


class AdminUserOut(BaseModel):
    """用户列表元素（绝不包含 ``password_hash``）。"""

    model_config = ConfigDict(from_attributes=True)

    id: int
    username: str
    email: str
    nickname: str
    avatar_url: str | None = None
    phone: str | None = None
    role: str
    status: str
    must_change_password: bool
    created_at: datetime
    last_login_at: datetime | None = None


class AdminUserDetailOut(AdminUserOut):
    """用户详情：在列表字段上附加发布数与认领申请数。"""

    item_count: int = 0
    claim_count: int = 0


# --------------------------------------------------------------------------- 信息审核 / 下架
class ItemRejectRequest(BaseModel):
    """审核驳回：原因必填。"""

    reason: str = Field(min_length=1, max_length=255)


class ItemTakedownRequest(BaseModel):
    """违规下架：原因必填。"""

    reason: str = Field(min_length=1, max_length=255)


# --------------------------------------------------------------------------- 操作日志
class AuditLogOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    operator_id: int | None = None
    operator_username: str | None = None
    action: str
    target_type: str | None = None
    target_id: int | None = None
    detail: str | None = None
    created_at: datetime


# --------------------------------------------------------------------------- 数据统计
class UserStatsOut(BaseModel):
    total: int
    active: int
    disabled: int
    admins: int


class ItemStatsOut(BaseModel):
    total: int
    pending: int
    published: int
    processing: int
    returned: int
    closed: int
    rejected: int
    lost: int
    found: int


class ClaimStatsOut(BaseModel):
    """五种状态计数之和 = ``total``；通过率不含 PENDING 与 WITHDRAWN（docs/04 §12.2）。"""

    total: int
    pending: int
    approved: int
    rejected: int
    withdrawn: int
    cancelled: int
    approval_rate: float


class ReportStatsOut(BaseModel):
    total: int
    pending: int
    resolved: int
    dismissed: int


class TrendPointOut(BaseModel):
    date: str
    items_published: int


class AdminStatisticsOut(BaseModel):
    users: UserStatsOut
    items: ItemStatsOut
    claims: ClaimStatsOut
    reports: ReportStatsOut
    trend_last_7_days: list[TrendPointOut]
