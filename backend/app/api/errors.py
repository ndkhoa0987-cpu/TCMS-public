"""Public error DTOs and handlers. Error bodies omit inputs and exceptions."""
from http import HTTPStatus
from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.routing import APIRoute
from pydantic import BaseModel, Field
from starlette.exceptions import HTTPException


class FieldIssue(BaseModel):
    field: str
    message: str


class ValidationDetails(BaseModel):
    fields: list[FieldIssue] = Field(default_factory=list)


class ErrorDetail(BaseModel):
    code: str
    message: str
    details: ValidationDetails | dict[str, Any] = Field(default_factory=dict)
    request_id: str


class ErrorResponse(BaseModel):
    error: ErrorDetail


HTTP_ERRORS = {
    400: ("BAD_REQUEST", "Yêu cầu không đúng định dạng."),
    401: ("UNAUTHENTICATED", "Bạn cần đăng nhập."),
    403: ("FORBIDDEN", "Bạn không có quyền thực hiện thao tác này."),
    404: ("NOT_FOUND", "Không tìm thấy tài nguyên."),
    422: ("VALIDATION_ERROR", "Dữ liệu không hợp lệ."),
    429: ("RATE_LIMITED", "Bạn đã gửi quá nhiều yêu cầu."),
    500: ("INTERNAL_ERROR", "Đã xảy ra lỗi nội bộ."),
    503: ("SERVICE_UNAVAILABLE", "Dịch vụ chưa sẵn sàng."),
}


def error_response(request, status, code, message, *, details=None, headers=None):
    body = ErrorResponse(
        error=ErrorDetail(
            code=code,
            message=message,
            details=details if details is not None else {},
            request_id=request.state.request_id,
        )
    )
    return JSONResponse(body.model_dump(), status_code=status, headers=headers)


def http_error_response(request, status, *, details=None, headers=None):
    status = HTTPStatus(status)
    if status == 422 and details is None:
        details = ValidationDetails()
    default = HTTP_ERRORS[500] if status >= 500 else (status.name, status.phrase)
    code, message = HTTP_ERRORS.get(status, default)
    return error_response(request, status, code, message, details=details, headers=headers)


def public_field(request: Request, location: tuple) -> str:
    """Only echo field names declared by the route, never keys from input."""
    source, *path = location or ("request",)
    if source not in {"body", "query", "path", "header", "cookie"}:
        return "request"
    route = request.scope.get("route")
    if not path or not isinstance(route, APIRoute):
        return source

    if source == "body":
        model = route.body_field.field_info.annotation if route.body_field is not None else None
        fields = {info.alias or name for name, info in getattr(model, "model_fields", {}).items()}
    else:
        fields = {param.alias for param in getattr(route.dependant, f"{source}_params")}
    return path[0] if path[0] in fields else source


async def handle_validation(request: Request, exception: RequestValidationError):
    errors = exception.errors()
    if any(error["type"] == "json_invalid" for error in errors):
        return http_error_response(request, 400)

    issues = []
    for error in errors:
        issues.append(
            FieldIssue(
                field=public_field(request, error["loc"]),
                message="Trường này là bắt buộc." if error["type"] == "missing" else "Giá trị không hợp lệ.",
            )
        )
    return http_error_response(request, 422, details=ValidationDetails(fields=issues))


async def handle_http_error(request: Request, exception: HTTPException):
    try:
        status = HTTPStatus(exception.status_code)
    except ValueError:
        return http_error_response(request, 500)
    if status >= 500 and status != 503:
        return http_error_response(request, status)
    return http_error_response(request, status, headers=exception.headers)


def register_error_handlers(app: FastAPI):
    app.add_exception_handler(RequestValidationError, handle_validation)
    app.add_exception_handler(HTTPException, handle_http_error)
