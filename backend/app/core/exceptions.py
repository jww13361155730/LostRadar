"""业务异常与全局异常处理器（依据 docs/02-系统架构设计.md §5 错误码、§6 全局异常处理）。

错误码约定：0 成功 / 1000 业务错误 / 1001 未登录 / 1002 无权限 / 1004 不存在 / 1005 冲突 /
1006 参数错误 / 1007 文件过大 / 2000 服务器错误 / 2001 服务繁忙（HTTP 503）。

并发约定（v1.3）：SQLite 锁等待超时（``database is locked``）→ 回滚 → 503 + ``code=2001``；
**不做隐式重试**，也不在失败后继续写通知或审计（是否写通知/审计由服务层在事务内决定）。
本阶段只建立基础设施，不实现具体业务异常分支。
"""
from __future__ import annotations

import logging
import time
from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy.exc import IntegrityError, OperationalError, SQLAlchemyError
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.core.response import error_response

logger = logging.getLogger(__name__)

# --------------------------------------------------------------------------- 业务异常


class AppException(Exception):
    """所有"可预期的业务错误"的基类：带 HTTP 状态码 + 业务码 + 提示语。"""

    status_code: int = 400
    code: int = 1000
    message: str = "业务处理失败"

    def __init__(
        self,
        message: str | None = None,
        *,
        status_code: int | None = None,
        code: int | None = None,
    ) -> None:
        if message is not None:
            self.message = message
        if status_code is not None:
            self.status_code = status_code
        if code is not None:
            self.code = code
        super().__init__(self.message)


class BusinessError(AppException):
    """400 / 1000：业务规则不满足（状态不允许、认领自己的信息等）。"""

    status_code = 400
    code = 1000


class UnauthorizedError(AppException):
    """401 / 1001：未登录、token 无效或已过期。"""

    status_code = 401
    code = 1001


class PermissionDeniedError(AppException):
    """403 / 1002：已登录但无权限，或账号被禁用。"""

    status_code = 403
    code = 1002


class NotFoundError(AppException):
    """404 / 1004：资源不存在。"""

    status_code = 404
    code = 1004


class ConflictError(AppException):
    """409 / 1005：冲突（用户名已存在、重复收藏、重复提交认领、状态已变化等）。"""

    status_code = 409
    code = 1005


class FileTooLargeError(AppException):
    """413 / 1007：上传文件超过大小限制。"""

    status_code = 413
    code = 1007


class DataConsistencyError(Exception):
    """服务层自检发现数据不一致时抛出（例如 ``PROCESSING`` 物品没有 ``APPROVED`` 认领）。

    这不是业务错误，而是"数据被破坏 / 逻辑 bug"级别的问题：
    - 由全局异常处理器回滚并返回 500（``code=2000``），ERROR 日志记录诊断信息；
    - **不做自动修复**，**不写通知、不写审计**；
    - 供后续业务模块（阶段4 的 ``close_item_tx`` 等）使用。
    """

    def __init__(self, message: str, *, context: dict[str, Any] | None = None) -> None:
        self.message = message
        self.context: dict[str, Any] = dict(context or {})
        super().__init__(message)


# --------------------------------------------------------------------------- 内部工具
SQLITE_LOCKED_MARKER = "database is locked"
HTTP_STATUS_TO_CODE: dict[int, int] = {
    401: 1001,
    403: 1002,
    404: 1004,
    409: 1005,
    413: 1007,
    422: 1006,
}
LOCK_TIMEOUT_MESSAGE = "系统繁忙，请稍后重试"
INTERNAL_ERROR_MESSAGE = "服务器内部错误"


def _biz_code_for_status(status_code: int) -> int:
    """HTTP 状态码 → 业务码（框架层异常没有显式业务码时的兜底映射）。"""
    if status_code in HTTP_STATUS_TO_CODE:
        return HTTP_STATUS_TO_CODE[status_code]
    return 2000 if status_code >= 500 else 1000


def _is_sqlite_locked(exc: OperationalError) -> bool:
    """判断 OperationalError 是否属于 SQLite 锁等待超时（``database is locked``）。"""
    texts = [str(exc).lower()]
    orig = getattr(exc, "orig", None)
    if orig is not None:
        texts.append(str(orig).lower())
    return any(SQLITE_LOCKED_MARKER in item for item in texts)


def _elapsed_ms(request: Request) -> str:
    """请求耗时（由日志中间件写入 ``request.state.start_time``；没有则返回 n/a）。"""
    start = getattr(request.state, "start_time", None)
    if start is None:
        return "n/a"
    return f"{(time.perf_counter() - start) * 1000:.1f}ms"


def _serialize_validation_errors(errors: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """把 pydantic 校验错误整理成可 JSON 序列化的列表。"""
    return [
        {
            "loc": [str(part) for part in err.get("loc", ())],
            "msg": str(err.get("msg", "")),
            "type": str(err.get("type", "")),
        }
        for err in errors
    ]


# --------------------------------------------------------------------------- 异常处理器
async def _handle_app_exception(request: Request, exc: AppException) -> JSONResponse:
    """自定义业务异常：按它自己的 status_code / code / message 返回。"""
    return error_response(exc.status_code, exc.code, exc.message)


async def _handle_validation_error(request: Request, exc: RequestValidationError) -> JSONResponse:
    """Pydantic 参数校验失败 → 422 / 1006。"""
    errors = _serialize_validation_errors(list(exc.errors()))
    message = errors[0]["msg"] if errors else "参数校验失败"
    return error_response(422, 1006, message, data={"errors": errors})


async def _handle_http_exception(request: Request, exc: StarletteHTTPException) -> JSONResponse:
    """框架层 HTTPException（含 404 未匹配路由）统一包装为 {code, message, data:null}。"""
    detail = exc.detail if isinstance(exc.detail, str) else str(exc.detail)
    return error_response(
        exc.status_code,
        _biz_code_for_status(exc.status_code),
        detail,
        headers=getattr(exc, "headers", None),
    )


async def _handle_operational_error(request: Request, exc: OperationalError) -> JSONResponse:
    """SQLAlchemy OperationalError：锁等待超时 → 503 / 2001；其它 → 500 / 2000。

    说明：这里**不做任何重试**（并发失败必须明确暴露给前端），也不写通知/审计；
    未提交的事务由 ``get_db`` 关闭会话时回滚。
    """
    if _is_sqlite_locked(exc):
        logger.warning(
            "SQLite 锁等待超时 | %s %s | elapsed=%s",
            request.method,
            request.url.path,
            _elapsed_ms(request),
        )
        return error_response(503, 2001, LOCK_TIMEOUT_MESSAGE)

    logger.error(
        "数据库操作失败 | %s %s | %s",
        request.method,
        request.url.path,
        exc,
        exc_info=True,
    )
    return error_response(500, 2000, INTERNAL_ERROR_MESSAGE)


async def _handle_data_consistency_error(
    request: Request, exc: DataConsistencyError
) -> JSONResponse:
    """数据一致性断言失败 → 500 / 2000，ERROR 日志记录诊断信息，不自动修复。"""
    logger.error(
        "数据一致性断言失败 | %s %s | message=%s | context=%s",
        request.method,
        request.url.path,
        exc.message,
        exc.context,
    )
    return error_response(500, 2000, INTERNAL_ERROR_MESSAGE)


async def _handle_integrity_error(request: Request, exc: IntegrityError) -> JSONResponse:
    """数据库约束冲突（唯一索引、外键、CHECK）→ 409 / 1005，详细错误只进日志。"""
    logger.error(
        "数据库约束冲突 | %s %s | %s",
        request.method,
        request.url.path,
        exc,
        exc_info=True,
    )
    return error_response(409, 1005, "数据冲突，请刷新后重试")


async def _handle_sqlalchemy_error(request: Request, exc: SQLAlchemyError) -> JSONResponse:
    """其它 SQLAlchemy 异常 → 500 / 2000，详细错误只进日志，不回传前端。"""
    logger.error(
        "数据库异常 | %s %s | %s",
        request.method,
        request.url.path,
        exc,
        exc_info=True,
    )
    return error_response(500, 2000, INTERNAL_ERROR_MESSAGE)


async def _handle_unexpected_error(request: Request, exc: Exception) -> JSONResponse:
    """兜底：未预期异常 → 完整堆栈写日志，返回 500 / 2000。"""
    logger.exception(
        "未处理异常 | %s %s", request.method, request.url.path, exc_info=exc
    )
    return error_response(500, 2000, INTERNAL_ERROR_MESSAGE)


def register_exception_handlers(app: FastAPI) -> None:
    """把全部异常处理器注册到 FastAPI 应用（在 ``app/main.py`` 中调用一次）。"""
    app.add_exception_handler(AppException, _handle_app_exception)
    app.add_exception_handler(RequestValidationError, _handle_validation_error)
    app.add_exception_handler(StarletteHTTPException, _handle_http_exception)
    app.add_exception_handler(OperationalError, _handle_operational_error)
    app.add_exception_handler(DataConsistencyError, _handle_data_consistency_error)
    app.add_exception_handler(IntegrityError, _handle_integrity_error)
    app.add_exception_handler(SQLAlchemyError, _handle_sqlalchemy_error)
    app.add_exception_handler(Exception, _handle_unexpected_error)
