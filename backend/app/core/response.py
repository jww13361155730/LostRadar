"""统一响应格式（依据 docs/02-系统架构设计.md §5）。

成功：``{"code": 0, "message": "success", "data": ...}``
失败：``{"code": <业务码>, "message": "<提示>", "data": null}``

注意：**旧接口 ``GET /``、``GET /health`` 保持原有返回格式不动**，不使用本模块包装；
``/api/v1/**`` 统一使用本模块。
"""
from __future__ import annotations

from typing import Any

from fastapi.responses import JSONResponse

SUCCESS_CODE = 0
SUCCESS_MESSAGE = "success"


def success_body(data: Any = None, message: str = SUCCESS_MESSAGE) -> dict[str, Any]:
    """构造成功响应体（路由直接 return 这个 dict 即可）。"""
    return {"code": SUCCESS_CODE, "message": message, "data": data}


def error_response(
    status_code: int,
    code: int,
    message: str,
    *,
    data: Any = None,
    headers: dict[str, str] | None = None,
) -> JSONResponse:
    """构造失败响应（供全局异常处理器使用）。"""
    return JSONResponse(
        status_code=status_code,
        content={"code": code, "message": message, "data": data},
        headers=headers,
    )
