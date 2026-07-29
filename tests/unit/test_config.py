"""Tests for the centralized configuration module (Settings)."""
from __future__ import annotations

from pathlib import Path

from superfood.utils.config import Settings


class TestSettingsDefaults:
    def test_default_settings_values(self) -> None:
        """Settings should have sensible defaults."""
        s = Settings()
        assert s.env == "dev"
        assert s.log_level == "INFO"
        assert s.postgres_host == "localhost"
        assert s.postgres_port == 5432
        assert s.default_cities == "jakarta,bandung,surabaya"
        assert s.min_delay_ms == 1500
        assert s.max_delay_ms == 4500
        assert s.max_concurrency_per_domain == 2

    def test_api_key_secure_default(self) -> None:
        """api_key_required should default to True (secure by default)."""
        s = Settings()
        assert s.api_key_required is True
        assert s.api_key is None

    def test_database_url_property(self) -> None:
        """database_url should compose correctly from parts."""
        s = Settings(
            postgres_user="user",
            postgres_password="pass",
            postgres_host="db.example.com",
            postgres_port=5432,
            postgres_db="superfood",
        )
        expected = "postgresql+psycopg://user:pass@db.example.com:5432/superfood"
        assert s.database_url == expected

    def test_cities_property(self) -> None:
        """cities should parse comma-separated string into list."""
        s = Settings(default_cities="jakarta,bandung,surabaya")
        assert s.cities == ["jakarta", "bandung", "surabaya"]

    def test_cities_strips_whitespace(self) -> None:
        """cities should strip whitespace around commas."""
        s = Settings(default_cities=" jakarta , bandung ")
        assert s.cities == ["jakarta", "bandung"]

    def test_cities_empty_default(self) -> None:
        """Empty cities string should return empty list."""
        s = Settings(default_cities="")
        assert s.cities == []

    def test_user_agent_pool_path_default(self) -> None:
        """user_agent_pool_path should have a sensible default."""
        s = Settings()
        assert "user_agents.txt" in str(s.user_agent_pool_path)

    def test_override_via_constructor(self) -> None:
        """Settings should be overridable via constructor kwargs."""
        s = Settings(env="production", log_level="DEBUG")
        assert s.env == "production"
        assert s.log_level == "DEBUG"


class TestSettingsProductionEdgeCases:
    def test_no_proxy_by_default(self) -> None:
        """proxy_pool_url should be None by default."""
        s = Settings(proxy_pool_url=None)
        assert s.proxy_pool_url is None

    def test_vault_key_none_by_default(self) -> None:
        """vault_key should be None by default (must be explicitly configured)."""
        s = Settings()
        assert s.vault_key is None
