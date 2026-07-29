"""Operator CLI — `poetry run superfood --help`."""
from __future__ import annotations

import asyncio

import typer

from superfood.parsers.schemas import Platform
from superfood.pipelines.persist import (
    persist_all,
    upsert_restaurant,
)
from superfood.scrapers import REGISTRY
from superfood.utils.logging import configure_logging, logger

configure_logging()
app = typer.Typer(help="SuperFood OFD scraper CLI")


@app.command("run-once")
def run_once(
    platform: str = typer.Option(..., help="gofood | grabfood | shopeefood"),
    city: str = typer.Option("jakarta"),
    limit: int = typer.Option(5, help="Max restaurants to scrape end-to-end"),
) -> None:
    """Discover + scrape `limit` restaurants synchronously (no Celery)."""
    p = Platform(platform)
    cls = REGISTRY[p]
    scraper = (
        cls(city=city, lat=-6.2088, lng=106.8456)
        if p is Platform.GRABFOOD
        else cls(city=city)
    )

    async def _run() -> None:
        n = 0
        # GrabFood scraper supports per-call `limit` to short-circuit pagination;
        # other scrapers ignore it and use the outer counter.
        try:
            gen = scraper.discover_restaurants(limit=limit)  # type: ignore[call-arg]
        except TypeError:
            gen = scraper.discover_restaurants()
        async for r in gen:
            _, menus, promos, _ = await scraper.scrape_one(r)
            result = persist_all(r, menus, promos, [])
            n += 1
            logger.info(
                "cli.scraped",
                restaurant=r.restaurant_name,
                menus=result["menus"],
                promos=result["promotions"],
            )
            if n >= limit:
                break

    asyncio.run(_run())


if __name__ == "__main__":
    app()
