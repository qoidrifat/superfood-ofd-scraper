"""Raw payload archive — saves raw JSON responses to S3 for debugging & replay.

Architecture
------------
Every raw JSON response from the scraper fleet is archived to S3 under the
following key pattern::

    raw/{platform}/{date}/{restaurant_id}-{operation}-{timestamp}.json.gz

If S3 is unavailable (e.g. local dev, missing credentials), the archiver
gracefully falls back to the local filesystem under ``raw_archive_local_path``.

Usage::

    from superfood.exporters.archive import archiver

    # Inside a scraper's fetch method:
    data = response.json()
    await archiver.archive("grabfood", "discover", data, city="jakarta")
    await archiver.archive("grabfood", "menu", data, restaurant_id="IDGFSTI...")
"""
from __future__ import annotations

import gzip
import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Literal
from uuid import uuid4

import anyio

from superfood.utils.config import get_settings
from superfood.utils.logging import logger

# Sentinel for the S3 client — lazily initialized.
_s3_client: Any = None


def _get_s3_client() -> Any:
    """Lazy boto3 S3 client — returns ``None`` if boto3 is not installed.

    Supports MinIO / local S3 via the ``s3_endpoint_url`` config option.
    """
    global _s3_client
    # When _s3_client is False (sentinel: boto3 absent / previous failure),
    # we still return None so callers can check ``is not None``.
    if _s3_client is not None and _s3_client is not False:
        return _s3_client
    try:
        import boto3  # type: ignore[import-untyped]

        settings = get_settings()
        kwargs: dict[str, Any] = {"region_name": settings.s3_region}
        if settings.s3_endpoint_url:
            kwargs["endpoint_url"] = settings.s3_endpoint_url
        _s3_client = boto3.client("s3", **kwargs)
    except ImportError:
        _s3_client = False  # Don't retry every call
    except Exception as exc:
        logger.warning("archive.s3_unavailable", message=str(exc))
        _s3_client = False
    return _s3_client if _s3_client is not False else None


class RawPayloadArchive:
    """Archives raw JSON payloads to S3 with local filesystem fallback.

    Thread-safe for asyncio: S3 uploads are run via ``run_in_executor`` to
    avoid blocking the event loop.  The local-fallback path uses synchronous
    ``pathlib`` I/O which is fast enough for single-threaded scrapers.
    """

    def __init__(self) -> None:
        self._settings = get_settings()
        self._s3 = _get_s3_client()

    # ── Public API ──────────────────────────────────────────────────────────────

    async def archive(
        self,
        platform: str,
        operation: Literal["discover", "menu", "promotions", "reviews", "merchant"],
        payload: Any,
        *,
        restaurant_id: str | None = None,
        city: str | None = None,
    ) -> str | None:
        """Archive a raw JSON payload.

        Returns:
            The S3 key (or local path) where the payload was saved, or
            ``None`` if archival is disabled.
        """
        if not self._settings.raw_archive_enabled:
            return None

        now = datetime.now(UTC)
        date_prefix = now.strftime("%Y/%m/%d")
        ts = now.strftime("%H%M%S")
        suffix = uuid4().hex[:8]

        if restaurant_id:
            filename = f"{restaurant_id}-{operation}-{ts}-{suffix}.json.gz"
        else:
            filename = f"{city or 'unknown'}-{operation}-{ts}-{suffix}.json.gz"

        s3_key = f"raw/{platform}/{date_prefix}/{filename}"
        blob: bytes = gzip.compress(json.dumps(payload, default=str).encode("utf-8"))

        # Try S3 first
        if self._s3 is not None:
            try:
                bucket = self._settings.s3_bucket
                await anyio.to_thread.run_sync(
                    lambda: self._s3.put_object(
                        Bucket=bucket,
                        Key=s3_key,
                        Body=blob,
                        ContentType="application/json",
                        ContentEncoding="gzip",
                    )
                )
                logger.debug(
                    "archive.s3.ok",
                    bucket=self._settings.s3_bucket,
                    key=s3_key,
                    size_bytes=len(blob),
                )
                return f"s3://{self._settings.s3_bucket}/{s3_key}"
            except Exception as exc:
                logger.warning(
                    "archive.s3.failed",
                    bucket=self._settings.s3_bucket,
                    key=s3_key,
                    err=str(exc),
                )

        # Fallback to local filesystem
        local_dir = self._settings.raw_archive_local_path / platform / date_prefix
        local_dir.mkdir(parents=True, exist_ok=True)
        local_path = local_dir / filename
        local_path.write_bytes(blob)
        logger.debug(
            "archive.local.ok",
            path=str(local_path),
            size_bytes=len(blob),
        )
        return str(local_path)

    # ── Replay / Debug helpers ─────────────────────────────────────────────────

    def list_local_archives(
        self,
        platform: str,
        *,
        limit: int = 20,
    ) -> list[dict[str, Any]]:
        """List recent local archives for a platform — useful for the dashboard."""
        base = self._settings.raw_archive_local_path / platform
        if not base.exists():
            return []
        entries: list[dict[str, Any]] = []
        for p in sorted(base.rglob("*.json.gz"), reverse=True)[:limit]:
            stat = p.stat()
            entries.append(
                {
                    "path": str(p.relative_to(self._settings.raw_archive_local_path)),
                    "size_bytes": stat.st_size,
                    "modified_at": datetime.fromtimestamp(stat.st_mtime, tz=UTC).isoformat(),
                }
            )
        return entries


# Module-level singleton — imported by scrapers and tasks.
archiver = RawPayloadArchive()
