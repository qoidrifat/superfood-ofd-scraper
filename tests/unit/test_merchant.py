"""Merchant onboarding & TOTP vault tests.

Note: Basic credential vault round-trip tests (encrypt/decrypt credential,
session, wrong key) are in ``test_vault.py``. This file covers TOTP-specific
functionality and authenticator registry resolution.
"""
from __future__ import annotations

import pytest
from cryptography.fernet import Fernet

from superfood.auth.vault import CredentialVault, TOTPSeed


@pytest.fixture
def vault() -> CredentialVault:
    return CredentialVault(key=Fernet.generate_key())


# ── TOTP Vault Tests ───────────────────────────────────────────────────────────

class TestTOTPSeed:
    """TOTP seed encryption/decryption + RFC 6238 code generation."""

    def test_totp_seed_round_trip(self, vault: CredentialVault) -> None:
        original = TOTPSeed(label="Shopee Seller Center", seed="JBSWY3DPEHPK3PXP")
        blob = vault.encrypt_totp_seed(original)
        assert isinstance(blob, bytes)
        assert b"JBSWY3" not in blob  # encrypted, not encoded

        decrypted = vault.decrypt_totp_seed(blob)
        assert decrypted == original
        assert decrypted.label == "Shopee Seller Center"
        assert decrypted.seed == "JBSWY3DPEHPK3PXP"

    def test_totp_seed_different_keys(self) -> None:
        a = CredentialVault(key=Fernet.generate_key())
        b = CredentialVault(key=Fernet.generate_key())

        original = TOTPSeed(label="Test", seed="JBSWY3DPEHPK3PXP")
        blob = a.encrypt_totp_seed(original)

        with pytest.raises(RuntimeError):
            b.decrypt_totp_seed(blob)

    def test_totp_code_format(self, vault: CredentialVault) -> None:
        """Verify TOTP code is a 6-digit string."""
        code = vault.generate_totp_code("JBSWY3DPEHPK3PXP")
        assert len(code) == 6
        assert code.isdigit()

    def test_totp_code_deterministic_in_same_window(self, vault: CredentialVault) -> None:
        """Same seed + same time window = same code."""
        code1 = vault.generate_totp_code("JBSWY3DPEHPK3PXP")
        code2 = vault.generate_totp_code("JBSWY3DPEHPK3PXP")
        assert code1 == code2

    def test_totp_code_changes_with_different_seeds(self, vault: CredentialVault) -> None:
        code1 = vault.generate_totp_code("JBSWY3DPEHPK3PXP")
        code2 = vault.generate_totp_code("GEZDGNBVGY3TQOJQ")
        assert code1 != code2

    def test_totp_code_verification_valid(self, vault: CredentialVault) -> None:
        """Verify that a generated code passes verification with drift window."""
        seed = "JBSWY3DPEHPK3PXP"
        code = vault.generate_totp_code(seed)
        assert vault.verify_totp_code(seed, code, window=1)

    def test_totp_code_verification_invalid(self, vault: CredentialVault) -> None:
        """Random 6-digit code should (overwhelmingly likely) fail."""
        assert not vault.verify_totp_code("JBSWY3DPEHPK3PXP", "000000", window=1)

    def test_totp_code_with_drift(self, vault: CredentialVault) -> None:
        """Generate code with clock drift, verify with matching window."""
        seed = "JBSWY3DPEHPK3PXP"
        future_code = vault.generate_totp_code(seed, drift_seconds=60)
        assert vault.verify_totp_code(seed, future_code, window=3)


# ── Authenticator Registry Tests ──────────────────────────────────────────────

class TestAuthenticatorRegistry:
    """Verify all three merchant platforms have registered authenticators."""

    def test_registry_resolves_all_platforms(self) -> None:
        from superfood.auth.base import AuthenticatorRegistry

        for platform in ("gofood", "grabfood", "shopeefood"):
            klass = AuthenticatorRegistry.get(platform)
            assert klass is not None
            assert hasattr(klass, "login")
            assert hasattr(klass, "refresh_session")
            assert klass.login_url.startswith("https://")

    def test_registry_unknown_platform_raises(self) -> None:
        from superfood.auth.base import AuthenticatorRegistry

        with pytest.raises(ValueError, match="No authenticator registered"):
            AuthenticatorRegistry.get("nonexistent_platform")

    def test_registry_platforms_have_unique_login_urls(self) -> None:
        from superfood.auth.base import AuthenticatorRegistry

        urls = set()
        for platform in ("gofood", "grabfood", "shopeefood"):
            klass = AuthenticatorRegistry.get(platform)
            urls.add(klass.login_url)
        assert len(urls) == 3, "Each platform must have a unique login URL"
