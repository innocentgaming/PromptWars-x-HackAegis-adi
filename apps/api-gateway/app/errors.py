"""Standardized API error responses and exception handlers."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime

from fastapi import HTTPException, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse


def build_error_payload(code: str, message: str, request_id: str | None = None) -> dict[str, object]:
    """Build a canonical error envelope matching packages/api-contracts."""
    return {
        "error": {
            "code": code,
            "message": message,
            "request_id": request_id or f"req_{uuid.uuid4().hex[:8]}",
            "timestamp": datetime.now(UTC).isoformat(),
        }
    }


async def http_exception_handler(request: Request, exc: HTTPException) -> JSONResponse:
    req_id = getattr(request.state, "request_id", None)
    return JSONResponse(
        status_code=exc.status_code,
        content=build_error_payload(f"HTTP_{exc.status_code}", str(exc.detail), req_id),
    )


async def validation_exception_handler(
    request: Request, exc: RequestValidationError
) -> JSONResponse:
    req_id = getattr(request.state, "request_id", None)
    return JSONResponse(
        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        content=build_error_payload("VALIDATION_ERROR", f"Invalid request payload: {len(exc.errors())} error(s).", req_id),
    )
