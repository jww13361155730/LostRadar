"""分类路由 ``/api/v1/categories``（依据 docs/04 §4）。"""
from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.dependencies import get_db
from app.core.response import success_body
from app.services import category_service

router = APIRouter(prefix="/categories", tags=["分类"])


@router.get("", summary="分类列表（含公开信息数量）")
def read_categories(db: Session = Depends(get_db)) -> dict:
    """公开接口：只返回启用中的分类，按 ``sort_order`` 升序。"""
    categories = category_service.list_active_categories(db)
    return success_body([category.model_dump(mode="json") for category in categories])
