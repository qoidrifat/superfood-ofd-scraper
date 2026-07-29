"""Anti-bot helpers: proxy rotation, UA rotation, randomized delays, fingerprint masking."""
from __future__ import annotations

import asyncio
import random
from dataclasses import dataclass
from pathlib import Path

from superfood.utils.config import get_settings


@dataclass(frozen=True)
class ProxyEndpoint:
    url: str
    country: str = "ID"


class ProxyPool:
    """Round-robin proxy pool. In production point this at Bright Data / Smartproxy
    rotating-session endpoints — each request gets a fresh exit IP automatically."""

    def __init__(self, endpoints: list[ProxyEndpoint] | None = None) -> None:
        settings = get_settings()
        if endpoints is None and settings.proxy_pool_url:
            endpoints = [ProxyEndpoint(settings.proxy_pool_url, settings.proxy_country)]
        self._endpoints = endpoints or []
        self._idx = 0

    def next(self) -> ProxyEndpoint | None:
        if not self._endpoints:
            return None
        ep = self._endpoints[self._idx % len(self._endpoints)]
        self._idx += 1
        return ep


class UserAgentPool:
    """Random User-Agent picker backed by a flat-file list."""

    def __init__(self, path: Path | None = None) -> None:
        path = path or get_settings().user_agent_pool_path
        self._agents = [
            line.strip() for line in path.read_text().splitlines() if line.strip()
        ]
        if not self._agents:
            raise RuntimeError(f"User-Agent pool {path} is empty")

    def random(self) -> str:
        return random.choice(self._agents)  # noqa: S311 — not security-sensitive


async def jittered_delay() -> None:
    """Sleep a random amount between MIN_DELAY_MS and MAX_DELAY_MS to mimic a human."""
    settings = get_settings()
    ms = random.uniform(settings.min_delay_ms, settings.max_delay_ms)  # noqa: S311
    await asyncio.sleep(ms / 1000.0)


# Stealth JS injected into every Playwright context to mask Chromium fingerprints.
# (kept short; for production use `playwright-stealth` which patches ~30 properties)
STEALTH_INIT_SCRIPT = """
Object.defineProperty(navigator, 'webdriver', { get: () => undefined });
Object.defineProperty(navigator, 'languages', { get: () => ['id-ID', 'id', 'en-US', 'en'] });
Object.defineProperty(navigator, 'plugins', { get: () => [1, 2, 3, 4, 5] });
window.chrome = { runtime: {} };
"""
