"""Symmetric-encrypted credential vault using Fernet (AES-128-CBC + HMAC).

Supports:
- Password and OTP-seed encryption/decryption
- Session token (cookies + headers) encryption/decryption
- TOTP code generation from stored OTP seeds

Production hardening checklist:
  - The Fernet key MUST come from a managed KMS (AWS KMS / GCP KMS / HashiCorp Vault),
    not from a static `.env` file. The `.env` value here is a development default.
  - Rotate the key periodically; `Fernet.MultiFernet` makes graceful rotation easy.
  - Audit-log every `get`/`store` call (we already emit a structured log line
    via `loguru` on each access).
  - Restrict DB row-level access so only the scraper service identity can
    SELECT `merchant_accounts.encrypted_secret`.
"""
from __future__ import annotations

import hmac
import json
import time
from base64 import b32decode
from dataclasses import dataclass
from struct import pack
from typing import Any

from cryptography.fernet import Fernet, InvalidToken

from superfood.utils.config import get_settings
from superfood.utils.logging import logger


@dataclass(frozen=True)
class StoredCredential:
    handle: str
    secret: str  # password / OTP-seed / refresh-token, depending on platform


@dataclass(frozen=True)
class TOTPSeed:
    """A TOTP seed for authenticator-app based 2FA."""

    label: str  # e.g. "Shopee Seller Center"
    seed: str   # Base32-encoded seed


class CredentialVault:
    """Encrypts/decrypts merchant credentials with Fernet.

    Also generates TOTP codes from stored OTP seeds for automated 2FA handling.
    """

    def __init__(self, key: bytes | str | None = None) -> None:
        if key is None:
            key = get_settings().vault_key
        if not key:
            raise RuntimeError(
                "VAULT_KEY is empty. Generate one with `python -c "
                "'from cryptography.fernet import Fernet; "
                "print(Fernet.generate_key().decode())'`"
            )
        if isinstance(key, str):
            key = key.encode()
        self._fernet = Fernet(key)

    # -- credential blob -------------------------------------------------

    def encrypt_credential(self, cred: StoredCredential) -> bytes:
        payload = json.dumps({"handle": cred.handle, "secret": cred.secret}).encode()
        token = self._fernet.encrypt(payload)
        logger.info("vault.encrypt", handle=cred.handle, kind="credential")
        return token

    def decrypt_credential(self, blob: bytes) -> StoredCredential:
        try:
            payload = json.loads(self._fernet.decrypt(blob).decode())
        except InvalidToken as e:
            raise RuntimeError(
                "Failed to decrypt credential — VAULT_KEY rotated or DB row tampered with"
            ) from e
        return StoredCredential(handle=payload["handle"], secret=payload["secret"])

    # -- session blob (cookies + token) ---------------------------------

    def encrypt_session(self, session: dict[str, Any]) -> bytes:
        token = self._fernet.encrypt(json.dumps(session).encode())
        logger.debug("vault.encrypt", kind="session", keys=list(session.keys()))
        return token

    def decrypt_session(self, blob: bytes) -> dict[str, Any]:
        return json.loads(self._fernet.decrypt(blob).decode())

    # -- TOTP seed management -------------------------------------------

    def encrypt_totp_seed(self, totp: TOTPSeed) -> bytes:
        """Encrypt a TOTP seed for storage in the database."""
        payload = json.dumps({"label": totp.label, "seed": totp.seed}).encode()
        return self._fernet.encrypt(payload)

    def decrypt_totp_seed(self, blob: bytes) -> TOTPSeed:
        """Decrypt a stored TOTP seed."""
        try:
            payload = json.loads(self._fernet.decrypt(blob).decode())
        except InvalidToken as e:
            raise RuntimeError(
                "Failed to decrypt TOTP seed — VAULT_KEY rotated or DB row tampered with"
            ) from e
        return TOTPSeed(label=payload["label"], seed=payload["seed"])

    # -- TOTP code generation -------------------------------------------

    def generate_totp_code(self, seed: str, drift_seconds: int = 0) -> str:
        """Generate a TOTP (Time-based One-Time Password) code from a
        Base32-encoded seed.

        Implements RFC 6238 / RFC 4226 HOTP with 30-second time step:

            T = floor((current_unix_time + drift) / 30)
            HMAC-SHA1(seed, T) → dynamic truncation → 6-digit code

        Args:
            seed: Base32-encoded OTP seed.
            drift_seconds: Clock drift offset (default 0).

        Returns:
            6-digit TOTP code as a string.
        """
        key = b32decode(seed, casefold=True)
        counter = int((time.time() + drift_seconds) / 30)
        msg = pack(">Q", counter)
        dig = hmac.new(key, msg, "sha1").digest()
        offset = dig[-1] & 0x0F
        truncated = (
            (dig[offset] & 0x7F) << 24
            | (dig[offset + 1] & 0xFF) << 16
            | (dig[offset + 2] & 0xFF) << 8
            | (dig[offset + 3] & 0xFF)
        )
        code = truncated % 1_000_000
        return f"{code:06d}"

    def verify_totp_code(self, seed: str, code: str, window: int = 1) -> bool:
        """Verify a TOTP code allowing ``window`` steps forward/backward.

        Useful for handling clock drift between server and authenticator app.
        A window of 1 checks (-30s, 0s, +30s) = 3 attempts.
        """
        for drift in range(-window, window + 1):
            if self.generate_totp_code(seed, drift_seconds=drift * 30) == code:
                return True
        return False
