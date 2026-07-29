"""Merchant-opt-in authentication.

This module is the *legal & sustainable* counterpart to the public scrapers.
Instead of scraping public listing pages from the outside, each restaurant
authenticates SuperFood (one time, OAuth-style) to act on their behalf
against their own merchant portal:

  - GoBiz                 (gobiz.co.id)            → GoFood data
  - GrabMerchant Insights (merchant.grab.com)      → GrabFood data
  - Shopee Seller Center  (seller.shopee.co.id)    → ShopeeFood data

Why this lane wins over public scraping:
  - Legal: the restaurant *owns* the data and consents to delegation.
  - Reliable: merchant portals don't run aggressive WAFs against authed users.
  - Richer data: order count, GMV, customer demographics, ratings breakdown
    that the public listing pages don't expose.

Architectural shape:
  - `vault.CredentialVault`        — Fernet-encrypted credential store.
  - `base.MerchantAuthenticator`   — abstract login flow contract.
  - one subclass per platform under `superfood/auth/{gobiz,grabmerchant,shopee_seller}.py`
"""
from superfood.auth.base import (
    AuthenticatorRegistry,
    MerchantAuthenticator,
    MerchantSession,
)
from superfood.auth.vault import CredentialVault

__all__ = [
    "AuthenticatorRegistry",
    "CredentialVault",
    "MerchantAuthenticator",
    "MerchantSession",
]
