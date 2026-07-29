"""Shared FastAPI dependencies extracted from ``main.py`` to avoid circular imports.

Originally defined directly in ``main.py``, these are factored out so that
``merchant.py`` and any future router modules can import them without creating
a circular dependency (``main.py`` → ``merchant.py`` → ``main.py``).
"""
from __future__ import annotations

from typing import Any

from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session

from superfood.models.session import SessionLocal
from superfood.utils.logging import logger


# ── DB Dependency ──────────────────────────────────────────────────────────────
# Note: For async support in the future, replace this with an async session
# factory. See https://docs.sqlalchemy.org/en/20/orm/extensions/asyncio.html

def _db() -> Session:  # FastAPI dep
    s = SessionLocal()
    try:
        yield s
    finally:
        s.close()


# ── Error Handling ─────────────────────────────────────────────────────────────

class AppError(Exception):
    """Base application error with structured fields."""

    def __init__(self, message: str, status_code: int = 500, detail: str | None = None) -> None:
        self.message = message
        self.status_code = status_code
        self.detail = detail
        super().__init__(message)


class NotFoundError(AppError):
    def __init__(self, resource: str, identifier: str | int) -> None:
        super().__init__(
            message=f"{resource} not found: {identifier}",
            status_code=404,
            detail=f"The requested {resource} with identifier '{identifier}' does not exist.",
        )


class ValidationError(AppError):
    """Raised when request parameters fail validation.

    Reserved for future use — wire into request validation middleware.
    """

    def __init__(self, message: str) -> None:
        super().__init__(message=message, status_code=422, detail=message)


async def _app_error_handler(request: Any, exc: AppError) -> JSONResponse:
    return JSONResponse(
        status_code=exc.status_code,
        content={
            "error": exc.message,
            "detail": exc.detail,
            "status_code": exc.status_code,
        },
    )
