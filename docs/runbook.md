# Runbook

## Common commands

```bash
# Bring up dev stack
docker compose up -d postgres redis
poetry install
poetry run playwright install chromium
poetry run alembic upgrade head

# Run one platform/city end-to-end
poetry run superfood run-once --platform gofood --city jakarta --limit 10

# Start API
poetry run uvicorn superfood.api.main:app --reload

# Start workers + beat
poetry run celery -A superfood.scheduler.celery_app worker -l info -Q scrape,parse,export
poetry run celery -A superfood.scheduler.celery_app beat -l info

# Tail Flower at http://localhost:5555
```

## Triage: scraper success rate dropping

1. Check Grafana panel *"OFD scrape success by platform"*.
2. Inspect a failing task in Flower → re-queue manually with
   `celery_app.send_task("superfood.scheduler.tasks.discover_one", args=["gofood","jakarta"])`.
3. If it's a 403/CAPTCHA: rotate to a fresh proxy session and retry.
   If 5+ retries fail, pause that platform via `redis-cli DEL beat:discover-every-6h` and
   open an incident.

## Triage: Postgres disk filling up

The `menu_items` table grows by ~250k rows / day at full coverage. Compaction strategy:

```sql
-- create monthly partition
CREATE TABLE menu_items_2024_11 PARTITION OF menu_items
  FOR VALUES FROM ('2024-11-01') TO ('2024-12-01');

-- vacuum old partitions
VACUUM (FULL, ANALYZE) menu_items_2024_05;
```

After 90 days, drop the oldest partition (the data is in S3/BigQuery).

## Adding a new platform

1. Create `superfood/scrapers/<platform>.py` extending `BaseScraper`.
2. Add value to `Platform` enum in `superfood/parsers/schemas.py`.
3. Register in `superfood/scrapers/__init__.py:REGISTRY`.
4. Add unit tests under `tests/unit/test_<platform>_parsing.py` (use
   `tests/fixtures/<platform>/*.json` snapshots).
5. Add platform key to `airflow/dags/superfood_daily.py` + Celery beat.
