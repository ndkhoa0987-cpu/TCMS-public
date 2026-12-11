"""Infrastructure probes. Readiness requires the configured SQL identity and schema."""
from typing import Literal

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from sqlalchemy.exc import SQLAlchemyError

from app.api.errors import ErrorResponse
from app.db import runtime_session_factory, verify_identity, verify_schema_revision

router = APIRouter(tags=["health"])


class LiveStatus(BaseModel):
    status: Literal["ok"] = "ok"


class ReadyStatus(BaseModel):
    status: Literal["ready"] = "ready"


@router.get("/health/live", response_model=LiveStatus)
def live():
    return LiveStatus()


@router.get(
    "/health/ready",
    response_model=ReadyStatus,
    responses={503: {"model": ErrorResponse, "description": "SQL Server is not ready"}},
)
def ready():
    try:
        with runtime_session_factory()() as session:
            connection = session.connection()
            verify_identity(connection)
            verify_schema_revision(connection)
    except (SQLAlchemyError, RuntimeError, ValueError, KeyError):
        raise HTTPException(status_code=503) from None
    return ReadyStatus()
