"""Shared base for merchant-portal scrapers."""
from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import AsyncIterator

import httpx

from superfood.auth.base import MerchantSession
from superfood.parsers.schemas import (
    MenuItemDTO,
    PromotionDTO,
    RestaurantDTO,
    ReviewDTO,
)


class MerchantScraper(ABC):
    """Acts as a logged-in merchant against their own dashboard."""

    platform: str
    base_url: str

    def __init__(self, session: MerchantSession) -> None:
        self._session = session

    def _client(self) -> httpx.AsyncClient:
        return httpx.AsyncClient(
            cookies=self._session.cookies,
            headers=self._session.headers,
            base_url=self.base_url,
            timeout=30,
        )

    @abstractmethod
    async def fetch_restaurant(self) -> RestaurantDTO:
        """Pull the merchant's *own* restaurant profile."""

    @abstractmethod
    async def fetch_menu(self) -> AsyncIterator[MenuItemDTO]:
        """Pull every menu item that the merchant manages."""

    @abstractmethod
    async def fetch_promotions(self) -> AsyncIterator[PromotionDTO]:
        """Pull active promotions/campaigns owned by the merchant."""

    async def fetch_reviews(self) -> AsyncIterator[ReviewDTO]:
        """Optional — most portals expose reviews; default is no-op."""
        if False:
            yield  # type: ignore[unreachable]
        return
