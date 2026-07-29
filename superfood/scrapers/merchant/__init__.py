"""Merchant-opt-in scrapers — act *as* the restaurant, not as a public crawler.

These siblings of the public ``superfood.scrapers.{gofood,grabfood,shopeefood}``
modules consume a :class:`~superfood.auth.MerchantSession` (cookies + headers
captured during a one-time interactive login) and pull data from the
restaurant's own merchant dashboard. The data is richer (orders, GMV,
demographics, ratings breakdown by period) and there is no anti-bot war —
authenticated merchant traffic is treated as first-class by all three platforms.

API surface mirrors the public scrapers (``RestaurantDTO``, ``MenuItemDTO``,
``PromotionDTO``, ``ReviewDTO``) so the persistence pipeline doesn't need
platform-specific branches.
"""
from superfood.scrapers.merchant.gobiz import GoBizMerchantScraper
from superfood.scrapers.merchant.grabmerchant import GrabMerchantInsightsScraper
from superfood.scrapers.merchant.shopee_seller import ShopeeSellerScraper

__all__ = [
    "GoBizMerchantScraper",
    "GrabMerchantInsightsScraper",
    "ShopeeSellerScraper",
]
