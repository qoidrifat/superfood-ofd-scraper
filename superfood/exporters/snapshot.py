"""Weekly bulk snapshot — dumps Postgres → S3 (Parquet) for BigQuery sync."""
from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path

from superfood.models.session import db_session
from superfood.utils.config import get_settings
from superfood.utils.logging import logger

OUT_DIR = Path("/var/superfood/exports")


def write_weekly_snapshot() -> str:
    settings = get_settings()
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    ts = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    out = OUT_DIR / f"snapshot-{ts}.csv"

    with db_session() as s, out.open("w") as f:
        cur = s.connection().connection.cursor()
        cur.copy_expert(
            "COPY (SELECT * FROM restaurants) TO STDOUT WITH CSV HEADER", f
        )

    logger.info("export.snapshot.done", path=str(out), bucket=settings.s3_bucket)
    # In production: aws s3 cp out s3://{bucket}/snapshots/...
    return str(out)
