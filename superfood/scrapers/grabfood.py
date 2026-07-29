"""GrabFood scraper.

GrabFood Indonesia ships everything through a JSON API at
`portal.grab.com/foodweb/guest/v2/...`. We use Playwright once to acquire valid
cookies, then issue subsequent requests via httpx for speed.

API verified against live captures on 2026-04-29:
  - Listing : POST /foodweb/guest/v2/search
  - Detail  : GET  /foodweb/guest/v2/merchants/{id}?latlng={lat},{lng}
  - Promotions are embedded in the detail payload under `merchant.menu.campaigns`.
"""
from __future__ import annotations

from collections.abc import AsyncIterator
from decimal import Decimal
from typing import Any

import httpx

from superfood.core.base_scraper import BaseScraper, TransientScrapeError
from superfood.core.browser import StealthBrowser
from superfood.parsers.clean import parse_idr, parse_rating, parse_review_count
from superfood.parsers.schemas import (
    MenuItemDTO,
    Platform,
    PromotionDTO,
    PromoType,
    RestaurantDTO,
)

API = "https://portal.grab.com/foodweb/guest/v2"


def _minor_to_idr(amount_in_minor: int | float | None) -> Decimal | None:
    """GrabFood prices are stored in minor units (1 IDR = 100 minor)."""
    if amount_in_minor is None:
        return None
    try:
        return Decimal(int(amount_in_minor)) / Decimal(100)
    except (TypeError, ValueError):
        return None


class GrabFoodScraper(BaseScraper):
    platform = Platform.GRABFOOD.value

    def __init__(self, city: str, *, lat: float, lng: float) -> None:
        super().__init__(city)
        self.lat, self.lng = lat, lng
        self._browser = StealthBrowser()
        self._headers: dict[str, str] = {}
        self._cookies: dict[str, str] = {}

    @classmethod
    def parse_search_payload(
        cls, payload: dict, *, city: str
    ) -> list[RestaurantDTO]:
        """Pure parser used both at runtime and in tests."""
        merchants = (payload.get("searchResult") or {}).get("searchMerchants") or []
        out: list[RestaurantDTO] = []
        for m in merchants:
            brief = m.get("merchantBrief") or {}
            edt = m.get("estimatedDeliveryTime")
            if isinstance(edt, dict):
                edt = edt.get("value")
            try:
                rest = RestaurantDTO(
                    platform=Platform.GRABFOOD,
                    restaurant_id=m["id"],
                    restaurant_name=m["address"]["name"],
                    city=city,
                    location_lat=m["latlng"]["latitude"],
                    location_lng=m["latlng"]["longitude"],
                    category=", ".join(brief.get("cuisine") or []) or None,
                    rating=parse_rating(str(brief.get("rating")))
                    if brief.get("rating") is not None
                    else None,
                    total_reviews=parse_review_count(str(brief.get("vote_count")))
                    if brief.get("vote_count") is not None
                    else None,
                    delivery_fee=parse_idr(
                        (m.get("estimatedDeliveryFee") or {}).get("displayAmount")
                    ),
                    estimated_delivery_time=edt,
                    url=f"https://food.grab.com/id/id/restaurant/-/{m['id']}",
                )
            except (KeyError, TypeError):
                continue
            out.append(rest)
        return out

    @classmethod
    def parse_menu_payload(
        cls, payload: dict, *, restaurant_id: str
    ) -> list[MenuItemDTO]:
        merchant = payload.get("merchant") or {}
        menu = merchant.get("menu") or {}
        out: list[MenuItemDTO] = []
        for cat in menu.get("categories") or []:
            cat_name = cat.get("name")
            for item in cat.get("items") or []:
                price_v2 = item.get("priceV2") or {}
                disc_v2 = item.get("discountedPriceV2") or {}
                price = _minor_to_idr(price_v2.get("amountInMinor"))
                discounted = _minor_to_idr(disc_v2.get("amountInMinor"))
                final = discounted if discounted else price
                if price is None or final is None:
                    continue
                discount = (price - final) if (discounted and discounted < price) else None
                out.append(
                    MenuItemDTO(
                        platform=Platform.GRABFOOD,
                        restaurant_id=restaurant_id,
                        menu_category=cat_name,
                        menu_name=item.get("name") or "",
                        price=price,
                        discount=discount,
                        final_price=final,
                        is_bestseller=bool(item.get("isBestseller")),
                        is_promo=bool(discounted),
                        image_url=item.get("imgHref") or item.get("imgHrefFallback"),
                    )
                )
        return out

    @classmethod
    def parse_promotions_payload(
        cls, payload: dict, *, restaurant_id: str
    ) -> list[PromotionDTO]:
        merchant = payload.get("merchant") or {}
        out: list[PromotionDTO] = []
        for camp in (merchant.get("menu") or {}).get("campaigns") or []:
            details = camp.get("tcDetails") or []
            cond = details[0] if details else None
            title = camp.get("name") or "Promo"
            ptype = PromoType.FLAT if (cond and "Rp" in cond) else PromoType.PERCENTAGE
            pct = None
            if cond and "%" in cond:
                try:
                    pct = float(cond.split("%")[0].split()[-1])
                    ptype = PromoType.PERCENTAGE
                except ValueError:
                    pct = None
            out.append(
                PromotionDTO(
                    platform=Platform.GRABFOOD,
                    restaurant_id=restaurant_id,
                    promo_title=title,
                    promo_type=ptype,
                    promo_percentage=pct,
                    promo_conditions=cond,
                )
            )
        return out

    async def _warmup(self) -> None:
        """Open the homepage so we capture valid cookies + UA."""
        async with self._browser.page() as page:
            await page.goto(
                "https://food.grab.com/id/id/restaurants",
                wait_until="domcontentloaded",
                referer="https://www.google.co.id/",
            )
            try:
                await page.wait_for_load_state("networkidle", timeout=15_000)
            except Exception:  # noqa: BLE001
                pass
            self._cookies = {c["name"]: c["value"] for c in await page.context.cookies()}
            self._headers = {
                "User-Agent": await page.evaluate("() => navigator.userAgent"),
                "Accept": "application/json",
                "Content-Type": "application/json",
                "Accept-Language": "id-ID,id;q=0.9,en;q=0.7",
                "Origin": "https://food.grab.com",
                "Referer": "https://food.grab.com/id/id/restaurants",
                "X-Country": "ID",
            }

    async def discover_restaurants(self, *, limit: int | None = None) -> AsyncIterator[RestaurantDTO]:
        if not self._headers:
            await self._warmup()

        body: dict[str, Any] = {
            "latlng": f"{self.lat},{self.lng}",
            "keyword": "",
            "offset": 0,
            "pageSize": 32,
            "countryCode": "ID",
        }

        emitted = 0
        async with httpx.AsyncClient(
            headers=self._headers, cookies=self._cookies, timeout=20
        ) as client:
            while True:
                try:
                    r = await client.post(f"{API}/search", json=body)
                    r.raise_for_status()
                except httpx.HTTPError as e:
                    raise TransientScrapeError(str(e)) from e

                data = r.json()
                await self._archive_raw("discover", data)
                page = self.parse_search_payload(data, city=self.city)
                if not page:
                    break
                for dto in page:
                    yield dto
                    emitted += 1
                    if limit is not None and emitted >= limit:
                        return
                if not (data.get("searchResult") or {}).get("hasMore"):
                    break
                body["offset"] += body["pageSize"]

    async def _fetch_merchant_detail(self, restaurant_id: str) -> dict:
        """Fetch the merchant detail payload with single-entry caching.

        Both fetch_menu and fetch_promotions need the same merchant detail
        endpoint. We cache the last-fetched payload so the second call in a
        scrape_one cycle reuses the cached data without an extra HTTP request.
        The cache holds at most one entry to prevent memory accumulation.
        """
        # Single-entry cache: check if we already have this restaurant's detail
        if (
            hasattr(self, "_last_detail_rid")
            and self._last_detail_rid == restaurant_id
            and hasattr(self, "_last_detail_payload")
        ):
            return self._last_detail_payload

        async with httpx.AsyncClient(
            headers=self._headers, cookies=self._cookies, timeout=30
        ) as client:
            try:
                r = await client.get(
                    f"{API}/merchants/{restaurant_id}",
                    params={"latlng": f"{self.lat},{self.lng}"},
                )
            except httpx.HTTPError as e:
                raise TransientScrapeError(str(e)) from e
            if r.status_code >= 500:
                raise TransientScrapeError(f"5xx for menu {restaurant_id}")
            r.raise_for_status()
            payload = r.json()
            await self._archive_raw("merchant", payload, restaurant_id=restaurant_id)
            # Cache as single entry (replaces previous restaurant's detail)
            self._last_detail_rid = restaurant_id
            self._last_detail_payload = payload
            return payload

    async def fetch_menu(self, restaurant: RestaurantDTO) -> AsyncIterator[MenuItemDTO]:
        payload = await self._fetch_merchant_detail(restaurant.restaurant_id)
        for item in self.parse_menu_payload(payload, restaurant_id=restaurant.restaurant_id):
            yield item

    async def fetch_promotions(
        self, restaurant: RestaurantDTO
    ) -> AsyncIterator[PromotionDTO]:
        payload = await self._fetch_merchant_detail(restaurant.restaurant_id)
        for promo in self.parse_promotions_payload(
            payload, restaurant_id=restaurant.restaurant_id
        ):
            yield promo
