"""分类相关响应模型（依据 docs/04 §4）。

``GET /categories`` 只返回启用中的分类，并附带该分类下**公开信息**的数量（``item_count``）。
管理端（docs/04 §11.4）返回全部分类（含停用），``item_count`` 统计全部状态的物品。
"""
from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field


class CategoryBrief(BaseModel):
    """物品响应里嵌入的分类摘要（只有 id、名称、图标）。"""

    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    icon: str | None = None


class CategoryOut(BaseModel):
    """``GET /categories`` 的列表元素（含公开信息数量）。"""

    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    icon: str | None = None
    item_count: int = 0


# --------------------------------------------------------------------------- 管理端（阶段6）
class CategoryCreateRequest(BaseModel):
    name: str = Field(min_length=1, max_length=50)
    icon: str | None = Field(default=None, max_length=50)
    description: str | None = Field(default=None, max_length=200)
    sort_order: int = 0


class CategoryUpdateRequest(BaseModel):
    """全字段可选；``is_active=False`` 即停用（有物品的分类只能停用、不能删除）。"""

    name: str | None = Field(default=None, min_length=1, max_length=50)
    icon: str | None = Field(default=None, max_length=50)
    description: str | None = Field(default=None, max_length=200)
    sort_order: int | None = None
    is_active: bool | None = None


class CategoryAdminOut(BaseModel):
    """管理端分类列表元素：含停用标记与全部物品数量。"""

    id: int
    name: str
    icon: str | None = None
    description: str | None = None
    sort_order: int
    is_active: bool
    item_count: int = 0
