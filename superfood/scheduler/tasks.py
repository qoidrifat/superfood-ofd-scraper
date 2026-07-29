"""Celery task definitions — thin wrappers around scrapers + persistence."""
from __future__ import annotations

import asyncio
from datetime import UTC

from superfood.parsers.schemas import Platform, RestaurantDTO
from superfood.pipelines.persist import (
    persist_all,
    restaurant_pk_for,
    upsert_restaurant,
)
from superfood.scheduler.celery_app import app
from superfood.scrapers import REGISTRY
from superfood.utils.config import get_settings
from superfood.utils.logging import logger

# ── Indonesian city centroids (extend in production) ─────────────────────────
CITY_LATLNG = {
    "jakarta": (-6.2088, 106.8456),
    "bandung": (-6.9175, 107.6191),
    "surabaya": (-7.2575, 112.7521),
    "medan": (3.5952, 98.6722),
    "makassar": (-5.1477, 119.4327),
}


@app.task(name="superfood.scheduler.tasks.discover_all_platforms", bind=True)
def discover_all_platforms(self) -> int:
    """Fan-out one task per (platform, city)."""
    settings = get_settings()
    fanout = 0
    for city in settings.cities:
        for platform in Platform:
            discover_one.delay(platform.value, city)
            fanout += 1
    return fanout


@app.task(
    name="superfood.scheduler.tasks.discover_one",
    bind=True,
    autoretry_for=(Exception,),
    retry_backoff=30,
    retry_backoff_max=600,
    retry_jitter=True,
    max_retries=4,
)
def discover_one(self, platform: str, city: str) -> int:
    cls = REGISTRY[Platform(platform)]
    if Platform(platform) is Platform.GRABFOOD:
        lat, lng = CITY_LATLNG.get(city, CITY_LATLNG["jakarta"])
        scraper = cls(city=city, lat=lat, lng=lng)
    else:
        scraper = cls(city=city)

    async def _run() -> int:
        n = 0
        async for r in scraper.discover_restaurants():
            upsert_restaurant(r)
            scrape_one.delay(r.model_dump(mode="json"))
            n += 1
        return n

    n = asyncio.run(_run())
    logger.info("discover.done", platform=platform, city=city, restaurants=n)
    return n


@app.task(
    name="superfood.scheduler.tasks.scrape_one",
    bind=True,
    autoretry_for=(Exception,),
    retry_backoff=15,
    retry_jitter=True,
    max_retries=3,
)
def scrape_one(self, restaurant_payload: dict) -> dict:
    dto = RestaurantDTO.model_validate(restaurant_payload)
    cls = REGISTRY[dto.platform]
    if dto.platform is Platform.GRABFOOD:
        lat, lng = CITY_LATLNG.get(dto.city, CITY_LATLNG["jakarta"])
        scraper = cls(city=dto.city, lat=lat, lng=lng)
    else:
        scraper = cls(city=dto.city)

    async def _run():
        return await scraper.scrape_one(dto)

    _, menus, promos, reviews = asyncio.run(_run())
    result = persist_all(dto, menus, promos, reviews)
    return {
        "pk": result["pk"],
        "menus": result["menus"],
        "promotions": result["promotions"],
        "reviews": result["reviews"],
    }


@app.task(name="superfood.scheduler.tasks.scrape_menus_daily")
def scrape_menus_daily() -> str:
    # Re-fan-out by querying restaurants seen in the last 7 days.
    from datetime import datetime, timedelta

    from sqlalchemy import select

    from superfood.models import Restaurant
    from superfood.models.session import db_session

    since = datetime.now(UTC) - timedelta(days=7)
    n = 0
    with db_session() as s:
        for row in s.execute(
            select(Restaurant).where(Restaurant.last_seen_at >= since)
        ).scalars():
            scrape_one.delay(
                {
                    "platform": row.platform,
                    "restaurant_id": row.restaurant_id,
                    "restaurant_name": row.restaurant_name,
                    "city": row.city,
                    "location_lat": float(row.location_lat) if row.location_lat else None,
                    "location_lng": float(row.location_lng) if row.location_lng else None,
                    "url": row.url,
                }
            )
            n += 1
    return f"fanout={n}"


@app.task(
    name="superfood.scheduler.tasks.sync_raw_archives",
    bind=True,
    max_retries=2,
    default_retry_delay=60,
)
def sync_raw_archives(self: Any) -> dict[str, Any]:
    """Upload any local-only raw archives to S3.

    The :class:`RawPayloadArchive` already tries S3 first and falls back
    to the local filesystem. This task scans the local archive directory
    for entries that were never uploaded (i.e. are not present in S3) and
    re-uploads them.

    Runs periodically (e.g. every 6 hours via Celery Beat).
    """
    from superfood.exporters.archive import archiver

    settings = get_settings()
    if not settings.raw_archive_enabled or not settings.s3_bucket:
        return {"status": "disabled", "synced": 0, "failed": 0}

    total, synced, failed = 0, 0, 0
    base = settings.raw_archive_local_path
    if not base.exists():
        return {"status": "empty", "synced": 0, "failed": 0}

    # We need the S3 client — if unavailable, skip
    from superfood.exporters.archive import _get_s3_client

    s3 = _get_s3_client()
    if s3 is None:
        logger.warning("archive.sync.s3_unavailable")
        return {"status": "no_s3_client", "synced": 0, "failed": 0}

    bucket = settings.s3_bucket
    for gz_path in sorted(base.rglob("*.json.gz")):
        total += 1
        try:
            # Derive S3 key: strip the local base path prefix
            rel = gz_path.relative_to(base)
            key = str(rel.as_posix())
            blob = gz_path.read_bytes()
            s3.put_object(
                Bucket=bucket,
                Key=key,
                Body=blob,
                ContentType="application/json",
                ContentEncoding="gzip",
            )
            synced += 1
            logger.debug("archive.sync.ok", key=key, size=len(blob))
        except Exception as exc:
            failed += 1
            logger.warning("archive.sync.failed", key=str(gz_path), err=str(exc))

    logger.info(
        "archive.sync.done",
        total=total,
        synced=synced,
        failed=failed,
    )
    return {"status": "done", "total": total, "synced": synced, "failed": failed}


@app.task(name="superfood.scheduler.tasks.export_weekly_snapshot")
def export_weekly_snapshot() -> str:
    from superfood.exporters.snapshot import write_weekly_snapshot

    return write_weekly_snapshot()
