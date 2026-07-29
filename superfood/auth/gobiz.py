"""GoBiz (gobiz.co.id) merchant authenticator.

Login UX (verified 2026-04, screenshot in docs/img/gobiz-login.png):
  1. Merchant lands on ``https://gobiz.co.id/`` → "Masuk".
  2. Enter phone number → SMS OTP (6 digit) → optional fingerprint / face on app.
  3. JWT issued in cookie ``goresto_session`` + bearer ``Authorization`` header
     for SPA XHR calls.

Implementation notes:
  - Requires a paused-for-OTP step. The ``login`` flow yields control to the
    operator (or to the merchant-side mobile push) and resumes once the OTP
    field is filled and the form submitted.
  - Refresh: cookie auto-rotates on every dashboard call; we just need to hit
    a benign endpoint (``/api/me``) to extend the session.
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


@AuthenticatorRegistry.register("gofood")
class GoBizAuthenticator(MerchantAuthenticator):
    platform = "gofood"
    portal_name = "GoBiz"
    login_url = "https://gobiz.co.id/login"
    me_url = "https://gobiz.co.id/api/me"

    def __init__(self, *, otp_timeout_sec: int = 300) -> None:
        self._otp_timeout = otp_timeout_sec
        self._browser = StealthBrowser(headless=False)

    async def login(self, handle: str, secret: str) -> MerchantSession:
        """`secret` for GoBiz is unused at form-fill time — OTP comes via SMS.

        We pre-fill the phone, then wait up to ``otp_timeout_sec`` seconds for
        the user (or an upstream signing service) to populate the OTP input
        and click Submit. After success, we capture cookies.
        """
        async with self._browser.page() as page:
            await page.goto(self.login_url, wait_until="domcontentloaded")
            await page.fill('input[name="phone"]', handle)
            await page.click('button[type="submit"]')
            logger.info(
                "auth.gobiz.otp_pending",
                handle=handle,
                timeout_sec=self._otp_timeout,
            )
            # Wait for the dashboard URL or a known logged-in selector.
            await page.wait_for_url(
                "**/dashboard**", timeout=self._otp_timeout * 1000
            )
            cookies = {c["name"]: c["value"] for c in await page.context.cookies()}
            return MerchantSession(
                cookies=cookies,
                headers={"User-Agent": await page.evaluate("() => navigator.userAgent")},
                expires_at=datetime.now(UTC) + timedelta(hours=12),
            )

    async def refresh_session(self, stored: MerchantSession) -> MerchantSession:
        """Cheap touch on `/api/me` to roll the session cookie forward."""
        import httpx

        async with httpx.AsyncClient(
            cookies=stored.cookies, headers=stored.headers, timeout=15
        ) as client:
            r = await client.get(self.me_url)
            r.raise_for_status()
            new_cookies = dict(stored.cookies)
            new_cookies.update({c.name: c.value for c in r.cookies.jar})
            return MerchantSession(
                cookies=new_cookies,
                headers=stored.headers,
                expires_at=datetime.now(UTC) + timedelta(hours=12),
            )
