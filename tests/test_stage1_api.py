"""阶段1 接口自检：旧接口保持原样、/api/v1 统一格式、全局异常处理（docs/02 §5、§6）。"""
from __future__ import annotations

import logging
import sqlite3

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy.exc import IntegrityError, OperationalError

from app.core.exceptions import (
    BusinessError,
    DataConsistencyError,
    NotFoundError,
    register_exception_handlers,
)


# --------------------------------------------------------------------------- 真实应用（app.main）
def test_root_endpoint_unchanged(client: TestClient):
    """GET / 必须与原来完全一致（不包装成统一格式）。"""
    response = client.get("/")
    assert response.status_code == 200
    assert response.json() == {"message": "Welcome to LostRadar API", "status": "running"}


def test_health_endpoint_unchanged(client: TestClient):
    """GET /health 必须与原来完全一致（不包装成统一格式）。"""
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "healthy", "service": "LostRadar Backend"}


def test_api_v1_health_uses_unified_format(client: TestClient):
    response = client.get("/api/v1/health")
    assert response.status_code == 200
    body = response.json()
    assert body["code"] == 0
    assert body["message"] == "success"
    assert body["data"] == {"status": "healthy", "service": "LostRadar Backend"}


def test_api_v1_health_db_executes_select_1(client: TestClient):
    response = client.get("/api/v1/health/db")
    assert response.status_code == 200
    body = response.json()
    assert body["code"] == 0
    assert body["data"]["database"] == "ok"
    assert body["data"]["select_1"] == 1


def test_unknown_path_returns_unified_404(client: TestClient):
    """访问不存在的路径 → 统一格式 404（不是默认的 {"detail": "Not Found"}）。"""
    response = client.get("/api/v1/not-exists")
    assert response.status_code == 404
    body = response.json()
    assert body["code"] == 1004
    assert body["data"] is None
    assert "detail" not in body


def test_uploads_static_mount_returns_unified_404_for_missing_file(client: TestClient):
    """/uploads 静态目录已挂载；文件不存在时也是统一格式 404。"""
    response = client.get("/uploads/not-exists.jpg")
    assert response.status_code == 404
    assert response.json()["code"] == 1004


# --------------------------------------------------------------------------- 异常处理器（独立测试应用）
@pytest.fixture(scope="module")
def error_app() -> FastAPI:
    """只挂异常处理器的小应用：专门验证各类异常映射成什么响应。"""
    test_app = FastAPI()
    register_exception_handlers(test_app)

    @test_app.get("/business")
    def raise_business():
        raise BusinessError("业务规则不满足")

    @test_app.get("/not-found")
    def raise_not_found():
        raise NotFoundError("资源不存在")

    @test_app.get("/validate")
    def raise_validate(q: int):
        return {"q": q}

    @test_app.get("/consistency")
    def raise_consistency():
        raise DataConsistencyError(
            "PROCESSING 物品没有 APPROVED 认领", context={"item_id": 1, "approved_count": 0}
        )

    @test_app.get("/locked")
    def raise_locked():
        raise OperationalError("BEGIN IMMEDIATE", {}, sqlite3.OperationalError("database is locked"))

    @test_app.get("/db-error")
    def raise_db_error():
        raise OperationalError("SELECT 1", {}, sqlite3.OperationalError("no such table: users"))

    @test_app.get("/integrity")
    def raise_integrity():
        raise IntegrityError(
            "INSERT INTO users", {}, sqlite3.IntegrityError("UNIQUE constraint failed")
        )

    @test_app.get("/unexpected")
    def raise_unexpected():
        raise RuntimeError("这是未预期异常，不应把堆栈返回给前端")

    return test_app


@pytest.fixture(scope="module")
def error_client(error_app: FastAPI) -> TestClient:
    # raise_server_exceptions=False：让 500 响应原样返回给断言，而不是在测试里抛出
    return TestClient(error_app, raise_server_exceptions=False)


def test_business_error_maps_to_400(error_client: TestClient):
    response = error_client.get("/business")
    assert response.status_code == 400
    assert response.json() == {"code": 1000, "message": "业务规则不满足", "data": None}


def test_not_found_error_maps_to_404(error_client: TestClient):
    response = error_client.get("/not-found")
    assert response.status_code == 404
    assert response.json()["code"] == 1004


def test_validation_error_maps_to_422_with_errors_list(error_client: TestClient):
    response = error_client.get("/validate", params={"q": "abc"})
    assert response.status_code == 422
    body = response.json()
    assert body["code"] == 1006
    assert isinstance(body["data"]["errors"], list) and body["data"]["errors"]
    assert body["data"]["errors"][0]["loc"] == ["query", "q"]


def test_data_consistency_error_maps_to_500_and_logs_error(error_client: TestClient, caplog):
    with caplog.at_level(logging.ERROR):
        response = error_client.get("/consistency")
    assert response.status_code == 500
    assert response.json() == {"code": 2000, "message": "服务器内部错误", "data": None}
    messages = [record.getMessage() for record in caplog.records]
    assert any("数据一致性断言失败" in text and "item_id" in text for text in messages)


def test_sqlite_lock_timeout_maps_to_503_and_logs_warning(error_client: TestClient, caplog):
    """锁等待超时 → 503 / 2001，WARNING 日志含路由与耗时，不回传堆栈。"""
    with caplog.at_level(logging.WARNING):
        response = error_client.get("/locked")
    assert response.status_code == 503
    assert response.json() == {"code": 2001, "message": "系统繁忙，请稍后重试", "data": None}
    warnings = [r.getMessage() for r in caplog.records if r.levelno == logging.WARNING]
    assert any("SQLite 锁等待超时" in text and "/locked" in text for text in warnings)


def test_other_operational_error_maps_to_500(error_client: TestClient):
    response = error_client.get("/db-error")
    assert response.status_code == 500
    assert response.json()["code"] == 2000


def test_integrity_error_maps_to_409(error_client: TestClient):
    response = error_client.get("/integrity")
    assert response.status_code == 409
    assert response.json()["code"] == 1005
    assert "UNIQUE" not in response.text  # 详细数据库错误只进日志，不回传前端


def test_unexpected_exception_maps_to_500_without_stacktrace(error_client: TestClient):
    response = error_client.get("/unexpected")
    assert response.status_code == 500
    assert response.json() == {"code": 2000, "message": "服务器内部错误", "data": None}
    assert "RuntimeError" not in response.text
