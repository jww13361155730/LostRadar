"""依赖注入层：数据库会话、当前用户、管理员校验（依据 docs/02 §2、docs/09 §4）。

**全项目唯一的鉴权入口**：
- ``get_current_user``：解析 token → 查库 → 禁用校验 → 强制改密校验（默认拒绝，白名单 3 条）；
- ``get_current_user_optional``：公开接口用，任何异常都降级为游客（不返回 403、不返回个性化字段）；
- ``require_admin``：**复用** ``get_current_user``，因此管理员接口自动受上面全部规则保护。

为什么把拦截写在依赖里而不是每个路由里：新增接口只要依赖 ``get_current_user``
就自动继承"禁用 + 强制改密"规则，不会漏写。
"""
from __future__ import annotations

from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.constants import PWD_CHANGE_WHITELIST, ROLE_ADMIN
from app.core.exceptions import PermissionDeniedError, UnauthorizedError
from app.core.security import decode_token
from app.database.session import get_db  # noqa: F401  统一从这里导出，路由只 import 本模块
from app.models.user import User

bearer_scheme = HTTPBearer(auto_error=False, description="Bearer JWT 访问令牌")


def _user_from_credentials(
    db: Session, credentials: HTTPAuthorizationCredentials | None
) -> User | None:
    """根据 Authorization 头解析出用户（不做任何业务判断）。"""
    if credentials is None or not credentials.credentials:
        return None
    user_id = decode_token(credentials.credentials)
    if user_id is None:
        return None
    return db.get(User, user_id)


def get_current_user(
    request: Request,
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> User:
    """需要登录的接口统一用它拿当前用户。

    判定顺序固定（docs/09 §4.2）：token 缺失/无效/过期 → 401；账号被禁用 → 403；
    强制改密且当前接口不在白名单 → 403。
    """
    if credentials is None or not credentials.credentials:
        raise UnauthorizedError("请先登录")
    user = _user_from_credentials(db, credentials)
    if user is None:
        raise UnauthorizedError("登录状态已失效，请重新登录")
    if not user.is_active:
        raise PermissionDeniedError("账号已被禁用")
    if user.must_change_password and (
        request.method,
        request.url.path,
    ) not in PWD_CHANGE_WHITELIST:
        raise PermissionDeniedError("请先修改初始密码")
    return user


def get_current_user_optional(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> User | None:
    """公开接口用：拿到用户就返回，拿不到（未登录/失效/禁用/强制改密）就返回 None（按游客处理）。"""
    user = _user_from_credentials(db, credentials)
    if user is None or not user.is_active or user.must_change_password:
        return None
    return user


def require_admin(user: User = Depends(get_current_user)) -> User:
    """管理员专用依赖：必须复用 get_current_user，保证禁用/强制改密规则同样生效。"""
    if user.role != ROLE_ADMIN:
        raise PermissionDeniedError("需要管理员权限")
    return user
