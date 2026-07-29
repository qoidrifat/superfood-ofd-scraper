"""Abstract base class for merchant-portal authenticators.

Each platform subclass implements **two** flows:

1. ``login(handle, secret)``           — interactive: opens a real Playwright
   browser, fills the form, may handle 2FA / captcha. Used during onboarding.

2. ``refresh_session(stored_session)`` — headless: re-mint a session from a
   stored refresh-token / cookie set, no human in the loop. Used by the
   recurring scheduler.

Returns a :class:`MerchantSession` with cookies + headers ready for `httpx`.
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any


@dataclass
class MerchantSession:
    """The minimum a downstream merchant scraper needs to act-as the merchant."""

    cookies: dict[str, str]
    headers: dict[str, str] = field(default_factory=dict)
    expires_at: datetime | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "cookies": self.cookies,
            "headers": self.headers,
            "expires_at": self.expires_at.isoformat() if self.expires_at else None,
        }

    @classmethod
    def from_dict(cls, payload: dict[str, Any]) -> MerchantSession:
        exp = payload.get("expires_at")
        return cls(
            cookies=payload.get("cookies", {}),
            headers=payload.get("headers", {}),
            expires_at=datetime.fromisoformat(exp) if exp else None,
        )


class MerchantAuthenticator(ABC):
    """Subclasses correspond 1:1 with merchant portals."""

    platform: str          # e.g. "gofood"
    portal_name: str       # e.g. "GoBiz"
    login_url: str         # e.g. "https://gobiz.co.id/login"

    @abstractmethod
    async def login(self, handle: str, secret: str) -> MerchantSession:
        """Interactive login: opens a real browser, fills the form, may pause for 2FA."""

    @abstractmethod
    async def refresh_session(self, stored: MerchantSession) -> MerchantSession:
        """Headless re-auth using whatever long-lived material we already have."""


class AuthenticatorRegistry:
    """Lookup table from platform code → concrete authenticator class.

    Populated lazily so importing :mod:`superfood.auth` doesn't pull in
    every subclass eagerly.
    """

    _impls: dict[str, type[MerchantAuthenticator]] = {}

    @classmethod
    def register(cls, platform: str):
        def _wrap(klass: type[MerchantAuthenticator]) -> type[MerchantAuthenticator]:
            cls._impls[platform] = klass
            return klass

        return _wrap

    @classmethod
    def get(cls, platform: str) -> type[MerchantAuthenticator]:
        # Side-effect import: the concrete subclasses register themselves on import.
        import superfood.auth.gobiz  # noqa: F401
        import superfood.auth.grabmerchant  # noqa: F401
        import superfood.auth.shopee_seller  # noqa: F401

        try:
            return cls._impls[platform]
        except KeyError as e:
            raise ValueError(f"No authenticator registered for platform={platform!r}") from e
