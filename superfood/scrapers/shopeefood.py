"""ShopeeFood scraper.

ShopeeFood is the most aggressive of the three with anti-bot. We always go
through Playwright with stealth + residential proxies, and treat any 403 as
TransientScrapeError so the retry+rotation kicks in.
"""
from __future__ import annotations

from collections.abc import AsyncIterator

from superfood.core.base_scraper import BaseScraper, TransientScrapeError
from superfood.core.browser import StealthBrowser
from superfood.parsers.clean import parse_idr, parse_rating, parse_review_count
from superfood.parsers.schemas import (
    MenuItemDTO,
    Platform,
    PromotionDTO,
    RestaurantDTO,
)

LISTING_URL = "https://shopeefood.co.id/{city}/restaurants"


class ShopeeFoodScraper(BaseScraper):
    platform = Platform.SHOPEEFOOD.value

    def __init__(self, city: str) -> None:
        super().__init__(city)
        self._browser = StealthBrowser()

    async def discover_restaurants(self) -> AsyncIterator[RestaurantDTO]:
        url = LISTING_URL.format(city=self.city.lower())
        captured: list[dict] = []

        async with self._browser.page() as page:
            async def _on_response(resp):  # type: ignore[no-untyped-def]
                if "/api/v1/delivery/get_list_restaurants" in resp.url:
                    if resp.status == 403:
                        raise TransientScrapeError("ShopeeFood 403 — rotate proxy")
                    if resp.status == 200:
                        try:
                            captured.append(await resp.json())
                        except Exception:  # noqa: BLE001
                            pass

            page.on("response", _on_response)
            await page.goto(url, wait_until="networkidle", timeout=45_000)
            for _ in range(15):
                await page.mouse.wheel(0, 3500)
                await page.wait_for_timeout(900)

        for payload in captured:
            await self._archive_raw("discover", payload)
            for r in payload.get("reply", {}).get("delivery_infos", []):
                yield RestaurantDTO(
                    platform=Platform.SHOPEEFOOD,
                    restaurant_id=str(r["delivery_id"]),
                    restaurant_name=r["name"],
                    city=self.city,
                    location_lat=r.get("latitude"),
                    location_lng=r.get("longitude"),
                    category=r.get("cuisine"),
                    rating=parse_rating(str(r.get("avg_rating") or "")),
                    total_reviews=parse_review_count(str(r.get("total_review") or "")),
                    delivery_fee=parse_idr(r.get("delivery_fee_display")),
                    estimated_delivery_time=r.get("delivery_time"),
                    url=r.get("url"),
                )

    async def fetch_menu(self, restaurant: RestaurantDTO) -> AsyncIterator[MenuItemDTO]:
        # ShopeeFood requires the menu page to be opened in browser to mint a token.
        async with self._browser.page() as page:
            captured: list[dict] = []

            async def _on_response(resp):  # type: ignore[no-untyped-def]
                if "/api/v1/menu/get_detail" in resp.url and resp.status == 200:
                    try:
                        captured.append(await resp.json())
                    except Exception:  # noqa: BLE001
                        pass

            page.on("response", _on_response)
            await page.goto(restaurant.url or "", wait_until="networkidle", timeout=45_000)

        for payload in captured:
            await self._archive_raw("menu", payload, restaurant_id=restaurant.restaurant_id)
            menu = payload.get("reply", {}).get("menu_infos", [])
            for cat in menu:
                for item in cat.get("dishes", []):
                    price = parse_idr(str(item.get("price", {}).get("text"))) or 0
                    discount_price = parse_idr(
                        str(item.get("discount_price", {}).get("text") or "")
                    )
                    final = discount_price or price
                    yield MenuItemDTO(
                        platform=Platform.SHOPEEFOOD,
                        restaurant_id=restaurant.restaurant_id,
                        menu_category=cat.get("dish_type_name"),
                        menu_name=item["name"],
                        price=price,
                        discount=(price - final) if discount_price else None,
                        final_price=final,
                        is_bestseller=item.get("is_bestseller", False),
                        is_promo=bool(discount_price),
                        image_url=item.get("photos", [{}])[0].get("value"),
                    )

    async def fetch_promotions(
        self, restaurant: RestaurantDTO
    ) -> AsyncIterator[PromotionDTO]:
        """ShopeeFood embeds promos in the listing payload.

        Returns an empty iterator — promotions are not extracted from the
        ShopeeFood API via this lane. The merchant-opt-in scraper
        (ShopeeSellerScraper) handles promotions from Seller Center.
        """
        return
        yield  # type: ignore[unreachable]
