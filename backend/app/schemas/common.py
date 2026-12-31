"""通用响应模型（所有分页接口共用）。

分页响应固定为 ``data: { items, total, page, page_size, total_pages }``（docs/04 §1）。
``total_pages`` 在 ``total=0`` 时为 0，前端只按 ``total`` 与 ``items`` 判断空态即可。
"""
from __future__ import annotations

from typing import Generic, TypeVar

from pydantic import BaseModel

T = TypeVar("T")


class PageResult(BaseModel, Generic[T]):
    """分页结果（``items`` 的元素类型由调用方指定）。"""

    items: list[T]
    total: int
    page: int
    page_size: int
    total_pages: int
