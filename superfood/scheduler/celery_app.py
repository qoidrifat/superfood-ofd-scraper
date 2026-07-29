"""Celery app + beat schedule.

Three queues:
  - scrape:  produces RestaurantDTOs (Playwright-heavy → keep concurrency low)
  - parse:   downloads + parses menu/promo per restaurant (httpx-heavy)
  - export:  daily JSON/CSV/BigQuery dumps
"""
from __future__ import annotations

from celery import Celery
from celery.schedules import crontab

from superfood.utils.config import get_settings
from superfood.utils.logging import configure_logging

configure_logging()
settings = get_settings()

app = Celery(
    "superfood",
    broker=settings.celery_broker_url,
    backend=settings.celery_result_backend,
    include=["superfood.scheduler.tasks", "superfood.scheduler.merchant_tasks"],
)

app.conf.update(
    task_acks_late=True,
    task_reject_on_worker_lost=True,
    worker_prefetch_multiplier=1,
    task_default_queue="scrape",
    task_routes={
        "superfood.scheduler.tasks.discover_*": {"queue": "scrape"},
        "superfood.scheduler.tasks.scrape_*": {"queue": "parse"},
        "superfood.scheduler.tasks.export_*": {"queue": "export"},
    },
)

app.conf.beat_schedule = {
    "discover-every-6h": {
        "task": "superfood.scheduler.tasks.discover_all_platforms",
        "schedule": crontab(minute=0, hour="*/6"),
    },
    "scrape-menus-daily": {
        "task": "superfood.scheduler.tasks.scrape_menus_daily",
        "schedule": crontab(minute=15, hour=2),  # 02:15 WIB
    },
    "export-snapshot-weekly": {
        "task": "superfood.scheduler.tasks.export_weekly_snapshot",
        "schedule": crontab(minute=0, hour=3, day_of_week=1),
    },
    # ── Merchant session management ─────────────────────────────────
    "refresh-merchant-sessions": {
        "task": "superfood.scheduler.merchant.refresh_expiring_sessions",
        "schedule": crontab(minute="*/30"),  # Every 30 minutes
    },
}
