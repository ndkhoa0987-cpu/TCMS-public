import logging
import os
from uuid import UUID

import pytest
from fastapi import Depends, HTTPException
from fastapi.testclient import TestClient
from pydantic import BaseModel, ConfigDict
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app import db
from app.api import health
from app.main import app, create_app


def test_liveness_with_request_id(caplog):
    with caplog.at_level(logging.INFO, logger="uvicorn.error.tcms.http"):
        response = TestClient(app).get("/health/live?ignored=private-probe")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}
    request_id = response.headers["X-Request-ID"]
    assert UUID(request_id).version == 4
    access_logs = [record.message for record in caplog.records if record.name == "uvicorn.error.tcms.http"]
    assert access_logs == [f"request_id={request_id} status=200"]


def test_api_version_and_openapi():
    client = TestClient(app)
    assert client.get("/api/v1").json() == {"version": "v1"}
    schema = client.get("/openapi.json").json()
    assert {"/api/v1", "/health/live", "/health/ready"} <= schema["paths"].keys()
    readiness_error = schema["paths"]["/health/ready"]["get"]["responses"]["503"]
    assert readiness_error["content"]["application/json"]["schema"]["$ref"].endswith("/ErrorResponse")
    assert schema["paths"]["/api/v1"]["get"]["responses"]["200"]["content"]["application/json"]
    error_schema = schema["paths"]["/api/v1"]["get"]["responses"]["422"]["content"]["application/json"]
    assert error_schema["schema"]["$ref"].endswith("/ErrorResponse")
    assert "fields" in schema["components"]["schemas"]["ValidationDetails"]["properties"]


def test_validation_excludes_input_and_dynamic_keys(caplog):
    application = create_app()

    class Payload(BaseModel):
        model_config = ConfigDict(extra="forbid")
        seats: int

    @application.post("/check")
    def check(payload: Payload):
        return payload

    supplied_value = "private-value-with-sql"
    supplied_key = "private-key@example.test"
    client = TestClient(application)
    with caplog.at_level(logging.INFO, logger="uvicorn.error.tcms.http"):
        response = client.post("/check", json={"seats": supplied_value, supplied_key: 1})
    assert response.status_code == 422
    error = response.json()["error"]
    assert error["code"] == "VALIDATION_ERROR"
    assert [issue["field"] for issue in error["details"]["fields"]] == ["seats", "body"]
    assert error["request_id"] == response.headers["X-Request-ID"]
    for sentinel in (supplied_value, supplied_key):
        assert sentinel not in response.text
        assert sentinel not in caplog.text

    malformed = client.post("/check", content='{"seats":', headers={"Content-Type": "application/json"})
    assert malformed.status_code == 400
    assert malformed.json()["error"]["details"] == {}


@pytest.mark.parametrize("status, code", [
    (401, "UNAUTHENTICATED"),
    (403, "FORBIDDEN"),
    (429, "RATE_LIMITED"),
    (503, "SERVICE_UNAVAILABLE"),
])
def test_http_error_codes(status, code):
    application = create_app()

    @application.get("/check")
    def check():
        headers = {"Retry-After": "30"} if status == 429 else None
        raise HTTPException(status, detail="private message", headers=headers)

    response = TestClient(application).get("/check")
    assert response.status_code == status
    assert response.json()["error"]["code"] == code
    assert "private message" not in response.text
    if status == 429:
        assert response.headers["Retry-After"] == "30"


def test_unhandled_exception_excludes_sql_and_input(caplog):
    application = create_app()

    @application.get("/check")
    def check():
        raise SQLAlchemyError("SELECT private_column FROM private_table")

    with caplog.at_level(logging.INFO, logger="uvicorn.error.tcms.http"):
        response = TestClient(application).get("/check?input=private-value")
    assert response.status_code == 500
    error = response.json()["error"]
    assert error["code"] == "INTERNAL_ERROR"
    assert error["request_id"] == response.headers["X-Request-ID"]
    assert error["details"] == {}
    for sentinel in ("SELECT", "private_column", "private_table", "private-value"):
        assert sentinel not in response.text
        assert sentinel not in caplog.text


def test_missing_route_is_json_and_request_id_is_server_generated():
    response = TestClient(app).get("/missing", headers={"X-Request-ID": "private-value"})
    assert response.status_code == 404
    error = response.json()["error"]
    assert error["code"] == "NOT_FOUND"
    assert error["request_id"] == response.headers["X-Request-ID"]
    assert UUID(error["request_id"]).version == 4
    assert "private-value" not in response.text


def test_readiness_preserves_503_contract(monkeypatch):
    def connection_unavailable():
        raise SQLAlchemyError("private connection details")

    monkeypatch.setattr(health, "runtime_session_factory", connection_unavailable)
    client = TestClient(app)
    assert client.get("/health/live").status_code == 200
    response = client.get("/health/ready")
    assert response.status_code == 503
    assert response.json()["error"]["code"] == "SERVICE_UNAVAILABLE"
    assert response.json()["error"]["request_id"] == response.headers["X-Request-ID"]
    assert "private connection details" not in response.text


def test_invalid_database_port_does_not_expose_input(monkeypatch):
    monkeypatch.setenv("APP_ENV", "test")
    monkeypatch.setenv("DB_NAME", "TCMS_TEST")
    monkeypatch.setenv("DB_HOST", "db")
    monkeypatch.setenv("DB_PORT", "private-port-value")
    monkeypatch.setenv("DB_USER", "private-login")
    monkeypatch.setenv("DB_PASSWORD", "private-password")
    db.runtime_session_factory.cache_clear()
    try:
        response = TestClient(app).get("/health/ready")
    finally:
        db.runtime_session_factory.cache_clear()
    assert response.status_code == 503
    assert response.json()["error"]["code"] == "SERVICE_UNAVAILABLE"
    assert "private-port-value" not in response.text


def test_prod_rejects_unverified_certificate(monkeypatch):
    for key, value in {
        "APP_ENV": "prod",
        "DB_NAME": "TCMS_DB",
        "DB_HOST": "unused.invalid",
        "DB_TRUST_SERVER_CERTIFICATE": "yes",
    }.items():
        monkeypatch.setenv(key, value)
    with pytest.raises(RuntimeError, match="certificate verification"):
        db.sql_engine("TCMS_DB", "unused", "synthetic-only")


def test_real_sqlserver_readiness_and_session_cleanup():
    assert os.environ["APP_ENV"] == "test", "Integration test must run in TEST"
    assert os.environ["DB_NAME"] == "TCMS_TEST"
    db.runtime_session_factory.cache_clear()
    client = TestClient(app)
    response = client.get("/health/ready")
    assert response.status_code == 200
    assert response.json() == {"status": "ready"}

    application = create_app()
    sessions = []

    @application.get("/session-check")
    def session_check(session: Session = Depends(db.get_db_session)):
        db.verify_identity(session.connection())
        assert session.in_transaction()
        sessions.append(session)
        return {"database": "TCMS_TEST"}

    client = TestClient(application)
    for _ in range(2):
        response = client.get("/session-check")
        assert response.status_code == 200
        assert response.json() == {"database": "TCMS_TEST"}

    assert sessions[0] is not sessions[1]
    assert all(not session.in_transaction() for session in sessions)


def test_real_sqlserver_readiness_rejects_unexpected_revision(monkeypatch):
    monkeypatch.setattr(db, "expected_schema_heads", lambda: {"unexpected_revision"})
    client = TestClient(app)

    assert client.get("/health/live").status_code == 200
    ready = client.get("/health/ready")
    assert ready.status_code == 503
    assert ready.json()["error"]["code"] == "SERVICE_UNAVAILABLE"
    assert "unexpected_revision" not in ready.text
