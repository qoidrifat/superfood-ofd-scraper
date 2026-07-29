"""Abstract base class every platform scraper must implement.

The contract is intentionally narrow: each scraper is a *generator of pydantic models*
that the pipeline persists. This keeps the scrapers stateless and trivially
parallelizable across Celery workers.

Circuit Breaker
---------------
Every scraper method automatically checks the :class:`CircuitBreaker` before
making network requests. If the circuit is open for a platform, a
:class:`CircuitBreakerOpenError` is raised and the scraper aborts early —
no point hammering a platform that's already returning errors.

Domain Concurrency
------------------
The :class:`DomainConcurrency` limiter enforces the
``MAX_CONCURRENCY_PER_DOMAIN`` setting so that even with many Celery workers,
each platform gets at most N concurrent in-flight requests.
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import AsyncIterator

from tenacity import (
    AsyncRetrying,
    retry_if_exception_type,
    stop_after_attempt,
    wait_exponential_jitter,
)

from superfood.core.circuit_breaker import circuit_breaker, domain_concurrency
from typing import Any

from superfood.exporters.archive import archiver
from superfood.parsers.schemas import (
    MenuItemDTO,
    PromotionDTO,
    RestaurantDTO,
    ReviewDTO,
)
from superfood.utils.logging import logger


class TransientScrapeError(Exception):
    """Raised for HTTP 429 / 5xx / proxy timeouts — safe to retry."""


class PermanentScrapeError(Exception):
    """Raised when content shape is invalid; do NOT retry."""


def retrying() -> AsyncRetrying:
    return AsyncRetrying(
        retry=retry_if_exception_type(TransientScrapeError),
        wait=wait_exponential_jitter(initial=2, max=60),
        stop=stop_after_attempt(5),
        reraise=True,
    )


class BaseScraper(ABC):
    platform: str  # set by subclasses, e.g. "gofood"

    def __init__(self, city: str) -> None:
        self.city = city
        self._raw = archiver

    async def _archive_raw(
        self,
        operation: str,
        payload: Any,
        *,
        restaurant_id: str | None = None,
    ) -> None:
        """Convenience: archive a raw JSON payload for this scraper's platform + city.

        Silently no-ops if ``raw_archive_enabled`` is ``False``.
        """
        await self._raw.archive(
            self.platform,
            operation,
            payload,
            restaurant_id=restaurant_id,
            city=self.city,
        )

    def _check_circuit_breaker(self) -> None:
        """Check if the circuit breaker allows scraping this platform."""
        circuit_breaker.check(self.platform)

    def _record_failure(self) -> None:
        """Record a transient failure for this platform."""
        just_opened = circuit_breaker.record_failure(self.platform)
        if just_opened:
            logger.error(
                "scraper.circuit_opened",
                platform=self.platform,
                message=(
                    f"Circuit breaker opened for '{self.platform}' — "
                    f"scraping paused for cooldown."
                ),
            )

    def _record_success(self) -> None:
        """Reset the failure counter on success."""
        circuit_breaker.record_success(self.platform)

    @abstractmethod
    async def discover_restaurants(self) -> AsyncIterator[RestaurantDTO]:
        """Yield restaurant *summaries* by paginating the listing pages."""

    @abstractmethod
    async def fetch_menu(self, restaurant: RestaurantDTO) -> AsyncIterator[MenuItemDTO]:
        """Yield every menu item for a restaurant."""

    @abstractmethod
    async def fetch_promotions(
        self, restaurant: RestaurantDTO
    ) -> AsyncIterator[PromotionDTO]:
        """Yield active promotions/banners for a restaurant."""

    async def fetch_reviews(
        self, restaurant: RestaurantDTO
    ) -> AsyncIterator[ReviewDTO]:
        """Optional — default is no-op so platforms without public reviews still work."""
        if False:
            yield  # type: ignore[unreachable]
        return

    async def scrape_one(
        self, restaurant: RestaurantDTO
    ) -> tuple[RestaurantDTO, list[MenuItemDTO], list[PromotionDTO], list[ReviewDTO]]:
        """Convenience: fetch everything for a single restaurant with retries.

        The circuit breaker is checked once at the start. If the platform is
        already in a failure state, the entire batch fails fast without
        making any network requests.

        On success the failure counter is reset; on failure after all retries
        are exhausted the counter is incremented and the circuit may open.

        Domain concurrency is enforced via ``MAX_CONCURRENCY_PER_DOMAIN`` —
        the semaphore is acquired before any HTTP request and released after.
        """
        self._check_circuit_breaker()
        await domain_concurrency.acquire(self.platform)
        try:
            menus: list[MenuItemDTO] = []
            promos: list[PromotionDTO] = []
            reviews: list[ReviewDTO] = []
            try:
                async for attempt in retrying():
                    with attempt:
                        menus = [m async for m in self.fetch_menu(restaurant)]
                        promos = [p async for p in self.fetch_promotions(restaurant)]
                        reviews = [r async for r in self.fetch_reviews(restaurant)]
            except TransientScrapeError:
                self._record_failure()
                raise
            else:
                self._record_success()
        finally:
            domain_concurrency.release(self.platform)
        logger.info(
            "scrape.restaurant.done",
            platform=self.platform,
            restaurant_id=restaurant.restaurant_id,
            menus=len(menus),
            promos=len(promos),
            reviews=len(reviews),
        )
        return restaurant, menus, promos, reviews
