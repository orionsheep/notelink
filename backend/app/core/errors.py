from __future__ import annotations

import uuid
from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.encoders import jsonable_encoder
from fastapi.responses import JSONResponse
from starlette import status


class ApiError(Exception):
    def __init__(
        self,
        code: str,
        message: str,
        http_status: int = status.HTTP_400_BAD_REQUEST,
        details: dict[str, Any] | None = None,
    ) -> None:
        self.code = code
        self.message = message
        self.http_status = http_status
        self.details = details or {}


def request_id() -> str:
    return f"req_{uuid.uuid4().hex[:16]}"


def ok(data: Any) -> dict[str, Any]:
    return {"data": data, "request_id": request_id()}


def error_payload(exc: ApiError) -> dict[str, Any]:
    return {
        "error": {"code": exc.code, "message": exc.message, "details": exc.details},
        "request_id": request_id(),
    }


def install_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(ApiError)
    async def api_error_handler(_: Request, exc: ApiError) -> JSONResponse:
        return JSONResponse(status_code=exc.http_status, content=error_payload(exc))

    @app.exception_handler(RequestValidationError)
    async def validation_error_handler(_: Request, exc: RequestValidationError) -> JSONResponse:
        # Extract human-readable messages from Pydantic validation errors
        messages: list[str] = []
        for err in exc.errors():
            msg = err.get("msg", "")
            # Pydantic v2 prefixes custom messages with "Value error, "
            if msg.startswith("Value error, "):
                msg = msg[len("Value error, "):]
            if msg:
                messages.append(msg)
        detail = "；".join(messages) if messages else "请求参数校验失败"
        api_exc = ApiError(
            "VALIDATION_ERROR",
            detail,
            status.HTTP_400_BAD_REQUEST,
            {"errors": jsonable_encoder(exc.errors())},
        )
        return JSONResponse(status_code=api_exc.http_status, content=error_payload(api_exc))
