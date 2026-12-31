"""v1 路由汇总：所有 ``/api/v1`` 下的子路由都在这里 include 到 ``api_router``。"""
from __future__ import annotations

from fastapi import APIRouter

from app.api.v1.admin import router as admin_router
from app.api.v1.announcements import router as announcements_router
from app.api.v1.auth import router as auth_router
from app.api.v1.categories import router as categories_router
from app.api.v1.claims import me_router as claims_me_router
from app.api.v1.claims import router as claims_router
from app.api.v1.favorites import me_router as favorites_me_router
from app.api.v1.favorites import router as favorites_router
from app.api.v1.health import router as health_router
from app.api.v1.home import router as home_router
from app.api.v1.items import me_router as items_me_router
from app.api.v1.items import router as items_router
from app.api.v1.notifications import router as notifications_router
from app.api.v1.reports import me_router as reports_me_router
from app.api.v1.reports import router as reports_router
from app.api.v1.users import router as users_router

api_router = APIRouter(prefix="/api/v1")
api_router.include_router(health_router)
api_router.include_router(auth_router)
api_router.include_router(users_router)
api_router.include_router(categories_router)
api_router.include_router(items_router)
api_router.include_router(items_me_router)
api_router.include_router(claims_router)
api_router.include_router(claims_me_router)
api_router.include_router(favorites_router)
api_router.include_router(favorites_me_router)
api_router.include_router(notifications_router)
api_router.include_router(home_router)
api_router.include_router(reports_router)
api_router.include_router(reports_me_router)
api_router.include_router(announcements_router)
api_router.include_router(admin_router)

__all__ = ["api_router"]
