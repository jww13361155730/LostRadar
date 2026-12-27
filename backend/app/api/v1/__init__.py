"""v1 路由汇总：所有 ``/api/v1`` 下的子路由都在这里 include 到 ``api_router``。"""
from __future__ import annotations

from fastapi import APIRouter

from app.api.v1.health import router as health_router

api_router = APIRouter(prefix="/api/v1")
api_router.include_router(health_router)

__all__ = ["api_router"]
