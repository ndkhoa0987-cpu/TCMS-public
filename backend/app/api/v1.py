"""Router for version one of the TCMS API."""
from typing import Literal

from fastapi import APIRouter
from pydantic import BaseModel

from app.api.errors import ErrorResponse

router = APIRouter(
    prefix="/api/v1",
    tags=["meta"],
    responses={422: {"model": ErrorResponse, "description": "Invalid request"}},
)


class ApiVersion(BaseModel):
    version: Literal["v1"] = "v1"


@router.get("", response_model=ApiVersion)
def api_version():
    return ApiVersion()
