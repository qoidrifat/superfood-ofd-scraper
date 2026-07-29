"""GrabMerchant Insights scraper — pulls the merchant's own GrabFood data.

Endpoints inferred from merchant.grab.com SPA traffic:

  - GET /v1/insights/stores              → list of outlets owned by login
  - GET /v1/menu/{merchantID}            → menu with sales velocity
  - GET /v1/promotions?status=ACTIVE     → active campaigns
  - GET /v1/reviews?merchantID=&start=   → review history with replies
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


class GrabMerchantInsightsScraper(MerchantScraper):
    platform = Platform.GRABFOOD.value
    base_url = "https://merchant.grab.com"

    def __init__(self, session: MerchantSession, *, merchant_id: str) -> None:
        super().__init__(session)
        self._merchant_id = merchant_id

    async def fetch_restaurant(self) -> RestaurantDTO:
        async with self._client() as client:
            r = await client.get("/v1/insights/stores")
            r.raise_for_status()
            store = next(
                s for s in r.json()["stores"] if s["merchantID"] == self._merchant_id
            )
            return RestaurantDTO(
                platform=Platform.GRABFOOD,
                restaurant_id=store["merchantID"],
                restaurant_name=store["name"],
                city=store["city"].lower(),
                location_lat=store["latitude"],
                location_lng=store["longitude"],
                category=", ".join(store.get("cuisine", [])) or None,
                rating=store.get("rating"),
                total_reviews=store.get("voteCount"),
                url=f"https://food.grab.com/id/id/restaurant/-/{store['merchantID']}",
            )

    async def fetch_menu(self) -> AsyncIterator[MenuItemDTO]:
        async with self._client() as client:
            r = await client.get(f"/v1/menu/{self._merchant_id}")
            r.raise_for_status()
            for cat in r.json().get("categories", []):
                for item in cat.get("items", []):
                    yield MenuItemDTO(
                        platform=Platform.GRABFOOD,
                        restaurant_id=self._merchant_id,
                        menu_category=cat["name"],
                        menu_name=item["name"],
                        price=item["price"],
                        discount=item.get("discount") or None,
                        final_price=item.get("discountedPrice", item["price"]),
                        is_bestseller=bool(item.get("isBestseller")),
                        is_promo=bool(item.get("discount")),
                        image_url=item.get("imageUrl"),
                    )

    async def fetch_promotions(self) -> AsyncIterator[PromotionDTO]:
        async with self._client() as client:
            r = await client.get("/v1/promotions", params={"status": "ACTIVE"})
            r.raise_for_status()
            for promo in r.json().get("promotions", []):
                yield PromotionDTO(
                    platform=Platform.GRABFOOD,
                    restaurant_id=self._merchant_id,
                    promo_title=promo["name"],
                    promo_type=PromoType(promo.get("type", "percentage")),
                    promo_percentage=promo.get("discountPercentage"),
                    promo_conditions=promo.get("description"),
                )

    async def fetch_reviews(self) -> AsyncIterator[ReviewDTO]:
        async with self._client() as client:
            page = 1
            while True:
                r = await client.get(
                    "/v1/reviews",
                    params={"merchantID": self._merchant_id, "page": page},
                )
                r.raise_for_status()
                rows = r.json().get("reviews", [])
                if not rows:
                    break
                for row in rows:
                    yield ReviewDTO(
                        platform=Platform.GRABFOOD,
                        restaurant_id=self._merchant_id,
                        reviewer=row.get("customerName"),
                        rating=row["rating"],
                        comment=row.get("comment"),
                        posted_at=row.get("createdAt"),
                    )
                page += 1
