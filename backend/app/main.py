"""TCMS FastAPI application."""
from fastapi import FastAPI

from app.api import health, v1
from app.api.errors import ErrorResponse, register_error_handlers
from app.api.request_context import RequestContextMiddleware


def create_app() -> FastAPI:
    application = FastAPI(
        title="TCMS",
        version="1.0.0",
        responses={500: {"model": ErrorResponse, "description": "Internal error"}},
    )
    application.add_middleware(RequestContextMiddleware)
    register_error_handlers(application)
    application.include_router(health.router)
    application.include_router(v1.router)
    return application


app = create_app()
