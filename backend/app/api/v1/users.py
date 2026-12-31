"""用户路由 ``/api/v1/users``（依据 docs/04 §3）。"""
from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_user, get_db
from app.core.response import success_body
from app.models.user import User
from app.schemas.user import UserPublic
from app.services import user_service

router = APIRouter(prefix="/users", tags=["用户"])


@router.get("/me/stats", summary="我的统计")
def read_my_stats(
    user: User = Depends(get_current_user), db: Session = Depends(get_db)
) -> dict:
    stats = user_service.get_user_stats(db, user)
    return success_body(stats.model_dump())


@router.get("/{user_id}", summary="查看用户公开信息")
def read_user(user_id: int, db: Session = Depends(get_db)) -> dict:
    user = user_service.get_user_or_404(db, user_id)
    # 只返回 4 个公开字段：邮箱、手机号绝不外泄
    return success_body(UserPublic.model_validate(user).model_dump(mode="json"))
