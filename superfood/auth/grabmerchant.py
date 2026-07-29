"""GrabMerchant Insights (merchant.grab.com) authenticator.

Login UX:
  1. Merchant goes to ``https://merchant.grab.com/login``.
  2. Enters merchant ID (``IDGFSTI...``) + password.
  3. SMS OTP step (configurable per merchant).
  4. ``GMID``, ``gmsess`` cookies issued; a short-lived ``Authorization``
     bearer is also placed in localStorage for the SPA.

Implementation notes:
  - Captcha step (Geetest 4) appears on ~10% of attempts; this scaffold
    surfaces it to the operator via a screenshot for manual solve.
  - Refresh: ``POST /v1/auth/refresh`` with the long-lived ``rmid`` cookie.
"""
from __future__ import annotations

from datetime import UTC, datetime, timedelta

from superfood.auth.base import (
    AuthenticatorRegistry,
    MerchantAuthenticator,
    MerchantSession,
)
from superfood.core.browser import StealthBrowser
from superfood.utils.logging import logger


@AuthenticatorRegistry.register("grabfood")
class GrabMerchantAuthenticator(MerchantAuthenticator):
    platform = "grabfood"
    portal_name = "GrabMerchant"
    login_url = "https://merchant.grab.com/login"
    refresh_url = "https://merchant.grab.com/v1/auth/refresh"

    def __init__(self, *, captcha_timeout_sec: int = 180) -> None:
        self._captcha_timeout = captcha_timeout_sec
        self._browser = StealthBrowser(headless=False)

    async def login(self, handle: str, secret: str) -> MerchantSession:
        async with self._browser.page() as page:
            await page.goto(self.login_url, wait_until="domcontentloaded")
            await page.fill('input[name="merchantID"]', handle)
            await page.fill('input[name="password"]', secret)
            await page.click('button[type="submit"]')

            # Geetest captcha may appear; pause and screenshot for operator visibility.
            try:
                await page.wait_for_selector(
                    "iframe[src*='geetest']", timeout=5_000
                )
                logger.warning("auth.grabmerchant.captcha_visible", handle=handle)
                await page.screenshot(path="/tmp/grabmerchant-captcha.png")
                await page.wait_for_url(
                    "**/dashboard**", timeout=self._captcha_timeout * 1000
                )
            except Exception:
                # No captcha — straight through.
                await page.wait_for_url("**/dashboard**", timeout=60_000)

            cookies = {c["name"]: c["value"] for c in await page.context.cookies()}
            return MerchantSession(
                cookies=cookies,
                headers={"User-Agent": await page.evaluate("() => navigator.userAgent")},
                expires_at=datetime.now(UTC) + timedelta(hours=8),
            )

    async def refresh_session(self, stored: MerchantSession) -> MerchantSession:
        import httpx

        async with httpx.AsyncClient(
            cookies=stored.cookies, headers=stored.headers, timeout=15
        ) as client:
            r = await client.post(self.refresh_url)
            r.raise_for_status()
            new_cookies = dict(stored.cookies)
            new_cookies.update({c.name: c.value for c in r.cookies.jar})
            return MerchantSession(
                cookies=new_cookies,
                headers=stored.headers,
                expires_at=datetime.now(UTC) + timedelta(hours=8),
            )
