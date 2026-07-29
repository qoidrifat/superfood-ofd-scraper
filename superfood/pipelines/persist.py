"""Persistence pipeline: DTOs → SQLAlchemy upserts.

Two key behaviors:
  1. Restaurants are upserted on (platform, restaurant_id) so re-running the
     scraper updates last_seen_at + mutable fields without duplicating rows.
  2. Menus are stored as immutable *snapshots* keyed by a fingerprint
     (sha256 of normalized name + category) plus captured_at. This gives us a
     time-series — perfect for tracking price/promo changes over time.
"""
from __future__ import annotations

import hashlib
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert as pg_insert

from superfood.models import MenuItem, Promotion, Restaurant, Review
from superfood.models.session import db_session
from superfood.parsers.schemas import (
    MenuItemDTO,
    PromotionDTO,
    RestaurantDTO,
    ReviewDTO,
)
from superfood.utils.logging import logger


def _fingerprint(menu: MenuItemDTO) -> str:
    raw = f"{menu.menu_category or ''}|{menu.menu_name}".strip().lower()
    return hashlib.sha256(raw.encode()).hexdigest()


def _upsert_restaurant_in_session(s: Session, dto: RestaurantDTO) -> int:
    """Upsert restaurant within an existing session transaction."""
    stmt = (
        pg_insert(Restaurant)
        .values(
            platform=dto.platform.value,
            restaurant_id=dto.restaurant_id,
            restaurant_name=dto.restaurant_name,
            city=dto.city,
            location_lat=dto.location_lat,
            location_lng=dto.location_lng,
            category=dto.category,
            rating=dto.rating,
            total_reviews=dto.total_reviews,
            delivery_fee=dto.delivery_fee,
            estimated_delivery_time=dto.estimated_delivery_time,
            url=dto.url,
            last_seen_at=datetime.now(UTC),
        )
        .on_conflict_do_update(
            constraint="uq_platform_rid",
            set_={
                "restaurant_name": dto.restaurant_name,
                "rating": dto.rating,
                "total_reviews": dto.total_reviews,
                "delivery_fee": dto.delivery_fee,
                "estimated_delivery_time": dto.estimated_delivery_time,
                "last_seen_at": datetime.now(UTC),
            },
        )
        .returning(Restaurant.id)
    )
    pk = s.execute(stmt).scalar_one()
    logger.debug("persist.restaurant", platform=dto.platform.value, pk=pk)
    return pk


def upsert_restaurant(dto: RestaurantDTO) -> int:
    """Returns the surrogate `restaurants.id`.

    Note: For atomic multi-table operations, prefer using the
    `persist_all` function which wraps everything in a single transaction.
    """
    with db_session() as s:
        return _upsert_restaurant_in_session(s, dto)


def _insert_menus_in_session(s: Session, restaurant_pk: int, menus: list[MenuItemDTO]) -> int:
    if not menus:
        return 0
    rows = [
        {
            "restaurant_pk": restaurant_pk,
            "menu_category": m.menu_category,
            "menu_name": m.menu_name,
            "price": m.price,
            "discount": m.discount,
            "final_price": m.final_price,
            "is_bestseller": m.is_bestseller,
            "is_promo": m.is_promo,
            "image_url": m.image_url,
            "fingerprint": _fingerprint(m),
        }
        for m in menus
    ]
    stmt = pg_insert(MenuItem).values(rows).on_conflict_do_nothing(
        constraint="uq_menu_snapshot"
    )
    s.execute(stmt)
    return len(rows)


def insert_menus(restaurant_pk: int, menus: list[MenuItemDTO]) -> int:
    if not menus:
        return 0
    with db_session() as s:
        return _insert_menus_in_session(s, restaurant_pk, menus)


def _insert_promotions_in_session(s: Session, restaurant_pk: int, promos: list[PromotionDTO]) -> int:
    if not promos:
        return 0
    rows = [
        {
            "restaurant_pk": restaurant_pk,
            "promo_title": p.promo_title,
            "promo_type": p.promo_type.value,
            "promo_percentage": p.promo_percentage,
            "promo_conditions": p.promo_conditions,
            "valid_from": p.valid_from,
            "valid_until": p.valid_until,
        }
        for p in promos
    ]
    # Use bulk insert — deduplication is handled by the caller.
    # In a future migration, add a unique constraint on
    # (restaurant_pk, promo_title, promo_type) and switch to
    # pg_insert(Promotion).values(rows).on_conflict_do_nothing(...)
    s.execute(pg_insert(Promotion).values(rows))
    return len(rows)


def insert_promotions(restaurant_pk: int, promos: list[PromotionDTO]) -> int:
    if not promos:
        return 0
    with db_session() as s:
        return _insert_promotions_in_session(s, restaurant_pk, promos)


def _insert_reviews_in_session(s: Session, restaurant_pk: int, reviews: list[ReviewDTO]) -> int:
    if not reviews:
        return 0
    s.add_all(
        [
            Review(
                restaurant_pk=restaurant_pk,
                reviewer=r.reviewer,
                rating=r.rating,
                comment=r.comment,
                posted_at=r.posted_at,
            )
            for r in reviews
        ]
    )
    return len(reviews)


def insert_reviews(restaurant_pk: int, reviews: list[ReviewDTO]) -> int:
    if not reviews:
        return 0
    with db_session() as s:
        return _insert_reviews_in_session(s, restaurant_pk, reviews)


def persist_all(
    dto: RestaurantDTO,
    menus: list[MenuItemDTO],
    promos: list[PromotionDTO],
    reviews: list[ReviewDTO],
) -> dict[str, int]:
    """Atomically persist a restaurant with all its data in a single transaction.

    This is the recommended entry point for scrapers — it wraps all operations
    in one DB session/transaction for atomicity and performance.
    (The db_session context manager handles commit/rollback automatically.)
    """
    with db_session() as s:
        pk = _upsert_restaurant_in_session(s, dto)
        n_menus = _insert_menus_in_session(s, pk, menus)
        n_promos = _insert_promotions_in_session(s, pk, promos)
        n_reviews = _insert_reviews_in_session(s, pk, reviews)
    return {"pk": pk, "menus": n_menus, "promotions": n_promos, "reviews": n_reviews}


def restaurant_pk_for(platform: str, restaurant_id: str) -> int | None:
    with db_session() as s:
        return s.execute(
            select(Restaurant.id).where(
                Restaurant.platform == platform,
                Restaurant.restaurant_id == restaurant_id,
            )
        ).scalar_one_or_none()
