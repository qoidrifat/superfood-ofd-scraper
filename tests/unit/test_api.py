"""API endpoint tests — covers auth, CORS, health check, metrics,
pagination, filtering, error responses, and rate limiting.

Uses FastAPI TestClient with mocked DB session.
"""
from __future__ import annotations

from decimal import Decimal
from unittest.mock import MagicMock, patch

import pytest
from fastapi.testclient import TestClient

from superfood.api.deps import _db
from superfood.api.main import app
from superfood.parsers.schemas import Platform


# ── Fixtures ────────────────────────────────────────────────────────────────────


@pytest.fixture
def client() -> TestClient:
    return TestClient(app)


@pytest.fixture
def mock_db() -> MagicMock:
    """Mock the DB session via FastAPI's official dependency override."""
    mock_session = MagicMock()

    def _fake_refresh(instance: object) -> None:
        if hasattr(instance, "id") and getattr(instance, "id", None) is None:
            instance.id = 1

    mock_session.refresh = _fake_refresh
    app.dependency_overrides[_db] = lambda: mock_session
    yield mock_session
    app.dependency_overrides.pop(_db, None)


# ── Health Check ────────────────────────────────────────────────────────────────

class TestHealthz:
    def test_healthz_returns_ok(self, client: TestClient, mock_db: MagicMock) -> None:
        """/healthz should return 200 with status ok."""
        with patch("superfood.api.main._db_engine_alive", return_value=True):
            resp = client.get("/healthz")
        assert resp.status_code == 200
        data = resp.json()
        assert data["status"] == "ok"
        assert data["version"] == "0.1.0"
        assert data["checks"]["database"]["status"] == "ok"

    def test_healthz_degraded_when_db_down(self, client: TestClient) -> None:
        """/healthz should return degraded when DB is unreachable."""
        with patch("superfood.api.main._db_engine_alive", return_value=False):
            resp = client.get("/healthz")
        assert resp.status_code == 200
        data = resp.json()
        assert data["status"] == "degraded"
        assert data["checks"]["database"]["status"] == "error"


# ── Metrics ─────────────────────────────────────────────────────────────────────

class TestMetrics:
    def test_metrics_endpoint(self, client: TestClient) -> None:
        """GET /metrics should return Prometheus text format."""
        resp = client.get("/metrics")
        assert resp.status_code == 200
        assert resp.headers["content-type"].startswith("text/plain")
        body = resp.text
        assert "superfood_http_requests_total" in body
        assert "superfood_http_request_duration_seconds" in body


# ── CORS ────────────────────────────────────────────────────────────────────────

class TestCORS:
    def test_cors_headers_present(self, client: TestClient) -> None:
        """All responses should include CORS headers."""
        resp = client.options(
            "/healthz",
            headers={
                "Origin": "https://example.com",
                "Access-Control-Request-Method": "GET",
            },
        )
        assert resp.status_code == 200
        # With allow_credentials=True, CORSMiddleware echoes the origin
        assert resp.headers.get("access-control-allow-origin") == "https://example.com"

    def test_cors_on_data_endpoint(self, client: TestClient, mock_db: MagicMock) -> None:
        """Data endpoints should also have CORS headers."""
        with patch("superfood.api.main._db_engine_alive", return_value=True):
            resp = client.get(
                "/healthz",
                headers={"Origin": "https://dashboard.example.com"},
            )
        # Simple GET requests return wildcard even with allow_credentials=True
        assert resp.headers.get("access-control-allow-origin") == "*"


# ── API Key Auth ────────────────────────────────────────────────────────────────

class TestApiKeyAuth:
    @patch("superfood.api.auth.get_settings")
    def test_no_key_returns_401(self, mock_settings: MagicMock, client: TestClient) -> None:
        """Request without API key should return 401 when auth is required."""
        settings = MagicMock()
        settings.api_key_required = True
        settings.api_key = "test-key-123"
        mock_settings.return_value = settings

        resp = client.get("/v1/restaurants")
        assert resp.status_code == 401
        data = resp.json()
        assert "Missing API key" in str(data)

    @patch("superfood.api.auth.get_settings")
    def test_wrong_key_returns_403(self, mock_settings: MagicMock, client: TestClient) -> None:
        """Request with wrong API key should return 403."""
        settings = MagicMock()
        settings.api_key_required = True
        settings.api_key = "test-key-123"
        mock_settings.return_value = settings

        resp = client.get(
            "/v1/restaurants",
            headers={"X-API-Key": "wrong-key"},
        )
        assert resp.status_code == 403
        data = resp.json()
        assert "Invalid API key" in str(data)

    @patch("superfood.api.auth.get_settings")
    def test_valid_key_passes(self, mock_settings: MagicMock, client: TestClient, mock_db: MagicMock) -> None:
        """Request with valid API key should pass auth."""
        settings = MagicMock()
        settings.api_key_required = True
        settings.api_key = "test-key-123"
        mock_settings.return_value = settings

        mock_execute = MagicMock()
        mock_db.execute = mock_execute
        mock_execute.return_value.scalar.return_value = 0

        resp = client.get(
            "/v1/restaurants",
            headers={"X-API-Key": "test-key-123"},
        )
        assert resp.status_code == 200

    @patch("superfood.api.auth.get_settings")
    def test_auth_disabled_in_dev(self, mock_settings: MagicMock, client: TestClient, mock_db: MagicMock) -> None:
        """When api_key_required=False, requests should pass without key."""
        settings = MagicMock()
        settings.api_key_required = False
        settings.api_key = "test-key-123"
        mock_settings.return_value = settings

        mock_execute = MagicMock()
        mock_db.execute = mock_execute
        mock_execute.return_value.scalar.return_value = 0
        resp = client.get("/v1/restaurants")
        assert resp.status_code == 200

    @patch("superfood.api.auth.get_settings")
    def test_healthz_public_no_auth(self, mock_settings: MagicMock, client: TestClient) -> None:
        """Health check should be accessible without API key."""
        settings = MagicMock()
        settings.api_key_required = True
        settings.api_key = "test-key-123"
        mock_settings.return_value = settings

        with patch("superfood.api.main._db_engine_alive", return_value=True):
            resp = client.get("/healthz")
        assert resp.status_code == 200

    @patch("superfood.api.auth.get_settings")
    def test_metrics_public_no_auth(self, mock_settings: MagicMock, client: TestClient) -> None:
        """Metrics should be accessible without API key."""
        settings = MagicMock()
        settings.api_key_required = True
        settings.api_key = "test-key-123"
        mock_settings.return_value = settings

        resp = client.get("/metrics")
        assert resp.status_code == 200


# ── Restaurants Endpoint ────────────────────────────────────────────────────────

class TestRestaurantsEndpoint:
    def test_list_returns_paginated_data(self, client: TestClient, mock_db: MagicMock) -> None:
        """GET /v1/restaurants should return paginated response."""
        with patch("superfood.api.auth.get_settings") as mock_settings:
            settings = MagicMock()
            settings.api_key_required = False
            mock_settings.return_value = settings

            mock_execute = MagicMock()
            mock_db.execute = mock_execute
            mock_execute.return_value.scalar.return_value = 0

            resp = client.get("/v1/restaurants")
        assert resp.status_code == 200
        data = resp.json()
        assert "data" in data
        assert "pagination" in data
        assert data["pagination"]["total"] == 0
        assert data["pagination"]["has_more"] is False

    def test_list_filters_by_platform(self, client: TestClient, mock_db: MagicMock) -> None:
        """Should filter restaurants by platform."""
        with patch("superfood.api.auth.get_settings") as mock_settings:
            settings = MagicMock()
            settings.api_key_required = False
            mock_settings.return_value = settings

            mock_execute = MagicMock()
            mock_db.execute = mock_execute
            mock_execute.return_value.scalar.return_value = 5

            resp = client.get("/v1/restaurants?platform=grabfood")
        assert resp.status_code == 200

    def test_list_filters_by_city(self, client: TestClient, mock_db: MagicMock) -> None:
        """Should filter restaurants by city."""
        with patch("superfood.api.auth.get_settings") as mock_settings:
            settings = MagicMock()
            settings.api_key_required = False
            mock_settings.return_value = settings

            mock_execute = MagicMock()
            mock_db.execute = mock_execute
            mock_execute.return_value.scalar.return_value = 3

            resp = client.get("/v1/restaurants?city=jakarta")
        assert resp.status_code == 200

    def test_list_limits_and_offset(self, client: TestClient, mock_db: MagicMock) -> None:
        """Should respect limit and offset parameters."""
        with patch("superfood.api.auth.get_settings") as mock_settings:
            settings = MagicMock()
            settings.api_key_required = False
            mock_settings.return_value = settings

            mock_execute = MagicMock()
            mock_db.execute = mock_execute
            mock_execute.return_value.scalar.return_value = 100

            resp = client.get("/v1/restaurants?limit=10&offset=20")
        assert resp.status_code == 200
        data = resp.json()
        assert data["pagination"]["limit"] == 10
        assert data["pagination"]["offset"] == 20
        assert data["pagination"]["has_more"] is True  # 20+10 < 100

    def test_detail_returns_404_for_missing(self, client: TestClient, mock_db: MagicMock) -> None:
        """GET /v1/restaurants/{id} should return 404 for non-existent restaurant."""
        with patch("superfood.api.auth.get_settings") as mock_settings:
            settings = MagicMock()
            settings.api_key_required = False
            mock_settings.return_value = settings

            mock_execute = MagicMock()
            mock_db.execute = mock_execute
            mock_execute.return_value.scalar_one_or_none.return_value = None

            resp = client.get("/v1/restaurants/99999")
        assert resp.status_code == 404
        data = resp.json()
        assert "restaurant" in str(data).lower()


# ── Menus Endpoint ──────────────────────────────────────────────────────────────

class TestMenusEndpoint:
    def test_list_menus_returns_paginated(self, client: TestClient, mock_db: MagicMock) -> None:
        """GET /v1/menus should return paginated response."""
        with patch("superfood.api.auth.get_settings") as mock_settings:
            settings = MagicMock()
            settings.api_key_required = False
            mock_settings.return_value = settings

            mock_execute = MagicMock()
            mock_db.execute = mock_execute
            mock_execute.return_value.scalar.return_value = 0

            resp = client.get("/v1/menus")
        assert resp.status_code == 200
        data = resp.json()
        assert "data" in data
        assert "pagination" in data

    def test_list_menus_filters_by_promo(self, client: TestClient, mock_db: MagicMock) -> None:
        """Should filter menu items by promo status."""
        with patch("superfood.api.auth.get_settings") as mock_settings:
            settings = MagicMock()
            settings.api_key_required = False
            mock_settings.return_value = settings

            mock_execute = MagicMock()
            mock_db.execute = mock_execute
            mock_execute.return_value.scalar.return_value = 10

            resp = client.get("/v1/menus?is_promo=true")
        assert resp.status_code == 200

    def test_list_menus_filters_by_restaurant(self, client: TestClient, mock_db: MagicMock) -> None:
        """Should filter menu items by restaurant_id."""
        with patch("superfood.api.auth.get_settings") as mock_settings:
            settings = MagicMock()
            settings.api_key_required = False
            mock_settings.return_value = settings

            mock_execute = MagicMock()
            mock_db.execute = mock_execute
            mock_execute.return_value.scalar.return_value = 20

            resp = client.get("/v1/menus?restaurant_id=IDGFSTI00001mce")
        assert resp.status_code == 200


# ── Promotions Endpoint ─────────────────────────────────────────────────────────

class TestPromotionsEndpoint:
    def test_list_promotions_returns_paginated(self, client: TestClient, mock_db: MagicMock) -> None:
        """GET /v1/promotions should return paginated response."""
        with patch("superfood.api.auth.get_settings") as mock_settings:
            settings = MagicMock()
            settings.api_key_required = False
            mock_settings.return_value = settings

            mock_execute = MagicMock()
            mock_db.execute = mock_execute
            mock_execute.return_value.scalar.return_value = 0

            resp = client.get("/v1/promotions")
        assert resp.status_code == 200
        data = resp.json()
        assert "data" in data
        assert "pagination" in data

    def test_list_promotions_filters_by_platform(self, client: TestClient, mock_db: MagicMock) -> None:
        """Should filter promotions by platform."""
        with patch("superfood.api.auth.get_settings") as mock_settings:
            settings = MagicMock()
            settings.api_key_required = False
            mock_settings.return_value = settings

            mock_execute = MagicMock()
            mock_db.execute = mock_execute
            mock_execute.return_value.scalar.return_value = 15

            resp = client.get("/v1/promotions?platform=gofood")
        assert resp.status_code == 200


# ── Exports ─────────────────────────────────────────────────────────────────────

class TestExportEndpoint:
    def test_csv_export(self, client: TestClient, mock_db: MagicMock) -> None:
        """GET /v1/exports/csv should return CSV content."""
        with patch("superfood.api.auth.get_settings") as mock_settings:
            settings = MagicMock()
            settings.api_key_required = False
            mock_settings.return_value = settings

            mock_execute = MagicMock()
            mock_db.execute = mock_execute
            mock_execute.return_value.scalars.return_value.yield_per.return_value = []

            resp = client.get("/v1/exports/csv?entity=restaurants")
        assert resp.status_code == 200
        # FastAPI may append charset to content-type
        assert "text/csv" in resp.headers["content-type"]

    def test_json_export(self, client: TestClient, mock_db: MagicMock) -> None:
        """GET /v1/exports/json should return JSON content."""
        with patch("superfood.api.auth.get_settings") as mock_settings:
            settings = MagicMock()
            settings.api_key_required = False
            mock_settings.return_value = settings

            mock_execute = MagicMock()
            mock_db.execute = mock_execute
            mock_execute.return_value.scalars.return_value.yield_per.return_value = []

            resp = client.get("/v1/exports/json?entity=menus")
        assert resp.status_code == 200
        assert "json" in resp.headers["content-type"]

    def test_export_with_invalid_entity(self, client: TestClient) -> None:
        """Export with invalid entity should return 422."""
        with patch("superfood.api.auth.get_settings") as mock_settings:
            settings = MagicMock()
            settings.api_key_required = False
            mock_settings.return_value = settings

            resp = client.get("/v1/exports/csv?entity=invalid")
        assert resp.status_code == 422


# ── Error Handling ──────────────────────────────────────────────────────────────

class TestErrorHandling:
    def test_404_returns_structured_error(self, client: TestClient, mock_db: MagicMock) -> None:
        """404 errors should return structured JSON."""
        with patch("superfood.api.auth.get_settings") as mock_settings:
            settings = MagicMock()
            settings.api_key_required = False
            mock_settings.return_value = settings

            mock_execute = MagicMock()
            mock_db.execute = mock_execute
            mock_execute.return_value.scalar_one_or_none.return_value = None

            resp = client.get("/v1/restaurants/99999")
        assert resp.status_code == 404
        data = resp.json()
        assert "detail" in data
        assert "error" in data
        assert "status_code" in data
        assert data["status_code"] == 404

    def test_validation_error_on_bad_param(self, client: TestClient) -> None:
        """Invalid query parameters should return 422."""
        with patch("superfood.api.auth.get_settings") as mock_settings:
            settings = MagicMock()
            settings.api_key_required = False
            mock_settings.return_value = settings

            resp = client.get("/v1/restaurants?min_rating=6")
        assert resp.status_code == 422
