"""物品相关请求/响应模型（依据 docs/01 FR-03、docs/03 §5、docs/04 §5）。

字段长度就是接口校验规则（与数据库字段宽度一致）：
- 标题 2~50 字；描述 10~1000 字；地点 ≤150；联系方式 ≤120；
- 校验失败由全局异常处理器转成 422 / ``code=1006``，业务层不再重复判断长度。
"""
from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.schemas.category import CategoryBrief


class PublisherBrief(BaseModel):
    """物品响应里嵌入的发布者公开信息（不含邮箱、手机号）。"""

    model_config = ConfigDict(from_attributes=True)

    id: int
    nickname: str
    avatar_url: str | None = None


class ItemImageOut(BaseModel):
    """单张物品图片。"""

    model_config = ConfigDict(from_attributes=True)

    id: int
    file_path: str
    original_name: str | None = None
    file_size: int = 0
    sort_order: int = 0


class ItemCreateRequest(BaseModel):
    """发布信息（状态由服务层固定为 PENDING，请求体不允许指定状态）。"""

    model_config = ConfigDict(str_strip_whitespace=True)

    item_type: Literal["LOST", "FOUND"]
    title: str = Field(min_length=2, max_length=50)
    description: str = Field(min_length=10, max_length=1000)
    category_id: int = Field(ge=1)
    location: str = Field(min_length=1, max_length=150)
    event_time: datetime
    contact: str = Field(min_length=1, max_length=120)


class ItemUpdateRequest(BaseModel):
    """编辑信息：所有字段可选，但至少改一项；保存后状态一律回到 PENDING。"""

    model_config = ConfigDict(str_strip_whitespace=True)

    item_type: Literal["LOST", "FOUND"] | None = None
    title: str | None = Field(default=None, min_length=2, max_length=50)
    description: str | None = Field(default=None, min_length=10, max_length=1000)
    category_id: int | None = Field(default=None, ge=1)
    location: str | None = Field(default=None, min_length=1, max_length=150)
    event_time: datetime | None = None
    contact: str | None = Field(default=None, min_length=1, max_length=120)

    @model_validator(mode="after")
    def _require_any_field(self) -> "ItemUpdateRequest":
        if all(
            value is None
            for value in (
                self.item_type,
                self.title,
                self.description,
                self.category_id,
                self.location,
                self.event_time,
                self.contact,
            )
        ):
            raise ValueError("请至少修改一项内容")
        return self


class ItemSummaryOut(BaseModel):
    """列表 / 我的发布里的单条信息（不含描述与联系方式，避免列表过重）。"""

    model_config = ConfigDict(from_attributes=True)

    id: int
    item_type: str
    title: str
    category: CategoryBrief
    location: str
    event_time: datetime
    status: str
    cover_image: str | None = None
    image_count: int = 0
    publisher: PublisherBrief
    view_count: int = 0
    is_favorited: bool = False
    created_at: datetime


class MatchHint(BaseModel):
    """详情页"可能匹配"派生徽标（**不是**物品状态，不落库，见 docs/08 §2.1）。

    只有存在 ≥ 阈值（默认 60 分）的候选时 ``has_match`` 才为真；``top_score`` 为最高分。
    """

    has_match: bool
    candidate_count: int = 0
    top_score: int | None = None


class ItemDetailOut(ItemSummaryOut):
    """详情：在列表字段基础上增加描述、联系方式、图片数组与派生字段。"""

    description: str
    contact: str
    reject_reason: str | None = None
    returned_at: datetime | None = None
    updated_at: datetime
    images: list[ItemImageOut] = Field(default_factory=list)
    # 我的认领状态（未登录 / 未申请过为 None；有多条时取进行中优先、其次最新一条）
    my_claim_status: str | None = None
    match_hint: MatchHint | None = None


class MatchCandidate(BaseModel):
    """一条匹配候选：对方信息摘要 + 分数 + 可读的匹配原因。"""

    item: ItemSummaryOut
    score: int
    reasons: list[str] = Field(default_factory=list)


class ItemMatchesOut(BaseModel):
    """``GET /items/{item_id}/matches`` 的响应（只读推荐，最多 10 条候选）。"""

    item_id: int
    threshold_met: bool
    disclaimer: str
    candidates: list[MatchCandidate] = Field(default_factory=list)


class ItemImagesResponse(BaseModel):
    """图片上传/删除后的图片列表。"""

    images: list[ItemImageOut]
