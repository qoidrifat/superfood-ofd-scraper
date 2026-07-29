"""GoFood scraper.

Strategy:
  - Listing pages are React-rendered and *do* call a JSON endpoint
    (`/api/restaurants/...`) — we sniff that via Playwright route interception
    instead of parsing the DOM. Fewer selectors to break.
  - Detail/menu pages are also JSON-backed; we reuse the cookies the browser
    already set so we can hit the API directly with httpx for speed.
"""
from __future__ import annotations

from collections.abc import AsyncIterator

import httpx

from superfood.core.base_scraper import BaseScraper, TransientScrapeError
from superfood.core.browser import StealthBrowser
from superfood.parsers.clean import (
    parse_delivery_minutes,
    parse_idr,
    parse_rating,
    parse_review_count,
)
from superfood.parsers.schemas import (
    MenuItemDTO,
    Platform,
    PromotionDTO,
    PromoType,
    RestaurantDTO,
)
from superfood.utils.logging import logger

LISTING_URL = "https://gofood.co.id/{city}/restaurants"
API_BASE = "https://gofood.co.id/api"


class GoFoodScraper(BaseScraper):
    platform = Platform.GOFOOD.value

    def __init__(self, city: str) -> None:
        super().__init__(city)
        self._browser = StealthBrowser()

    # ── 1. Discovery ─────────────────────────────────────────────────────────
    async def discover_restaurants(self) -> AsyncIterator[RestaurantDTO]:
        url = LISTING_URL.format(city=self.city.lower())
        async with self._browser.page() as page:
            captured: list[dict] = []

            async def _on_response(resp):  # type: ignore[no-untyped-def]
                if "/api/restaurants" in resp.url and resp.status == 200:
                    try:
                        captured.append(await resp.json())
                    except Exception:  # noqa: BLE001
                        pass

            page.on("response", _on_response)

            try:
                await page.goto(url, wait_until="networkidle", timeout=30_000)
            except Exception as e:  # noqa: BLE001
                raise TransientScrapeError(str(e)) from e

            # Auto-scroll to trigger pagination.
            for _ in range(20):
                await page.mouse.wheel(0, 4000)
                await page.wait_for_timeout(800)

            for payload in captured:
                await self._archive_raw("discover", payload)
                for r in payload.get("data", []):
                    yield RestaurantDTO(
                        platform=Platform.GOFOOD,
                        restaurant_id=str(r["id"]),
                        restaurant_name=r["name"],
                        city=self.city,
                        location_lat=r.get("latitude"),
                        location_lng=r.get("longitude"),
                        category=", ".join(r.get("cuisines", [])) or None,
                        rating=parse_rating(str(r.get("rating") or "")),
                        total_reviews=parse_review_count(str(r.get("reviewCount") or "")),
                        delivery_fee=parse_idr(r.get("deliveryFee")),
                        estimated_delivery_time=parse_delivery_minutes(
                            r.get("estimatedDeliveryTime")
                        ),
                        url=r.get("permalink"),
                    )

    # ── 2. Menu ──────────────────────────────────────────────────────────────
    async def fetch_menu(self, restaurant: RestaurantDTO) -> AsyncIterator[MenuItemDTO]:
        async with httpx.AsyncClient(timeout=20) as client:
            try:
                resp = await client.get(
                    f"{API_BASE}/restaurants/{restaurant.restaurant_id}/menu"
                )
                resp.raise_for_status()
            except httpx.HTTPError as e:
                raise TransientScrapeError(str(e)) from e

            data = resp.json()
            await self._archive_raw("menu", data, restaurant_id=restaurant.restaurant_id)
            for category in data.get("categories", []):
                for item in category.get("items", []):
                    price = parse_idr(str(item["price"])) or 0
                    discount = parse_idr(item.get("discount"))
                    final = parse_idr(item.get("priceAfterDiscount")) or price
                    yield MenuItemDTO(
                        platform=Platform.GOFOOD,
                        restaurant_id=restaurant.restaurant_id,
                        menu_category=category.get("name"),
                        menu_name=item["name"],
                        price=price,
                        discount=discount,
                        final_price=final,
                        is_bestseller=item.get("isBestseller", False),
                        is_promo=bool(discount),
                        image_url=item.get("imageUrl"),
                    )

    # ── 3. Promotions ────────────────────────────────────────────────────────
    async def fetch_promotions(
        self, restaurant: RestaurantDTO
    ) -> AsyncIterator[PromotionDTO]:
        async with httpx.AsyncClient(timeout=20) as client:
            try:
                resp = await client.get(
                    f"{API_BASE}/restaurants/{restaurant.restaurant_id}/vouchers"
                )
                if resp.status_code == 404:
                    return
                resp.raise_for_status()
            except httpx.HTTPError as e:
                logger.warning("gofood.promo.error", err=str(e))
                return

            data = resp.json()
            await self._archive_raw("promotions", data, restaurant_id=restaurant.restaurant_id)
            for promo in data.get("vouchers", []):
                yield PromotionDTO(
                    platform=Platform.GOFOOD,
                    restaurant_id=restaurant.restaurant_id,
                    promo_title=promo["title"],
                    promo_type=PromoType(promo.get("type", "percentage")),
                    promo_percentage=promo.get("percentage"),
                    promo_conditions=promo.get("termsAndConditions"),
                )
