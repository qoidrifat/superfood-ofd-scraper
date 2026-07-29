"""FastAPI export API.

Endpoints:
  GET /healthz                  health check (with optional DB/Redis probes)
  GET /metrics                  Prometheus metrics
  GET /v1/restaurants           filterable list with pagination metadata
  GET /v1/restaurants/{id}      detail with menus + promos
  GET /v1/menus                 filter by city / platform / promo
  GET /v1/promotions
  GET /v1/exports/{format}      format ∈ {json, csv}
"""
from __future__ import annotations

import time
from typing import Any, Literal

from fastapi import Depends, FastAPI, Query, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, StreamingResponse
from prometheus_client import Counter, Histogram, generate_latest
from pydantic import BaseModel
from slowapi.errors import RateLimitExceeded
from slowapi.middleware import SlowAPIMiddleware
from sqlalchemy import select, text
from sqlalchemy.orm import Session, selectinload

from superfood.api.auth import _rate_limit_exceeded_handler, api_key_auth, limiter
from superfood.api.deps import AppError, NotFoundError, _app_error_handler, _db
from superfood.api.merchant import router as merchant_router
from superfood.api.schemas import (
    MenuItemRead,
    PaginationMeta,
    PromotionRead,
    RestaurantDetailRead,
    RestaurantRead,
)
from superfood.exporters.flat import iter_csv, iter_json
from superfood.models import MenuItem, Promotion, Restaurant
from superfood.models.session import SessionLocal, _engine
from superfood.utils.config import get_settings
from superfood.utils.logging import configure_logging, logger

configure_logging()
app = FastAPI(
    title="SuperFood OFD Export API",
    version="0.1.0",
    description="REST API for accessing scraped Online Food Delivery data from "
    "GoFood, GrabFood, and ShopeeFood platforms.",
)

# ── CORS ──────────────────────────────────────────────────────────────────────
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Restrict in production!
    allow_credentials=True,
    allow_methods=["GET", "OPTIONS"],
    allow_headers=["*"],
)

# ── Rate Limiting (slowapi) ────────────────────────────────────────────────────
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)
app.add_middleware(SlowAPIMiddleware)

# ── Concrete Paginated Response Models ────────────────────────────────────────

class PaginatedRestaurants(BaseModel):
    data: list[RestaurantRead]
    pagination: PaginationMeta

class PaginatedMenuItems(BaseModel):
    data: list[MenuItemRead]
    pagination: PaginationMeta

class PaginatedPromotions(BaseModel):
    data: list[PromotionRead]
    pagination: PaginationMeta

# ── Prometheus Metrics ─────────────────────────────────────────────────────────
METRIC_HTTP_REQUESTS = Counter(
    "superfood_http_requests_total",
    "Total HTTP requests",
    labelnames=["method", "endpoint", "status"],
)
METRIC_HTTP_DURATION = Histogram(
    "superfood_http_request_duration_seconds",
    "HTTP request duration in seconds",
    labelnames=["method", "endpoint"],
    buckets=(0.01, 0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0, 10.0),
)
METRIC_DB_QUERIES = Counter(
    "superfood_db_queries_total",
    "Total database queries",
    labelnames=["operation"],
)
# Reserved for future use — increment in scraper tasks:
#   METRIC_DB_QUERIES.labels(operation="upsert_restaurant").inc()
#   METRIC_DB_QUERIES.labels(operation="insert_menus").inc()

METRIC_SCRAPE_OPERATIONS = Counter(
    "superfood_scrape_operations_total",
    "Total scrape operations by platform",
    labelnames=["platform", "operation"],
)
# Reserved for future use — increment in scraper tasks:
#   METRIC_SCRAPE_OPERATIONS.labels(platform="grabfood", operation="discover").inc()


# ── Middleware: Request Logging + Metrics ──────────────────────────────────────
@app.middleware("http")
async def _request_logging_middleware(request: Request, call_next: Any) -> Any:
    start = time.monotonic()
    response = await call_next(request)
    duration = time.monotonic() - start

    endpoint = request.url.path
    status = response.status_code
    METRIC_HTTP_REQUESTS.labels(method=request.method, endpoint=endpoint, status=status).inc()
    METRIC_HTTP_DURATION.labels(method=request.method, endpoint=endpoint).observe(duration)

    if status >= 500:
        logger.error(
            "api.request.error",
            method=request.method,
            path=endpoint,
            status=status,
            duration_ms=round(duration * 1000),
            ip=request.client.host if request.client else None,
        )
    elif status >= 400:
        logger.warning(
            "api.request.client_error",
            method=request.method,
            path=endpoint,
            status=status,
            duration_ms=round(duration * 1000),
        )
    else:
        logger.info(
            "api.request.ok",
            method=request.method,
            path=endpoint,
            status=status,
            duration_ms=round(duration * 1000),
        )
    return response


# ── Error Handling ─────────────────────────────────────────────────────────────

@app.exception_handler(AppError)
async def _app_error_handler_wrapper(request: Request, exc: AppError) -> JSONResponse:
    return await _app_error_handler(request, exc)


@app.exception_handler(Exception)
async def _unhandled_error_handler(request: Request, exc: Exception) -> JSONResponse:
    logger.exception("api.unhandled_error", path=request.url.path)
    return JSONResponse(
        status_code=500,
        content={
            "error": "Internal server error",
            "detail": "An unexpected error occurred. Please try again later.",
            "status_code": 500,
        },
    )


# ── Health Check ───────────────────────────────────────────────────────────────
# Lightweight engine-level DB check (no session overhead)


def _db_engine_alive() -> bool:
    """Check if the SQLAlchemy engine can connect to the database."""
    try:
        with _engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        return True
    except Exception:  # noqa: BLE001
        return False


@app.get("/healthz")
def healthz() -> dict[str, Any]:
    """Health check that probes database connectivity."""
    checks: dict[str, Any] = {
        "status": "ok",
        "version": "0.1.0",
        "checks": {},
    }
    all_ok = True

    # Database check (lightweight engine-level probe)
    if _db_engine_alive():
        checks["checks"]["database"] = {"status": "ok"}
    else:
        checks["checks"]["database"] = {"status": "error"}
        all_ok = False

    # Redis check (optional — log warning but don't fail)
    try:
        import redis as redis_module

        r = redis_module.from_url(get_settings().redis_url, socket_connect_timeout=3)
        r.ping()
        r.close()
        checks["checks"]["redis"] = {"status": "ok"}
    except Exception as e:  # noqa: BLE001
        logger.warning("healthz.redis_unreachable", err=str(e))
        checks["checks"]["redis"] = {"status": "unreachable", "message": str(e)}

    if not all_ok:
        checks["status"] = "degraded"
    return checks


# ── Prometheus Metrics ─────────────────────────────────────────────────────────
@app.get("/metrics")
def metrics() -> StreamingResponse:
    """Prometheus metrics endpoint — scraped by your monitoring stack."""
    return StreamingResponse(
        iter([generate_latest()]),
        media_type="text/plain; charset=utf-8",
    )


# ── Restaurants ────────────────────────────────────────────────────────────────
@app.get("/v1/restaurants", response_model=PaginatedRestaurants)
@limiter.limit("100/minute")
def list_restaurants(
    request: Request,
    platform: str | None = None,
    city: str | None = None,
    min_rating: float | None = Query(None, ge=0, le=5),
    limit: int = Query(50, le=500),
    offset: int = 0,
    db: Session = Depends(_db),
    _auth: None = Depends(api_key_auth),
) -> PaginatedRestaurants:
    q = select(Restaurant)
    if platform:
        q = q.where(Restaurant.platform == platform)
    if city:
        q = q.where(Restaurant.city == city)
    if min_rating is not None:
        q = q.where(Restaurant.rating >= min_rating)

    # Total count
    base_q = select(Restaurant.id)
    if platform:
        base_q = base_q.where(Restaurant.platform == platform)
    if city:
        base_q = base_q.where(Restaurant.city == city)
    if min_rating is not None:
        base_q = base_q.where(Restaurant.rating >= min_rating)
    total = db.execute(select(text("count(*)")).select_from(base_q.subquery())).scalar() or 0

    q = q.order_by(Restaurant.rating.desc().nullslast()).offset(offset).limit(limit)
    items = [RestaurantRead.model_validate(r, from_attributes=True) for r in db.execute(q).scalars()]

    return PaginatedRestaurants(
        data=items,
        pagination=PaginationMeta(
            total=total,
            limit=limit,
            offset=offset,
            has_more=(offset + limit) < total,
        ),
    )


@app.get("/v1/restaurants/{restaurant_pk}", response_model=RestaurantDetailRead)
@limiter.limit("60/minute")
def get_restaurant(
    request: Request,
    restaurant_pk: int,
    db: Session = Depends(_db),
    _auth: None = Depends(api_key_auth),
) -> RestaurantDetailRead:
    row = db.execute(
        select(Restaurant)
        .options(selectinload(Restaurant.menus), selectinload(Restaurant.promotions))
        .where(Restaurant.id == restaurant_pk)
    ).scalar_one_or_none()
    if not row:
        raise NotFoundError("restaurant", restaurant_pk)
    return RestaurantDetailRead.model_validate(row, from_attributes=True)


# ── Menus ──────────────────────────────────────────────────────────────────────
@app.get("/v1/menus", response_model=PaginatedMenuItems)
@limiter.limit("100/minute")
def list_menus(
    request: Request,
    platform: str | None = None,
    city: str | None = None,
    restaurant_id: str | None = None,
    is_promo: bool | None = None,
    limit: int = Query(100, le=1000),
    offset: int = 0,
    db: Session = Depends(_db),
    _auth: None = Depends(api_key_auth),
) -> PaginatedMenuItems:
    q = select(MenuItem).join(Restaurant)
    count_q = select(MenuItem.id).join(Restaurant)
    if platform:
        q = q.where(Restaurant.platform == platform)
        count_q = count_q.where(Restaurant.platform == platform)
    if city:
        q = q.where(Restaurant.city == city)
        count_q = count_q.where(Restaurant.city == city)
    if restaurant_id:
        q = q.where(Restaurant.restaurant_id == restaurant_id)
        count_q = count_q.where(Restaurant.restaurant_id == restaurant_id)
    if is_promo is not None:
        q = q.where(MenuItem.is_promo == is_promo)
        count_q = count_q.where(MenuItem.is_promo == is_promo)

    total = db.execute(select(text("count(*)")).select_from(count_q.subquery())).scalar() or 0
    q = q.offset(offset).limit(limit)
    items = [MenuItemRead.model_validate(m, from_attributes=True) for m in db.execute(q).scalars()]

    return PaginatedMenuItems(
        data=items,
        pagination=PaginationMeta(
            total=total,
            limit=limit,
            offset=offset,
            has_more=(offset + limit) < total,
        ),
    )


# ── Promotions ─────────────────────────────────────────────────────────────────
@app.get("/v1/promotions", response_model=PaginatedPromotions)
@limiter.limit("100/minute")
def list_promotions(
    request: Request,
    platform: str | None = None,
    restaurant_id: str | None = None,
    limit: int = Query(100, le=1000),
    offset: int = 0,
    db: Session = Depends(_db),
    _auth: None = Depends(api_key_auth),
) -> PaginatedPromotions:
    q = select(Promotion).join(Restaurant)
    count_q = select(Promotion.id).join(Restaurant)
    if platform:
        q = q.where(Restaurant.platform == platform)
        count_q = count_q.where(Restaurant.platform == platform)
    if restaurant_id:
        q = q.where(Restaurant.restaurant_id == restaurant_id)
        count_q = count_q.where(Restaurant.restaurant_id == restaurant_id)

    total = db.execute(select(text("count(*)")).select_from(count_q.subquery())).scalar() or 0
    q = q.offset(offset).limit(limit)
    items = [PromotionRead.model_validate(p, from_attributes=True) for p in db.execute(q).scalars()]

    return PaginatedPromotions(
        data=items,
        pagination=PaginationMeta(
            total=total,
            limit=limit,
            offset=offset,
            has_more=(offset + limit) < total,
        ),
    )


# ── Exports ─────────────────────────────────────────────────────────────────────
@app.get("/v1/exports/{fmt}")
@limiter.limit("20/hour")
def export(
    request: Request,
    fmt: Literal["json", "csv"],
    entity: Literal["restaurants", "menus", "promotions"] = "restaurants",
    db: Session = Depends(_db),
    _auth: None = Depends(api_key_auth),
) -> StreamingResponse:
    if fmt == "json":
        return StreamingResponse(iter_json(db, entity), media_type="application/json")
    return StreamingResponse(iter_csv(db, entity), media_type="text/csv")


# ── Merchant Onboarding Router ──────────────────────────────────────────────────
app.include_router(merchant_router, dependencies=[Depends(api_key_auth)])

# ── Public endpoints (no auth, no rate limit) ──────────────────────────────────
# /healthz and /metrics intentionally skip api_key_auth so monitoring
# tooling can reach them without configuration.
