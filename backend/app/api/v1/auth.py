"""认证路由 ``/api/v1/auth``（依据 docs/04 §2）。

路由层只负责：接收参数（Pydantic 已校验）→ 调用服务层 → 包装统一响应。
所有业务判断（唯一性、密码校验、禁用、强制改密）都不写在这里。
"""
from __future__ import annotations

from datetime import datetime

from fastapi import APIRouter, Depends, File, UploadFile
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.dependencies import get_current_user, get_db
from app.core.response import success_body
from app.core.security import create_access_token
from app.models.user import User
from app.schemas.auth import (
    AvatarResponse,
    ChangePasswordRequest,
    ChangePasswordResponse,
    LoginRequest,
    LoginResponse,
    MessageResponse,
    RegisterRequest,
    UpdateProfileRequest,
)
from app.schemas.user import UserMe
from app.services import auth_service, image_service, user_service

router = APIRouter(prefix="/auth", tags=["认证"])


def _user_me(user: User) -> dict:
    """把 ORM 用户转成本人可见的响应体（datetime 转 ISO 字符串）。"""
    return UserMe.model_validate(user).model_dump(mode="json")


@router.post("/register", status_code=201, summary="注册")
def register(payload: RegisterRequest, db: Session = Depends(get_db)) -> dict:
    user = auth_service.register(db, payload)
    return success_body(_user_me(user))


@router.post("/login", summary="登录（用户名或邮箱）")
def login(payload: LoginRequest, db: Session = Depends(get_db)) -> dict:
    user = auth_service.authenticate(db, payload.account, payload.password)
    body = LoginResponse(
        access_token=create_access_token(user.id),
        user=UserMe.model_validate(user),
        must_change_password=user.must_change_password,
    )
    return success_body(body.model_dump(mode="json"))


@router.post("/logout", summary="退出登录（语义接口，JWT 无状态）")
def logout(user: User = Depends(get_current_user)) -> dict:
    # 后端不维护令牌黑名单（设计已定），真正的"退出"是前端删除本地 token
    return success_body(MessageResponse(message="已退出登录").model_dump())


@router.get("/me", summary="获取当前登录用户")
def read_me(user: User = Depends(get_current_user)) -> dict:
    return success_body(_user_me(user))


@router.put("/me", summary="修改个人资料")
def update_me(
    payload: UpdateProfileRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    updated = user_service.update_profile(db, user, payload)
    return success_body(_user_me(updated))


@router.put("/me/password", summary="修改密码")
def change_password(
    payload: ChangePasswordRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    updated = auth_service.change_password(db, user, payload.old_password, payload.new_password)
    # 改密后重新签发令牌：前端用新令牌替换旧的，保证 must_change_password 状态一致
    body = ChangePasswordResponse(access_token=create_access_token(updated.id))
    return success_body(body.model_dump())


@router.post("/me/avatar", summary="上传头像")
def upload_avatar(
    file: UploadFile = File(..., description="jpg/png/webp，≤2MB"),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    avatar_url = image_service.save_image(
        file, subdir="avatars", max_size_mb=settings.MAX_AVATAR_SIZE_MB
    )
    old_avatar = user.avatar_url
    user.avatar_url = avatar_url
    user.updated_at = datetime.now()
    db.commit()
    db.refresh(user)
    if old_avatar and old_avatar != avatar_url:
        image_service.delete_image(old_avatar)  # 旧头像文件顺手清理
    return success_body(AvatarResponse(avatar_url=avatar_url).model_dump())
