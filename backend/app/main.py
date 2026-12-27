"""LostRadar 后端入口（阶段1：基础设施骨架）。

启动过程（``uvicorn app.main:app --reload``）：
1. 导入本模块 → 导入 ``app.core.config`` 时构建 ``settings`` 并执行启动自检（不通过直接报错）；
2. 创建 FastAPI 应用实例 → 注册全局异常处理器 → 注册日志中间件；
3. uvicorn 开始监听前执行 lifespan 启动段：配置日志 → 创建上传目录 → ``init_database()``
   （建库文件、开 WAL、create_all 建表）；
4. 请求进入后：日志中间件记耗时 → 路由处理（需要数据库时用 ``get_db`` 依赖拿 Session）→
   出现异常由统一异常处理器转成 ``{code, message, data}`` 格式。
"""
from __future__ import annotations

import logging
import time
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from app.api.v1 import api_router
from app.core.config import settings
from app.core.exceptions import register_exception_handlers
from app.core.logging import configure_logging
from app.database.init_db import init_database

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    """应用生命周期：启动时准备日志/目录/数据库，关闭时只记录日志。"""
    configure_logging()
    logger.info("LostRadar 后端启动 | APP_ENV=%s", settings.APP_ENV)

    settings.upload_path.mkdir(parents=True, exist_ok=True)
    init_database()

    yield

    logger.info("LostRadar 后端已停止")


# 创建 FastAPI 应用实例
app = FastAPI(
    title="LostRadar API",
    description="LostRadar 项目后端接口",
    version="1.0.0",
    lifespan=lifespan,
)

# 注册全局异常处理器（AppException / 校验错误 / 404 / SQLite 锁超时 / 数据一致性错误等）
register_exception_handlers(app)

# CORS 白名单（来源来自 .env 的 CORS_ORIGINS，逗号分隔）
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 静态文件：把上传目录只读暴露在 /uploads 下（依据 docs/02 §9；数据库里存的是 /uploads/... 相对路径）
settings.upload_path.mkdir(parents=True, exist_ok=True)
app.mount("/uploads", StaticFiles(directory=settings.upload_path), name="uploads")


@app.middleware("http")
async def log_requests(
    request: Request, call_next: Callable[[Request], Awaitable[Response]]
) -> Response:
    """请求日志中间件：记录方法、路径、状态码与耗时（并给异常处理器留下 start_time）。"""
    request.state.start_time = time.perf_counter()
    response = await call_next(request)
    elapsed_ms = (time.perf_counter() - request.state.start_time) * 1000
    logger.info(
        "%s %s -> %s | %.1fms",
        request.method,
        request.url.path,
        response.status_code,
        elapsed_ms,
    )
    return response


# 根路径：检查后端是否正常运行
@app.get("/")
def read_root():
    return {
        "message": "Welcome to LostRadar API",
        "status": "running",
    }


# 健康检查接口
@app.get("/health")
def health_check():
    return {
        "status": "healthy",
        "service": "LostRadar Backend",
    }


# /api/v1 下的所有路由（阶段1 只有健康检查）
app.include_router(api_router)
