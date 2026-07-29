"""Vault round-trip + tamper-detection tests."""
from __future__ import annotations

import pytest
from cryptography.fernet import Fernet

from superfood.auth.vault import CredentialVault, StoredCredential


@pytest.fixture
def vault() -> CredentialVault:
    return CredentialVault(key=Fernet.generate_key())


def test_credential_round_trip(vault: CredentialVault) -> None:
    cred = StoredCredential(handle="+628123456789", secret="hunter2")
    blob = vault.encrypt_credential(cred)
    assert isinstance(blob, bytes)
    assert b"hunter2" not in blob  # encrypted, not encoded
    out = vault.decrypt_credential(blob)
    assert out == cred


def test_session_round_trip(vault: CredentialVault) -> None:
    sess = {"cookies": {"goresto_session": "abc"}, "headers": {"User-Agent": "x"}}
    out = vault.decrypt_session(vault.encrypt_session(sess))
    assert out == sess


def test_decrypt_with_wrong_key_raises() -> None:
    a = CredentialVault(key=Fernet.generate_key())
    b = CredentialVault(key=Fernet.generate_key())
    blob = a.encrypt_credential(StoredCredential(handle="h", secret="s"))
    with pytest.raises(RuntimeError, match="VAULT_KEY rotated"):
        b.decrypt_credential(blob)


def test_empty_key_raises() -> None:
    with pytest.raises(RuntimeError, match="VAULT_KEY is empty"):
        CredentialVault(key="")


def test_authenticator_registry_resolves_all_three_platforms() -> None:
    """Every public scraper platform must have a merchant authenticator."""
    from superfood.auth.base import AuthenticatorRegistry

    for platform in ("gofood", "grabfood", "shopeefood"):
        klass = AuthenticatorRegistry.get(platform)
        assert klass.platform == platform
        assert klass.login_url.startswith("https://")
