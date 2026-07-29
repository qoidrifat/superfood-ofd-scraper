"""API security: key-based authentication and rate limiting.

Usage in endpoints::

    from superfood.api.auth import api_key_auth, limiter, RateLimitExceeded

    @app.get("/v1/restaurants")
    @limiter.limit("100/minute")
    def list_restaurants(request: Request, _auth: None = Depends(api_key_auth), ...):
        ...

Public endpoints (healthz, metrics) skip api_key_auth.
"""
from __future__ import annotations

from typing import Any

from fastapi import Depends, HTTPException, Request, status
from slowapi import Limiter as _Limiter
from slowapi.util import get_remote_address

from superfood.utils.config import get_settings

# ── Rate Limiter ───────────────────────────────────────────────────────────────

limiter = _Limiter(key_func=get_remote_address)


# ── API Key Authentication ─────────────────────────────────────────────────────

_API_KEY_HEADER = "X-API-Key"
_ERROR_NO_KEY = {
    "error": "Missing API key",
    "detail": (
        f"Provide your API key via the '{_API_KEY_HEADER}' header. "
        "If you don't have one, contact the administrator."
    ),
}
_ERROR_INVALID_KEY = {
    "error": "Invalid API key",
    "detail": "The provided API key is not valid. Check your key and try again.",
}


def api_key_auth(request: Request) -> None:
    """FastAPI dependency: validates the ``X-API-Key`` header.

    If ``API_KEY_REQUIRED=false`` in the environment, authentication is
    skipped entirely (useful for local development / demos).

    The public endpoints ``/healthz`` and ``/metrics`` intentionally do
    **not** include this dependency.
    """
    settings = get_settings()

    # Dev-mode bypass
    if not settings.api_key_required:
        return

    expected = settings.api_key
    if not expected:
        # No key configured — auth is effectively disabled.
        return

    provided = request.headers.get(_API_KEY_HEADER)
    if not provided:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            headers={"WWW-Authenticate": "ApiKey"},
            detail=_ERROR_NO_KEY,
        )
    if provided != expected:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=_ERROR_INVALID_KEY,
        )


# ── Override slowapi's default 429 response ────────────────────────────────────

def _rate_limit_exceeded_handler(request: Request, exc: Any) -> Any:
    """Structured JSON response when the rate limit is exceeded."""
    from fastapi.responses import JSONResponse

    return JSONResponse(
        status_code=status.HTTP_429_TOO_MANY_REQUESTS,
        content={
            "error": "Rate limit exceeded",
            "detail": "Too many requests. Please slow down and retry later.",
            "status_code": status.HTTP_429_TOO_MANY_REQUESTS,
        },
        headers={"Retry-After": "60"},
    )
