"""Airflow DAG that drives daily SuperFood scrapes.

Use Airflow when you want richer dependency graphs, retries with SLA, and
backfills. For simple cron-style scheduling, the Celery beat in
`superfood/scheduler/celery_app.py` is enough.
"""
from __future__ import annotations

from datetime import datetime, timedelta

from airflow.operators.python import PythonOperator

from airflow import DAG

DEFAULT_ARGS = {
    "owner": "data-platform",
    "retries": 3,
    "retry_delay": timedelta(minutes=5),
    "execution_timeout": timedelta(hours=2),
}


def _trigger(platform: str, city: str, **_):
    from superfood.scheduler.tasks import discover_one  # imported inside task

    return discover_one.delay(platform, city).id


with DAG(
    dag_id="superfood_daily",
    description="Daily OFD scrape: discover restaurants, then fan-out to menu/promo scrape.",
    start_date=datetime(2024, 10, 1),
    schedule="0 1 * * *",  # 01:00 UTC = 08:00 WIB
    catchup=False,
    default_args=DEFAULT_ARGS,
    tags=["superfood", "ofd"],
) as dag:
    cities = ["jakarta", "bandung", "surabaya", "medan", "makassar"]
    platforms = ["gofood", "grabfood", "shopeefood"]

    for platform in platforms:
        for city in cities:
            PythonOperator(
                task_id=f"discover_{platform}_{city}",
                python_callable=_trigger,
                op_kwargs={"platform": platform, "city": city},
            )
