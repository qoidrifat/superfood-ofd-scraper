"""Platform-specific scrapers — registered by name for the Celery dispatcher."""
from __future__ import annotations

from superfood.core.base_scraper import BaseScraper
from superfood.parsers.schemas import Platform
from superfood.scrapers.gofood import GoFoodScraper
from superfood.scrapers.grabfood import GrabFoodScraper
from superfood.scrapers.shopeefood import ShopeeFoodScraper

REGISTRY: dict[Platform, type[BaseScraper]] = {
    Platform.GOFOOD: GoFoodScraper,
    Platform.GRABFOOD: GrabFoodScraper,
    Platform.SHOPEEFOOD: ShopeeFoodScraper,
}
