"""Pydantic DTOs that act as the contract between scrapers, parsers, and pipelines.

Every scraper emits these — never raw HTML or platform-specific dicts. Down-stream
cleaners can therefore stay platform-agnostic.
"""
from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from enum import StrEnum
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, field_validator


class Platform(StrEnum):
    GOFOOD = "gofood"
    GRABFOOD = "grabfood"
    SHOPEEFOOD = "shopeefood"


class PromoType(StrEnum):
    PERCENTAGE = "percentage"
    FLAT = "flat"
    BOGO = "bogo"            # buy-one-get-one
    FREE_DELIVERY = "free_delivery"
    BUNDLE = "bundle"
    CASHBACK = "cashback"


# ── shared base ────────────────────────────────────────────────────────────────
class _Base(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


# ── DTOs ───────────────────────────────────────────────────────────────────────
class RestaurantDTO(_Base):
    platform: Platform
    restaurant_id: str = Field(..., description="Platform-native ID")
    restaurant_name: str
    city: str
    location_lat: float | None = None
    location_lng: float | None = None
    category: str | None = None
    rating: Annotated[float, Field(ge=0, le=5)] | None = None
    total_reviews: int | None = None
    delivery_fee: Decimal | None = None
    estimated_delivery_time: int | None = Field(
        None, description="Estimated delivery time, minutes"
    )
    url: str | None = None
    scraped_at: datetime = Field(default_factory=datetime.utcnow)

    @field_validator("rating", mode="before")
    @classmethod
    def _round_rating(cls, v: float | None) -> float | None:
        return round(v, 2) if v is not None else None


class MenuItemDTO(_Base):
    platform: Platform
    restaurant_id: str
    menu_category: str | None = None
    menu_name: str
    price: Decimal
    discount: Decimal | None = None
    final_price: Decimal
    is_bestseller: bool = False
    is_promo: bool = False
    image_url: str | None = None
    scraped_at: datetime = Field(default_factory=datetime.utcnow)


class PromotionDTO(_Base):
    platform: Platform
    restaurant_id: str
    promo_title: str
    promo_type: PromoType
    promo_percentage: Annotated[float, Field(ge=0, le=100)] | None = None
    promo_conditions: str | None = None
    valid_from: datetime | None = None
    valid_until: datetime | None = None
    scraped_at: datetime = Field(default_factory=datetime.utcnow)


class ReviewDTO(_Base):
    platform: Platform
    restaurant_id: str
    reviewer: str | None = None
    rating: Annotated[float, Field(ge=0, le=5)]
    comment: str | None = None
    posted_at: datetime | None = None
    scraped_at: datetime = Field(default_factory=datetime.utcnow)
