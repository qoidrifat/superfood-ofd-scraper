"""Centralized typed configuration loaded from environment variables."""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    env: str = "dev"
    log_level: str = "INFO"

    postgres_host: str = "localhost"
    postgres_port: int = 5432
    postgres_db: str = "superfood"
    postgres_user: str = "superfood"
    postgres_password: str = "superfood"

    redis_url: str = "redis://localhost:6379/0"
    celery_broker_url: str = "redis://localhost:6379/1"
    celery_result_backend: str = "redis://localhost:6379/2"

    s3_bucket: str = "superfood-raw"
    s3_region: str = "ap-southeast-1"

    proxy_pool_url: str | None = None
    proxy_country: str = "ID"

    # Fernet key for the merchant credential vault.
    # Generate with:
    #   python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
    # In production this MUST come from a managed KMS, not a static .env value.
    vault_key: str | None = None

    user_agent_pool_path: Path = Path("superfood/utils/user_agents.txt")
    min_delay_ms: int = 1500
    max_delay_ms: int = 4500
    max_concurrency_per_domain: int = 2

    default_cities: str = "jakarta,bandung,surabaya"

    # Circuit breaker — pause scraping for a platform after N consecutive failures
    circuit_breaker_threshold: int = 5
    circuit_breaker_cooldown_seconds: int = 300  # 5 minutes

    # Raw payload archive — save raw JSON to S3 for debugging & replay
    raw_archive_enabled: bool = True
    raw_archive_local_path: Path = Path("/var/superfood/raw")
    s3_endpoint_url: str | None = None  # Set for MinIO / local S3 mock

    # API security
    api_key_required: bool = True
    # The expected API key for authenticating requests.
    # In production, source this from a secrets manager, not a static .env value.
    api_key: str | None = None

    @property
    def database_url(self) -> str:
        return (
            f"postgresql+psycopg://{self.postgres_user}:{self.postgres_password}"
            f"@{self.postgres_host}:{self.postgres_port}/{self.postgres_db}"
        )

    @property
    def cities(self) -> list[str]:
        return [c.strip() for c in self.default_cities.split(",") if c.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
