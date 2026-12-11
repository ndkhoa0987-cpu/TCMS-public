"""Correlation IDs and minimal access logs."""
import logging
from uuid import uuid4

from starlette.datastructures import MutableHeaders
from starlette.requests import Request

from app.api.errors import http_error_response

logger = logging.getLogger("uvicorn.error").getChild("tcms.http")


class RequestContextMiddleware:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        request_id = str(uuid4())
        scope.setdefault("state", {})["request_id"] = request_id
        status = None

        async def send_with_id(message):
            nonlocal status
            if message["type"] == "http.response.start":
                status = message["status"]
                MutableHeaders(scope=message)["X-Request-ID"] = request_id
            await send(message)

        try:
            await self.app(scope, receive, send_with_id)
        except Exception:
            if status is not None:
                raise RuntimeError("TCMS response failed after it started") from None
            response = http_error_response(Request(scope), 500)
            await response(scope, receive, send_with_id)
        finally:
            logger.info("request_id=%s status=%s", request_id, status)
