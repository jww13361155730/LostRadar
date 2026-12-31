"""认证相关的请求/响应模型（依据 docs/04 §2）。

密码规则在 ``app/core/security.py`` 里集中定义，这里只调用校验函数，
保证"注册 / 改密 / 管理员初始化脚本"三处用的是同一套规则。
"""
from __future__ import annotations

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator, model_validator

from app.core.security import validate_password_strength
from app.schemas.user import UserMe

USERNAME_PATTERN = r"^[A-Za-z0-9_]{3,20}$"
PHONE_PATTERN = r"^[0-9+\-]{5,20}$"


def _check_password(value: str) -> str:
    """把密码规则失败转成 Pydantic 的 ValueError（→ 422 / code=1006）。"""
    return validate_password_strength(value)


class RegisterRequest(BaseModel):
    """注册：用户名 3~20 位字母数字下划线；邮箱唯一；密码 ≥6 位且含字母和数字。"""

    model_config = ConfigDict(str_strip_whitespace=True)

    username: str = Field(min_length=3, max_length=20, pattern=USERNAME_PATTERN)
    email: EmailStr
    password: str
    nickname: str | None = Field(default=None, max_length=50)

    @field_validator("password")
    @classmethod
    def _validate_password(cls, value: str) -> str:
        return _check_password(value)

    @field_validator("nickname")
    @classmethod
    def _validate_nickname(cls, value: str | None) -> str | None:
        if value is not None and not value.strip():
            raise ValueError("昵称不能为空")
        return value


class LoginRequest(BaseModel):
    """登录：account 可以是用户名或邮箱。"""

    model_config = ConfigDict(str_strip_whitespace=True)

    account: str = Field(min_length=1, max_length=120)
    password: str = Field(min_length=1, max_length=128)


class UpdateProfileRequest(BaseModel):
    """修改资料：三个字段都可选，但至少要改一项。"""

    model_config = ConfigDict(str_strip_whitespace=True)

    nickname: str | None = Field(default=None, max_length=50)
    email: EmailStr | None = None
    phone: str | None = Field(default=None, pattern=PHONE_PATTERN)

    @field_validator("nickname")
    @classmethod
    def _validate_nickname(cls, value: str | None) -> str | None:
        if value is not None and not value.strip():
            raise ValueError("昵称不能为空")
        return value

    @model_validator(mode="after")
    def _require_any_field(self) -> "UpdateProfileRequest":
        if self.nickname is None and self.email is None and self.phone is None:
            raise ValueError("请至少修改一项资料")
        return self


class ChangePasswordRequest(BaseModel):
    """修改密码：需要旧密码；新密码规则与注册一致。"""

    old_password: str = Field(min_length=1, max_length=128)
    new_password: str

    @field_validator("new_password")
    @classmethod
    def _validate_password(cls, value: str) -> str:
        return _check_password(value)


class LoginResponse(BaseModel):
    """登录成功返回：令牌 + 用户信息 + 是否必须先改密。"""

    access_token: str
    token_type: str = "bearer"
    user: UserMe
    must_change_password: bool


class ChangePasswordResponse(BaseModel):
    """改密成功返回新令牌（旧令牌里的用户信息没有变化，但前端应整体替换）。"""

    access_token: str
    token_type: str = "bearer"


class AvatarResponse(BaseModel):
    """头像上传成功后返回的相对路径。"""

    avatar_url: str


class MessageResponse(BaseModel):
    """只返回一句提示的接口（如退出登录）。"""

    message: str
