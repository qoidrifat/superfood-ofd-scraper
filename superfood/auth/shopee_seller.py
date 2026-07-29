"""Shopee Seller Center (seller.shopee.co.id) authenticator.

This is the *only* viable lane for ShopeeFood Indonesia data after the
public ``shopeefood.co.id`` domain was decommissioned.

Login UX:
  1. Merchant goes to ``https://seller.shopee.co.id/account/signin``.
  2. Login by phone or email + password.
  3. SMS OTP / WhatsApp OTP / authenticator-app TOTP — Shopee picks
     stochastically per attempt.
  4. ``SPC_U``, ``SPC_F``, ``SPC_SI`` cookies issued; ``X-CSRFToken`` header
     required on subsequent XHR calls.

Implementation notes:
  - 2FA flow surfaced to the operator via a structured event so they can pipe
    it into a TOTP-enabled secret manager (e.g. SuperFood-internal Vault).
  - Refresh: long-lived ``SPC_R`` cookie + ``GET /api/v3/account/get_user_info``
    rolls the session.
  - Anti-bot: Shopee runs additional bot detection on Seller Center, but
    authenticated traffic is treated significantly more leniently than public
    ``shopee.co.id`` browsing.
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


@AuthenticatorRegistry.register("shopeefood")
class ShopeeSellerAuthenticator(MerchantAuthenticator):
    platform = "shopeefood"
    portal_name = "Shopee Seller Center"
    login_url = "https://seller.shopee.co.id/account/signin"
    me_url = "https://seller.shopee.co.id/api/v3/account/get_user_info"

    def __init__(self, *, otp_timeout_sec: int = 300) -> None:
        self._otp_timeout = otp_timeout_sec
        self._browser = StealthBrowser(headless=False)

    async def login(self, handle: str, secret: str) -> MerchantSession:
        async with self._browser.page() as page:
            await page.goto(self.login_url, wait_until="domcontentloaded")
            # Shopee shows phone/email/username in one field.
            await page.fill('input[name="loginKey"]', handle)
            await page.fill('input[name="password"]', secret)
            await page.click('button[type="submit"]')

            # 2FA step — surface to operator.
            logger.info(
                "auth.shopee_seller.2fa_pending",
                handle=handle,
                timeout_sec=self._otp_timeout,
            )
            await page.wait_for_url(
                "**/portal/**", timeout=self._otp_timeout * 1000
            )

            cookies = {c["name"]: c["value"] for c in await page.context.cookies()}
            csrf = cookies.get("CSRFToken") or cookies.get("X-CSRFToken")
            headers = {
                "User-Agent": await page.evaluate("() => navigator.userAgent"),
            }
            if csrf:
                headers["X-CSRFToken"] = csrf
            return MerchantSession(
                cookies=cookies,
                headers=headers,
                expires_at=datetime.now(UTC) + timedelta(hours=24),
            )

    async def refresh_session(self, stored: MerchantSession) -> MerchantSession:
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
                expires_at=datetime.now(UTC) + timedelta(hours=24),
            )
