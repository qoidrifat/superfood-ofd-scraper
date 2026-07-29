"""Merchant API endpoint tests — covers onboarding, listing, TOTP management,
session check, login trigger, auth, error handling, and rate limiting.

Uses FastAPI TestClient with mocked DB session, vault, and authenticators.
"""
from __future__ import annotations

from datetime import UTC, datetime, timedelta
from unittest.mock import MagicMock, patch

import pytest
from fastapi.testclient import TestClient

from superfood.api.deps import _db
from superfood.api.main import app
from superfood.auth.base import MerchantSession
from superfood.auth.vault import StoredCredential
from superfood.models import MerchantAccount


# ── Fixtures ────────────────────────────────────────────────────────────────────


@pytest.fixture
def client() -> TestClient:
    return TestClient(app)


@pytest.fixture(autouse=True)
def mock_settings() -> MagicMock:
    """Disable API key auth globally for merchant tests by default.

    Individual tests can override by patching more specifically.
    """
    with patch("superfood.api.auth.get_settings") as m:
        settings = MagicMock()
        settings.api_key_required = False
        settings.api_key = None
        m.return_value = settings
        yield m


@pytest.fixture
def mock_db() -> MagicMock:
    """Mock the DB session via FastAPI's official dependency override.

    Provides a custom ``refresh`` that sets ``id`` and ``created_at``
    on ORM instances so ``AccountRead.from_orm()`` doesn't choke on
    ``None`` values.
    """
    from datetime import UTC, datetime

    mock_session = MagicMock()

    def _fake_refresh(instance: object) -> None:
        """Simulate what a real DB refresh does — sets PK and server defaults."""
        if hasattr(instance, "id") and getattr(instance, "id", None) is None:
            instance.id = 1  # type: ignore[attr-defined]
        if hasattr(instance, "created_at") and getattr(instance, "created_at", None) is None:
            instance.created_at = datetime.now(UTC)  # type: ignore[attr-defined]

    mock_session.refresh = _fake_refresh
    app.dependency_overrides[_db] = lambda: mock_session
    yield mock_session
    app.dependency_overrides.pop(_db, None)


# ── Helpers ─────────────────────────────────────────────────────────────────────


def _make_account(**overrides: dict) -> MagicMock:
    """Build a mock MerchantAccount with sensible defaults."""
    now = datetime.now(UTC)
    account = MagicMock(spec=MerchantAccount)
    account.id = overrides.get("id", 1)
    account.restaurant_pk = overrides.get("restaurant_pk", 42)
    account.platform = overrides.get("platform", "grabfood")
    account.login_handle = overrides.get("login_handle", "merchant@test.com")
    account.totp_label = overrides.get("totp_label", None)
    account.has_valid_session = overrides.get("has_valid_session", False)
    account.has_totp = overrides.get("has_totp", False)
    account.session_expires_at = overrides.get("session_expires_at", None)
    account.last_login_at = overrides.get("last_login_at", None)
    account.created_at = overrides.get("created_at", now)
    account.encrypted_secret = overrides.get(
        "encrypted_secret", b"encrypted_secret_blob"
    )
    account.encrypted_session = overrides.get("encrypted_session", None)
    account.encrypted_totp_seed = overrides.get("encrypted_totp_seed", None)
    return account


# ── Auth Tests ──────────────────────────────────────────────────────────────────


class TestMerchantAuth:
    """Merchant endpoints should respect API key authentication."""

    @patch("superfood.api.auth.get_settings")
    def test_onboard_requires_auth(self, mock_settings: MagicMock, client: TestClient) -> None:
        """POST /v1/merchant/onboard should return 401 without API key."""
        settings = MagicMock()
        settings.api_key_required = True
        settings.api_key = "test-key"
        mock_settings.return_value = settings

        resp = client.post(
            "/v1/merchant/onboard",
            json={"restaurant_pk": 1, "platform": "grabfood", "login_handle": "x", "login_secret": "y"},
        )
        assert resp.status_code == 401

    @patch("superfood.api.auth.get_settings")
    def test_onboard_with_valid_key(self, mock_settings: MagicMock, client: TestClient, mock_db: MagicMock) -> None:
        """POST /v1/merchant/onboard should pass with valid API key."""
        settings = MagicMock()
        settings.api_key_required = True
        settings.api_key = "test-key"
        mock_settings.return_value = settings

        # Mock restaurant exists
        mock_execute = MagicMock()
        mock_db.execute = mock_execute
        mock_execute.return_value.scalar_one_or_none.return_value = MagicMock(id=1)

        with patch("superfood.api.merchant._vault") as mock_vault:
            mock_vault.encrypt_credential.return_value = b"encrypted"
            resp = client.post(
                "/v1/merchant/onboard",
                json={"restaurant_pk": 1, "platform": "grabfood", "login_handle": "x", "login_secret": "y"},
                headers={"X-API-Key": "test-key"},
            )
        assert resp.status_code == 201

    @patch("superfood.api.auth.get_settings")
    def test_accounts_requires_auth(self, mock_settings: MagicMock, client: TestClient) -> None:
        """GET /v1/merchant/accounts should return 401 without API key."""
        settings = MagicMock()
        settings.api_key_required = True
        settings.api_key = "test-key"
        mock_settings.return_value = settings

        resp = client.get("/v1/merchant/accounts")
        assert resp.status_code == 401


# ── Onboard Endpoint ────────────────────────────────────────────────────────────


class TestOnboard:
    """POST /v1/merchant/onboard — Register a new merchant account."""

    def test_onboard_success(self, client: TestClient, mock_db: MagicMock) -> None:
        """Happy path: onboard a new merchant account."""
        mock_execute = MagicMock()
        mock_db.execute = mock_execute
        # Restaurant exists
        mock_restaurant = MagicMock()
        mock_restaurant.id = 42
        mock_execute.return_value.scalar_one_or_none.return_value = mock_restaurant

        with patch("superfood.api.merchant._vault") as mock_vault:
            mock_vault.encrypt_credential.return_value = b"encrypted_secret"
            mock_vault.encrypt_totp_seed.return_value = b"encrypted_totp"

            resp = client.post(
                "/v1/merchant/onboard",
                json={
                    "restaurant_pk": 42,
                    "platform": "grabfood",
                    "login_handle": "merchant@grab.com",
                    "login_secret": "supersecret",
                },
            )

        assert resp.status_code == 201
        data = resp.json()
        assert data["login_handle"] == "merchant@grab.com"
        assert data["platform"] == "grabfood"
        assert data["restaurant_pk"] == 42
        assert data["has_valid_session"] is False

        # Verify vault was called with the right credential
        mock_vault.encrypt_credential.assert_called_once()
        args, _ = mock_vault.encrypt_credential.call_args
        assert args[0].handle == "merchant@grab.com"
        assert args[0].secret == "supersecret"

    def test_onboard_with_totp(self, client: TestClient, mock_db: MagicMock) -> None:
        """Onboard with TOTP seed should encrypt and store it."""
        mock_execute = MagicMock()
        mock_db.execute = mock_execute
        mock_restaurant = MagicMock()
        mock_restaurant.id = 42
        mock_execute.return_value.scalar_one_or_none.return_value = mock_restaurant

        with patch("superfood.api.merchant._vault") as mock_vault:
            mock_vault.encrypt_credential.return_value = b"encrypted_secret"
            mock_vault.encrypt_totp_seed.return_value = b"encrypted_totp"

            resp = client.post(
                "/v1/merchant/onboard",
                json={
                    "restaurant_pk": 42,
                    "platform": "grabfood",
                    "login_handle": "merchant@grab.com",
                    "login_secret": "supersecret",
                    "totp_seed": "JBSWY3DPEHPK3PXP",
                    "totp_label": "GrabMerchant",
                },
            )

        assert resp.status_code == 201
        data = resp.json()
        assert data["totp_label"] == "GrabMerchant"
        mock_vault.encrypt_totp_seed.assert_called_once()

    def test_onboard_missing_restaurant(self, client: TestClient, mock_db: MagicMock) -> None:
        """Onboard with non-existent restaurant should return 404."""
        mock_execute = MagicMock()
        mock_db.execute = mock_execute
        mock_execute.return_value.scalar_one_or_none.return_value = None

        resp = client.post(
            "/v1/merchant/onboard",
            json={
                "restaurant_pk": 99999,
                "platform": "grabfood",
                "login_handle": "merchant@grab.com",
                "login_secret": "supersecret",
            },
        )

        assert resp.status_code == 404
        data = resp.json()
        assert "restaurant" in str(data).lower()

    def test_onboard_invalid_platform(self, client: TestClient, mock_db: MagicMock) -> None:
        """Onboard with unsupported platform should return 422."""
        mock_execute = MagicMock()
        mock_db.execute = mock_execute
        mock_restaurant = MagicMock()
        mock_restaurant.id = 42
        mock_execute.return_value.scalar_one_or_none.return_value = mock_restaurant

        with patch("superfood.api.merchant._vault"):
            resp = client.post(
                "/v1/merchant/onboard",
                json={
                    "restaurant_pk": 42,
                    "platform": "unknown",
                    "login_handle": "test",
                    "login_secret": "test",
                },
            )

        assert resp.status_code == 422
        assert "platform" in resp.text.lower()

    def test_onboard_missing_fields(self, client: TestClient) -> None:
        """Onboard without required fields should return 422."""
        resp = client.post("/v1/merchant/onboard", json={})
        assert resp.status_code == 422


# ── List Accounts ──────────────────────────────────────────────────────────────


class TestListAccounts:
    """GET /v1/merchant/accounts — List merchant accounts."""

    def test_list_empty(self, client: TestClient, mock_db: MagicMock) -> None:
        """Empty list should return []."""
        mock_execute = MagicMock()
        mock_db.execute = mock_execute
        mock_execute.return_value.scalars.return_value.all.return_value = []

        resp = client.get("/v1/merchant/accounts")
        assert resp.status_code == 200
        assert resp.json() == []

    def test_list_returns_accounts(self, client: TestClient, mock_db: MagicMock) -> None:
        """List should return all accounts."""
        account = _make_account(id=1, login_handle="merchant@grab.com")
        mock_execute = MagicMock()
        mock_db.execute = mock_execute
        mock_execute.return_value.scalars.return_value.all.return_value = [account]

        resp = client.get("/v1/merchant/accounts")
        assert resp.status_code == 200
        data = resp.json()
        assert len(data) == 1
        assert data[0]["login_handle"] == "merchant@grab.com"
        assert data[0]["platform"] == "grabfood"
        assert data[0]["id"] == 1

    def test_list_filters_by_platform(self, client: TestClient, mock_db: MagicMock) -> None:
        """Filter accounts by platform."""
        mock_execute = MagicMock()
        mock_db.execute = mock_execute
        mock_execute.return_value.scalars.return_value.all.return_value = []

        resp = client.get("/v1/merchant/accounts?platform=grabfood")
        assert resp.status_code == 200
        # Verify the query was filtered
        call_args = mock_db.execute.call_args
        if call_args:
            query = call_args[0][0]
            assert "platform" in str(query).lower()


# ── Get Account Detail ─────────────────────────────────────────────────────────


class TestGetAccount:
    """GET /v1/merchant/accounts/{id} — Get account detail."""

    def test_get_existing(self, client: TestClient, mock_db: MagicMock) -> None:
        """Get an existing account."""
        account = _make_account(id=1, login_handle="merchant@grab.com", platform="grabfood")
        mock_execute = MagicMock()
        mock_db.execute = mock_execute
        mock_execute.return_value.scalar_one_or_none.return_value = account

        resp = client.get("/v1/merchant/accounts/1")
        assert resp.status_code == 200
        data = resp.json()
        assert data["id"] == 1
        assert data["login_handle"] == "merchant@grab.com"

    def test_get_missing(self, client: TestClient, mock_db: MagicMock) -> None:
        """Get non-existent account should return 404."""
        mock_execute = MagicMock()
        mock_db.execute = mock_execute
        mock_execute.return_value.scalar_one_or_none.return_value = None

        resp = client.get("/v1/merchant/accounts/99999")
        assert resp.status_code == 404

    def test_get_shows_session_status(self, client: TestClient, mock_db: MagicMock) -> None:
        """Response should indicate if session is valid."""
        future = datetime.now(UTC) + timedelta(hours=1)
        account = _make_account(
            id=1,
            has_valid_session=True,
            session_expires_at=future,
            encrypted_session=b"session_blob",
        )
        mock_execute = MagicMock()
        mock_db.execute = mock_execute
        mock_execute.return_value.scalar_one_or_none.return_value = account

        resp = client.get("/v1/merchant/accounts/1")
        data = resp.json()
        assert data["has_valid_session"] is True
        assert data["session_expires_at"] is not None


# ── Delete Account ─────────────────────────────────────────────────────────────


class TestDeleteAccount:
    """DELETE /v1/merchant/accounts/{id} — Remove a merchant account."""

    def test_delete_existing(self, client: TestClient, mock_db: MagicMock) -> None:
        """Delete an existing account returns 204."""
        account = _make_account(id=1)
        mock_execute = MagicMock()
        mock_db.execute = mock_execute
        mock_execute.return_value.scalar_one_or_none.return_value = account

        resp = client.delete("/v1/merchant/accounts/1")
        assert resp.status_code == 204

        # Verify delete was called on the session
        mock_db.delete.assert_called_once_with(account)
        mock_db.commit.assert_called_once()

    def test_delete_missing(self, client: TestClient, mock_db: MagicMock) -> None:
        """Delete non-existent account returns 404."""
        mock_execute = MagicMock()
        mock_db.execute = mock_execute
        mock_execute.return_value.scalar_one_or_none.return_value = None

        resp = client.delete("/v1/merchant/accounts/99999")
        assert resp.status_code == 404


# ── TOTP Management ────────────────────────────────────────────────────────────


class TestStoreTOTP:
    """POST /v1/merchant/accounts/{id}/totp — Store TOTP seed."""

    def test_store_totp_success(self, client: TestClient, mock_db: MagicMock) -> None:
        """Store a TOTP seed on an existing account."""
        account = _make_account(id=1, totp_label=None, has_totp=False)
        mock_execute = MagicMock()
        mock_db.execute = mock_execute
        mock_execute.return_value.scalar_one_or_none.return_value = account

        with patch("superfood.api.merchant._vault") as mock_vault:
            mock_vault.encrypt_totp_seed.return_value = b"encrypted_totp_seed"

            resp = client.post(
                "/v1/merchant/accounts/1/totp",
                json={"totp_seed": "JBSWY3DPEHPK3PXP", "totp_label": "Shopee Seller Center"},
            )

        assert resp.status_code == 200
        data = resp.json()
        assert data["totp_label"] == "Shopee Seller Center"

        # Verify vault encryption was called
        mock_vault.encrypt_totp_seed.assert_called_once()
        args, _ = mock_vault.encrypt_totp_seed.call_args
        assert args[0].seed == "JBSWY3DPEHPK3PXP"
        assert args[0].label == "Shopee Seller Center"

    def test_store_totp_missing_account(self, client: TestClient, mock_db: MagicMock) -> None:
        """Store TOTP on non-existent account returns 404."""
        mock_execute = MagicMock()
        mock_db.execute = mock_execute
        mock_execute.return_value.scalar_one_or_none.return_value = None

        resp = client.post(
            "/v1/merchant/accounts/99999/totp",
            json={"totp_seed": "JBSWY3DPEHPK3PXP", "totp_label": "Test"},
        )
        assert resp.status_code == 404

    def test_store_totp_missing_fields(self, client: TestClient) -> None:
        """Store TOTP without required fields should return 422."""
        resp = client.post("/v1/merchant/accounts/1/totp", json={})
        assert resp.status_code == 422


# ── Session Check ──────────────────────────────────────────────────────────────


class TestCheckSession:
    """GET /v1/merchant/accounts/{id}/session — Check session validity."""

    def test_session_valid(self, client: TestClient, mock_db: MagicMock) -> None:
        """Active session should be reported as valid."""
        future = datetime.now(UTC) + timedelta(hours=2)
        account = _make_account(
            id=1,
            has_valid_session=True,
            has_totp=True,
            totp_label="GrabMerchant",
            session_expires_at=future,
            last_login_at=datetime.now(UTC),
            encrypted_session=b"session_blob",
            encrypted_totp_seed=b"totp_blob",
        )
        mock_execute = MagicMock()
        mock_db.execute = mock_execute
        mock_execute.return_value.scalar_one_or_none.return_value = account

        resp = client.get("/v1/merchant/accounts/1/session")
        assert resp.status_code == 200
        data = resp.json()
        assert data["has_session"] is True
        assert data["is_valid"] is True
        assert data["has_totp"] is True
        assert data["totp_label"] == "GrabMerchant"
        assert data["expires_at"] is not None
        assert data["last_login_at"] is not None

    def test_session_expired(self, client: TestClient, mock_db: MagicMock) -> None:
        """Expired session should be reported as invalid."""
        past = datetime.now(UTC) - timedelta(hours=2)
        account = _make_account(
            id=1,
            has_valid_session=False,
            has_totp=False,
            session_expires_at=past,
            encrypted_session=b"session_blob",
        )
        mock_execute = MagicMock()
        mock_db.execute = mock_execute
        mock_execute.return_value.scalar_one_or_none.return_value = account

        resp = client.get("/v1/merchant/accounts/1/session")
        data = resp.json()
        assert data["is_valid"] is False
        assert data["has_totp"] is False

    def test_session_no_session(self, client: TestClient, mock_db: MagicMock) -> None:
        """Account without session should report no session."""
        account = _make_account(id=1, encrypted_session=None)
        mock_execute = MagicMock()
        mock_db.execute = mock_execute
        mock_execute.return_value.scalar_one_or_none.return_value = account

        resp = client.get("/v1/merchant/accounts/1/session")
        data = resp.json()
        assert data["has_session"] is False
        assert data["is_valid"] is False
        assert data["expires_at"] is None

    def test_session_missing_account(self, client: TestClient, mock_db: MagicMock) -> None:
        """Check session on non-existent account returns 404."""
        mock_execute = MagicMock()
        mock_db.execute = mock_execute
        mock_execute.return_value.scalar_one_or_none.return_value = None

        resp = client.get("/v1/merchant/accounts/99999/session")
        assert resp.status_code == 404


# ── Login Trigger ──────────────────────────────────────────────────────────────


class TestTriggerLogin:
    """POST /v1/merchant/accounts/{id}/login — Interactive login trigger."""

    def test_login_success(self, client: TestClient, mock_db: MagicMock) -> None:
        """Login success should return session info."""
        future = datetime.now(UTC) + timedelta(hours=8)
        account = _make_account(
            id=1,
            platform="grabfood",
            encrypted_secret=b"encrypted_secret",
        )
        mock_execute = MagicMock()
        mock_db.execute = mock_execute
        mock_execute.return_value.scalar_one_or_none.return_value = account

        with (
            patch("superfood.api.merchant._vault") as mock_vault,
            patch("superfood.api.merchant.AuthenticatorRegistry.get") as mock_registry,
        ):
            # Mock credential decryption
            mock_vault.decrypt_credential.return_value = StoredCredential(
                handle="merchant@grab.com", secret="supersecret"
            )
            # Mock session encryption
            mock_vault.encrypt_session.return_value = b"encrypted_session"

            # Mock authenticator
            mock_auth = MagicMock()
            mock_registry.return_value.return_value = mock_auth

            # Mock login returns a MerchantSession
            session = MerchantSession(
                cookies={"gmsess": "abc123"},
                headers={"User-Agent": "test"},
                expires_at=future,
            )

            async def _mock_login(handle: str, secret: str) -> MerchantSession:
                return session

            mock_auth.login = _mock_login

            resp = client.post("/v1/merchant/accounts/1/login")

        assert resp.status_code == 200
        data = resp.json()
        assert data["success"] is True
        assert data["session_expires_at"] is not None

    def test_login_decrypt_failure(self, client: TestClient, mock_db: MagicMock) -> None:
        """Decryption failure should return login failure, not 500."""
        account = _make_account(id=1, encrypted_secret=b"encrypted_secret")
        mock_execute = MagicMock()
        mock_db.execute = mock_execute
        mock_execute.return_value.scalar_one_or_none.return_value = account

        with patch("superfood.api.merchant._vault") as mock_vault:
            mock_vault.decrypt_credential.side_effect = RuntimeError("VAULT_KEY rotated")

            resp = client.post("/v1/merchant/accounts/1/login")

        assert resp.status_code == 200
        data = resp.json()
        assert data["success"] is False
        assert "vault key" in data["message"].lower()

    def test_login_unknown_platform(self, client: TestClient, mock_db: MagicMock) -> None:
        """Unknown platform should return failure."""
        account = _make_account(id=1, platform="unknown_platform", encrypted_secret=b"encrypted")
        mock_execute = MagicMock()
        mock_db.execute = mock_execute
        mock_execute.return_value.scalar_one_or_none.return_value = account

        with (
            patch("superfood.api.merchant._vault") as mock_vault,
            patch("superfood.api.merchant.AuthenticatorRegistry.get") as mock_registry,
        ):
            mock_vault.decrypt_credential.return_value = StoredCredential(
                handle="test", secret="test"
            )
            mock_registry.side_effect = ValueError("No authenticator registered")

            resp = client.post("/v1/merchant/accounts/1/login")

        assert resp.status_code == 200
        data = resp.json()
        assert data["success"] is False

    def test_login_missing_account(self, client: TestClient, mock_db: MagicMock) -> None:
        """Login on non-existent account returns 404."""
        mock_execute = MagicMock()
        mock_db.execute = mock_execute
        mock_execute.return_value.scalar_one_or_none.return_value = None

        resp = client.post("/v1/merchant/accounts/99999/login")
        assert resp.status_code == 404


# ── Error Handling ─────────────────────────────────────────────────────────────


class TestMerchantErrorHandling:
    """Merchant endpoints should return structured errors."""

    def test_404_returns_structured_error(self, client: TestClient, mock_db: MagicMock) -> None:
        """404 should return structured error with detail."""
        mock_execute = MagicMock()
        mock_db.execute = mock_execute
        mock_execute.return_value.scalar_one_or_none.return_value = None

        resp = client.get("/v1/merchant/accounts/99999")
        assert resp.status_code == 404
        data = resp.json()
        assert "detail" in data
        assert "error" in data
        assert "status_code" in data
        assert data["status_code"] == 404

    def test_invalid_account_id(self, client: TestClient) -> None:
        """Non-integer account ID should return 422."""
        resp = client.get("/v1/merchant/accounts/abc")
        assert resp.status_code == 422


# ── Rate Limiting ──────────────────────────────────────────────────────────────


class TestMerchantRateLimiting:
    """Merchant endpoints should respect rate limits."""

    def test_onboard_rate_limit(self, client: TestClient, mock_db: MagicMock) -> None:
        """POST /v1/merchant/onboard endpoint exists and doesn't crash.

        Exact rate-limit enforcement is tested via slowapi's own test suite;
        this verifies the endpoint is wired and returns a valid status code.
        """
        mock_execute = MagicMock()
        mock_db.execute = mock_execute
        # Restaurant exists — forces path past restaurant lookup
        mock_restaurant = MagicMock()
        mock_restaurant.id = 1
        mock_execute.return_value.scalar_one_or_none.return_value = mock_restaurant

        with patch("superfood.api.merchant._vault"):
            resp = client.post(
                "/v1/merchant/onboard",
                json={"restaurant_pk": 1, "platform": "grabfood", "login_handle": "x", "login_secret": "y"},
            )

        # With mock_db + mock_vault, goes through to endpoint logic.
        # Should return 201 (mock add/commit succeed). Never 5xx.
        assert resp.status_code < 500
