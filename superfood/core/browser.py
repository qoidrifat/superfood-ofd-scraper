"""Playwright browser pool with stealth, proxy rotation, and randomized fingerprints."""
from __future__ import annotations

import random
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from playwright.async_api import Browser, BrowserContext, Page, async_playwright

from superfood.core.anti_bot import (
    STEALTH_INIT_SCRIPT,
    ProxyPool,
    UserAgentPool,
    jittered_delay,
)
from superfood.utils.logging import logger

# Common Indonesian-market viewport sizes — randomize to vary fingerprint.
VIEWPORTS = [
    {"width": 1366, "height": 768},
    {"width": 1440, "height": 900},
    {"width": 1536, "height": 864},
    {"width": 1920, "height": 1080},
    {"width": 414, "height": 896},  # mobile
]


class StealthBrowser:
    """Async context manager that yields a fresh, fingerprint-randomized Page."""

    def __init__(self, headless: bool = True) -> None:
        self._headless = headless
        self._proxies = ProxyPool()
        self._uas = UserAgentPool()

    @asynccontextmanager
    async def page(self, *, locale: str = "id-ID") -> AsyncIterator[Page]:
        async with async_playwright() as pw:
            proxy = self._proxies.next()
            launch_kwargs: dict = {"headless": self._headless}
            if proxy:
                launch_kwargs["proxy"] = {"server": proxy.url}
            browser: Browser = await pw.chromium.launch(**launch_kwargs)
            try:
                ctx: BrowserContext = await browser.new_context(
                    user_agent=self._uas.random(),
                    locale=locale,
                    timezone_id="Asia/Jakarta",
                    viewport=random.choice(VIEWPORTS),  # noqa: S311
                    geolocation={"latitude": -6.2088, "longitude": 106.8456},
                    permissions=["geolocation"],
                )
                await ctx.add_init_script(STEALTH_INIT_SCRIPT)
                page = await ctx.new_page()
                logger.info("browser.context.created", proxy=bool(proxy))
                yield page
            finally:
                await browser.close()
                await jittered_delay()
