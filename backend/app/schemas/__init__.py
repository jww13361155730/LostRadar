"""Pydantic 请求/响应模式（schemas 层）。"""
from __future__ import annotations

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
from app.schemas.user import UserMe, UserPublic, UserStats

__all__ = [
    "AvatarResponse",
    "ChangePasswordRequest",
    "ChangePasswordResponse",
    "LoginRequest",
    "LoginResponse",
    "MessageResponse",
    "RegisterRequest",
    "UpdateProfileRequest",
    "UserMe",
    "UserPublic",
    "UserStats",
]
