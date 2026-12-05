import logging
from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from journal_api.analysis_store import StoreUnavailableError
from journal_api.deps import QueueUnavailableError
from journal_api.model_client.base import ModelUnavailableError
from journal_api.schemas import ErrorCode, ErrorDetail, ErrorResponse

_HTTP_ERROR_CODES = {
    404: ErrorCode.NOT_FOUND,
    405: ErrorCode.METHOD_NOT_ALLOWED,
}

logger = logging.getLogger(__name__)


class ApiError(Exception):
    def __init__(self, status_code: int, code: ErrorCode, message: str) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.code = code
        self.message = message


def error_responses(*status_codes: int) -> dict[int | str, dict[str, Any]]:
    return {status_code: {"model": ErrorResponse} for status_code in status_codes}


def _error_response(
    status_code: int,
    code: ErrorCode,
    message: str,
    details: list[ErrorDetail] | None = None,
    headers: dict[str, str] | None = None,
) -> JSONResponse:
    body = ErrorResponse(
        code=code,
        message=message,
        details=details if details is not None else [],
    )
    return JSONResponse(
        status_code=status_code, content=body.model_dump(mode="json"), headers=headers
    )


def _field_name(location: tuple[int | str, ...]) -> str:
    names = [part for part in location[1:] if isinstance(part, str)]
    if not names:
        return str(location[0])
    return ".".join(names)


def register_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(ApiError)
    async def handle_api_error(request: Request, exc: ApiError) -> JSONResponse:
        return _error_response(exc.status_code, exc.code, exc.message)

    @app.exception_handler(RequestValidationError)
    async def handle_validation_error(
        request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        details = [
            ErrorDetail(field=_field_name(error["loc"]), message=error["msg"])
            for error in exc.errors()
        ]
        return _error_response(
            422, ErrorCode.VALIDATION_ERROR, "request validation failed", details
        )

    @app.exception_handler(StarletteHTTPException)
    async def handle_http_exception(
        request: Request, exc: StarletteHTTPException
    ) -> JSONResponse:
        code = _HTTP_ERROR_CODES.get(exc.status_code, ErrorCode.HTTP_ERROR)
        return _error_response(
            exc.status_code, code, str(exc.detail), headers=dict(exc.headers or {})
        )

    @app.exception_handler(StoreUnavailableError)
    @app.exception_handler(QueueUnavailableError)
    @app.exception_handler(ModelUnavailableError)
    async def handle_unavailable(
        request: Request,
        exc: StoreUnavailableError | QueueUnavailableError | ModelUnavailableError,
    ) -> JSONResponse:
        logger.warning(
            "%s %s: %s (%s)", request.method, request.url.path, exc, exc.__cause__
        )
        return _error_response(
            503, ErrorCode.SERVICE_UNAVAILABLE, "service temporarily unavailable"
        )

    @app.exception_handler(Exception)
    async def handle_unexpected_error(request: Request, exc: Exception) -> JSONResponse:
        return _error_response(500, ErrorCode.INTERNAL_ERROR, "internal error")
