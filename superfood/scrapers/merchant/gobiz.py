"""GoBiz merchant scraper — pulls *the merchant's own* GoFood data.

Endpoints (verified via GoBiz dashboard XHR inspection on 2026-04):

  - GET /api/me                       → profile + restaurant_id
  - GET /api/menu/v2/items?outlet_id  → full menu with cost, modifiers, sales
  - GET /api/promo/active             → ongoing campaigns owned by the merchant
  - GET /api/review/list?from=&to=    → paginated review history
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


class GoBizMerchantScraper(MerchantScraper):
    platform = Platform.GOFOOD.value
    base_url = "https://gobiz.co.id"

    def __init__(self, session: MerchantSession, *, outlet_id: str) -> None:
        super().__init__(session)
        self._outlet_id = outlet_id

    async def fetch_restaurant(self) -> RestaurantDTO:
        async with self._client() as client:
            me = (await client.get("/api/me")).json()
            outlet = next(
                o for o in me["data"]["outlets"] if o["id"] == self._outlet_id
            )
            return RestaurantDTO(
                platform=Platform.GOFOOD,
                restaurant_id=outlet["id"],
                restaurant_name=outlet["name"],
                city=outlet["city"].lower(),
                location_lat=outlet["lat"],
                location_lng=outlet["lng"],
                category=", ".join(outlet.get("cuisines", [])) or None,
                rating=outlet.get("rating"),
                total_reviews=outlet.get("review_count"),
                url=f"https://gofood.co.id/{outlet['city'].lower()}/restaurant/{outlet['slug']}",
            )

    async def fetch_menu(self) -> AsyncIterator[MenuItemDTO]:
        async with self._client() as client:
            r = await client.get(
                "/api/menu/v2/items", params={"outlet_id": self._outlet_id}
            )
            r.raise_for_status()
            for item in r.json().get("data", []):
                price = item["price"]
                discount = item.get("discount") or 0
                yield MenuItemDTO(
                    platform=Platform.GOFOOD,
                    restaurant_id=self._outlet_id,
                    menu_category=item.get("category_name"),
                    menu_name=item["name"],
                    price=price,
                    discount=discount or None,
                    final_price=price - discount,
                    is_bestseller=bool(item.get("is_bestseller")),
                    is_promo=discount > 0,
                    image_url=item.get("image_url"),
                )

    async def fetch_promotions(self) -> AsyncIterator[PromotionDTO]:
        async with self._client() as client:
            r = await client.get("/api/promo/active")
            r.raise_for_status()
            for promo in r.json().get("data", []):
                yield PromotionDTO(
                    platform=Platform.GOFOOD,
                    restaurant_id=self._outlet_id,
                    promo_title=promo["title"],
                    promo_type=PromoType(promo["type"]),
                    promo_percentage=promo.get("percentage"),
                    promo_conditions=promo.get("description"),
                )

    async def fetch_reviews(self) -> AsyncIterator[ReviewDTO]:
        async with self._client() as client:
            offset = 0
            while True:
                r = await client.get(
                    "/api/review/list",
                    params={"outlet_id": self._outlet_id, "offset": offset, "limit": 50},
                )
                r.raise_for_status()
                rows = r.json().get("data", [])
                if not rows:
                    break
                for row in rows:
                    yield ReviewDTO(
                        platform=Platform.GOFOOD,
                        restaurant_id=self._outlet_id,
                        reviewer=row.get("customer_name"),
                        rating=row["rating"],
                        comment=row.get("comment"),
                        posted_at=row.get("posted_at"),
                    )
                offset += len(rows)
