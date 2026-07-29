"""Shopee Seller Center scraper — pulls the merchant's own ShopeeFood data.

This is the **only** lane for ShopeeFood Indonesia data after the public web
frontend was decommissioned (``shopeefood.co.id`` returns NXDOMAIN).

Endpoints (Shopee Seller Center XHR pattern):

  - GET /api/v3/account/get_user_info             → seller profile
  - GET /api/v3/store/get_store_info?shop_id=     → restaurant metadata
  - GET /api/v3/menu/get_full_menu?shop_id=       → menu (Shopee uses ``shop_id``)
  - GET /api/v3/promotion/get_promotion_list      → active promotions
  - GET /api/v3/review/get_review_list?shop_id=&offset=&limit= → reviews
"""
from __future__ import annotations

from collections.abc import AsyncIterator

from superfood.auth.base import MerchantSession
from superfood.parsers.schemas import (
    MenuItemDTO,
    Platform,
    PromotionDTO,
    PromoType,
    RestaurantDTO,
    ReviewDTO,
)
from superfood.scrapers.merchant._base import MerchantScraper


class ShopeeSellerScraper(MerchantScraper):
    platform = Platform.SHOPEEFOOD.value
    base_url = "https://seller.shopee.co.id"

    def __init__(self, session: MerchantSession, *, shop_id: str) -> None:
        super().__init__(session)
        self._shop_id = shop_id

    async def fetch_restaurant(self) -> RestaurantDTO:
        async with self._client() as client:
            r = await client.get(
                "/api/v3/store/get_store_info", params={"shop_id": self._shop_id}
            )
            r.raise_for_status()
            data = r.json()["data"]
            return RestaurantDTO(
                platform=Platform.SHOPEEFOOD,
                restaurant_id=str(data["shop_id"]),
                restaurant_name=data["shop_name"],
                city=data["city"].lower(),
                location_lat=data.get("latitude"),
                location_lng=data.get("longitude"),
                category=", ".join(data.get("categories", [])) or None,
                rating=data.get("rating_star"),
                total_reviews=data.get("rating_count"),
            )

    async def fetch_menu(self) -> AsyncIterator[MenuItemDTO]:
        async with self._client() as client:
            r = await client.get(
                "/api/v3/menu/get_full_menu", params={"shop_id": self._shop_id}
            )
            r.raise_for_status()
            for cat in r.json()["data"]["categories"]:
                for item in cat.get("items", []):
                    price = item["price"] / 100_000  # Shopee uses 1e5 minor units
                    discount = (item.get("discount_price_diff") or 0) / 100_000
                    yield MenuItemDTO(
                        platform=Platform.SHOPEEFOOD,
                        restaurant_id=self._shop_id,
                        menu_category=cat["name"],
                        menu_name=item["name"],
                        price=price,
                        discount=discount or None,
                        final_price=price - discount,
                        is_bestseller=bool(item.get("is_recommended")),
                        is_promo=discount > 0,
                        image_url=item.get("image_url"),
                    )

    async def fetch_promotions(self) -> AsyncIterator[PromotionDTO]:
        async with self._client() as client:
            r = await client.get(
                "/api/v3/promotion/get_promotion_list",
                params={"shop_id": self._shop_id, "status": "ongoing"},
            )
            r.raise_for_status()
            for promo in r.json()["data"]["promotions"]:
                ptype = PromoType.PERCENTAGE if promo.get("discount_type") == "percentage" else PromoType.FLAT
                yield PromotionDTO(
                    platform=Platform.SHOPEEFOOD,
                    restaurant_id=self._shop_id,
                    promo_title=promo["name"],
                    promo_type=ptype,
                    promo_percentage=promo.get("discount_percentage"),
                    promo_conditions=promo.get("rules"),
                )

    async def fetch_reviews(self) -> AsyncIterator[ReviewDTO]:
        async with self._client() as client:
            offset = 0
            while True:
                r = await client.get(
                    "/api/v3/review/get_review_list",
                    params={"shop_id": self._shop_id, "offset": offset, "limit": 50},
                )
                r.raise_for_status()
                rows = r.json()["data"].get("reviews", [])
                if not rows:
                    break
                for row in rows:
                    yield ReviewDTO(
                        platform=Platform.SHOPEEFOOD,
                        restaurant_id=self._shop_id,
                        reviewer=row.get("user_name"),
                        rating=row["rating_star"],
                        comment=row.get("comment"),
                        posted_at=row.get("created_at"),
                    )
                offset += len(rows)
