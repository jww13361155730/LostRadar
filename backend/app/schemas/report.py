"""举报相关请求 / 响应模型（依据 docs/04 §8、§11.3）。

举报没有独立模块：提交走 ``POST /items/{item_id}/reports``，我的列表走 ``GET /me/reports``，
管理端 3 个接口在 ``/admin/reports``。
"""
from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.core.constants import REPORT_REASONS

ReportReason = Literal["FAKE", "PROHIBITED", "AD", "OTHER"]
# 与 constants 的一致性自检：Literal 写错时导入阶段就报错
assert set(ReportReason.__args__) == set(REPORT_REASONS)


class ReportCreateRequest(BaseModel):
    reason: ReportReason
    description: str | None = Field(default=None, max_length=500)


class ReportResolveRequest(BaseModel):
    """处理举报：``takedown`` 复用下架事务关闭信息；``ignore`` 只标记为已处理。"""

    action: Literal["takedown", "ignore"]
    note: str | None = Field(default=None, max_length=255)


class ReportDismissRequest(BaseModel):
    note: str | None = Field(default=None, max_length=255)


class ReporterBrief(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    username: str
    nickname: str


class ReportedItemBrief(BaseModel):
    """被举报信息摘要（不含描述、联系方式等细节）。"""

    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    item_type: str
    status: str


class ReportOut(BaseModel):
    id: int
    item: ReportedItemBrief
    reporter: ReporterBrief
    reason: str
    description: str | None = None
    status: str
    handled_by: int | None = None
    handle_note: str | None = None
    handled_at: datetime | None = None
    created_at: datetime
