"""认领相关请求/响应模型（依据 docs/01 FR-06、docs/03 §7、docs/04 §6）。

字段长度就是接口校验规则：
- ``message`` 认领说明 20~500 字（双方可见）；
- ``verification_info`` 特征验证信息 10~500 字（**仅申请人本人与信息发布者可见**）；
- ``reason`` 拒绝原因 1~255 字（拒绝必须带原因，见 FR-06-06）。

``verification_info`` 的可见性在**序列化层**控制（不是数据库），服务层按当前用户身份决定
是否返回该字段（无权限时为 ``null``）。
"""
from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class ClaimCreateRequest(BaseModel):
    """提交认领申请。"""

    model_config = ConfigDict(str_strip_whitespace=True)

    message: str = Field(min_length=20, max_length=500, description="认领说明（双方可见）")
    verification_info: str = Field(
        min_length=10, max_length=500, description="物品特征验证信息（仅发布者与本人可见）"
    )


class ClaimRejectRequest(BaseModel):
    """拒绝认领申请（必须带原因）。"""

    model_config = ConfigDict(str_strip_whitespace=True)

    reason: str = Field(min_length=1, max_length=255, description="拒绝原因")


class ClaimItemBrief(BaseModel):
    """认领申请里嵌入的物品摘要（不含联系方式等敏感字段）。"""

    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    item_type: str
    status: str


class ClaimApplicantBrief(BaseModel):
    """认领申请里嵌入的申请人公开信息。"""

    model_config = ConfigDict(from_attributes=True)

    id: int
    nickname: str
    avatar_url: str | None = None


class ClaimOut(BaseModel):
    """单条认领申请（时间字段语义见 docs/09 §10.1）。"""

    id: int
    item_id: int
    status: str
    item: ClaimItemBrief
    applicant: ClaimApplicantBrief
    message: str
    verification_info: str | None = None
    reject_reason: str | None = None
    created_at: datetime
    handled_at: datetime | None = None
    terminal_at: datetime | None = None


class ItemCloseRequest(BaseModel):
    """发布者关闭信息（可选原因，缺省由服务层填默认文案）。"""

    model_config = ConfigDict(str_strip_whitespace=True)

    reason: str | None = Field(default=None, max_length=255)


class ItemCloseResponse(BaseModel):
    """关闭信息的结果：被终止（CANCELLED）的认领与联动拒绝的数量。"""

    id: int
    status: str
    cancelled_claim_id: int | None = None
    rejected_claim_count: int = 0
