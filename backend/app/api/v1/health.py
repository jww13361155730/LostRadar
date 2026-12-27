"""基础健康检查接口（阶段1）。

返回统一格式：``{"code": 0, "message": "success", "data": {...}}``。
"""
from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.response import success_body
from app.database.session import get_db

router = APIRouter(prefix="/health", tags=["健康检查"])


@router.get("")
def health_check() -> dict[str, Any]:
    """服务存活检查。"""
    return success_body({"status": "healthy", "service": "LostRadar Backend"})


@router.get("/db")
def database_health_check(db: Session = Depends(get_db)) -> dict[str, Any]:
    """数据库连通性检查：执行 ``SELECT 1``。"""
    value = db.execute(text("SELECT 1")).scalar()
    return success_body({"database": "ok", "select_1": value})
