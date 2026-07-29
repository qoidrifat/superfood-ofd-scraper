"""API response schemas (separate from internal DTOs to allow API-level versioning)."""
from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Generic, TypeVar

from pydantic import BaseModel, ConfigDict


class _ApiBase(BaseModel):
    model_config = ConfigDict(from_attributes=True)


# ── Pagination ──────────────────────────────────────────────────────────────────

T = TypeVar("T")


class PaginationMeta(BaseModel):
    """Pagination metadata for list endpoints."""

    total: int
    limit: int
    offset: int
    has_more: bool


class PaginatedResponse(BaseModel, Generic[T]):
    """Generic paginated response wrapper."""

    data: list[T]
    pagination: PaginationMeta


# ── Data models ─────────────────────────────────────────────────────────────────

class MenuItemRead(_ApiBase):
    id: int
    menu_category: str | None
    menu_name: str
    price: Decimal
    discount: Decimal | None
    final_price: Decimal
    is_bestseller: bool
    is_promo: bool
    image_url: str | None
    captured_at: datetime


class PromotionRead(_ApiBase):
    id: int
    promo_title: str
    promo_type: str
    promo_percentage: float | None
    promo_conditions: str | None
    valid_from: datetime | None
    valid_until: datetime | None


class RestaurantRead(_ApiBase):
    id: int
    platform: str
    restaurant_id: str
    restaurant_name: str
    city: str
    rating: float | None
    total_reviews: int | None
    delivery_fee: Decimal | None
    estimated_delivery_time: int | None
    last_seen_at: datetime


class RestaurantDetailRead(RestaurantRead):
    menus: list[MenuItemRead]
    promotions: list[PromotionRead]
