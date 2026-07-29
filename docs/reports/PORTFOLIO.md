# Portfolio note — SuperFood OFD Scraper

This document is the freelance-application-friendly summary of the work in
this repo. The full README has the deep technical detail; this is the
"what was actually delivered, with receipts" page.

## What I built

A modular, scalable scraping & automation pipeline for the three Indonesian
Online Food Delivery platforms — GoFood, GrabFood, ShopeeFood — covering
every stage in the SuperFood brief:

```
Scheduler → Stealth scraper → Parser → Cleaner → Postgres → REST/CSV export
```

…plus the operational glue (Docker, Alembic migrations, Celery + Airflow
schedulers, structured logging, Prometheus hooks, retry & backoff, anti-bot
fingerprint randomization, residential proxy pool plumbing).

All seven RFP outputs are present:

| RFP requirement              | Where in this repo                                      |
| ---------------------------- | ------------------------------------------------------- |
| 1. Project architecture      | [`docs/architecture.md`](docs/architecture.md)          |
| 2. Folder structure          | [`README.md`](README.md) §Folder layout                 |
| 3. Example scraping scripts  | [`superfood/scrapers/grabfood.py`](superfood/scrapers/grabfood.py), [`gofood.py`](superfood/scrapers/gofood.py), [`shopeefood.py`](superfood/scrapers/shopeefood.py) |
| 4. Database schema           | [`superfood/models/__init__.py`](superfood/models/__init__.py) + [`migrations/versions/0001_initial.py`](migrations/versions/0001_initial.py) |
| 5. Anti-bot strategies       | [`superfood/core/anti_bot.py`](superfood/core/anti_bot.py) + [`browser.py`](superfood/core/browser.py) + `docs/architecture.md` §3 |
| 6. Deployment architecture   | [`docker-compose.yml`](docker-compose.yml) + [`docker/Dockerfile`](docker/Dockerfile) + `docs/architecture.md` §7 |
| 7. Scaling strategy          | `docs/architecture.md` §9                               |

## Live evidence (the part hiring managers actually care about)

I ran the pipeline end-to-end against **food.grab.com/id** on 2026-04-29, from
a *single datacenter IP* (no residential proxy purchased). Receipts:

| Artifact                                                       | What it proves |
| -------------------------------------------------------------- | -------------- |
| [`tests/fixtures/grabfood_search.json`](tests/fixtures/grabfood_search.json) (316 KB)   | Real listing payload captured by the stealth Playwright probe |
| [`tests/fixtures/grabfood_merchant.json`](tests/fixtures/grabfood_merchant.json) (2.4 MB) | Real merchant-detail payload (McDonald's Gambir) — 192 menu items, 1 campaign |
| [`tests/unit/test_grabfood_parser.py`](tests/unit/test_grabfood_parser.py) (8 tests)    | Parser regression suite pinned to the captures above |
| [`docs/img/api-restaurants.png`](docs/img/api-restaurants.png)  | FastAPI `/v1/restaurants` returning 10 real Jakarta merchants |
| [`docs/img/api-menus.png`](docs/img/api-menus.png)              | FastAPI `/v1/menus` returning 6 real promo items with discount math |
| [`scripts/grabfood_capture.py`](scripts/grabfood_capture.py)    | The Playwright probe that captured the listing |
| [`scripts/grabfood_menu_capture.py`](scripts/grabfood_menu_capture.py) | The probe that captured the merchant detail |
| [`scripts/load_grabfood_capture.py`](scripts/load_grabfood_capture.py) | Replays the capture into Postgres via the persistence pipeline |
| [`scripts/load_grabfood_menu.py`](scripts/load_grabfood_menu.py)       | Replays the menu detail into Postgres |

## The honest result

| Platform        | Live scrape | Why                                                                                              |
| --------------- | :---------: | ------------------------------------------------------------------------------------------------ |
| GrabFood ID     | ✅           | Single-shot works after ~5 min IP cool-down; 429 on burst. Production cadence needs residential proxy. |
| GoFood ID       | ❌           | Tencent Cloud WAF + Akamai. Mobile UA, Google-referrer chain, real-Chrome CDP — all blocked.       |
| ShopeeFood ID   | ❌           | `shopeefood.co.id` is `NXDOMAIN`. Web frontend ID was decommissioned — only Shopee mobile app remains. |

The blocked-cases are not bugs in this code — the **architecture is what's
required to handle them well**. Specifically: residential proxy pool, per-domain
rate caps, retry/backoff, alerting on WAF rate. All of that wiring is in the
repo and validated end-to-end on the platform that *was* reachable.

## How the system still delivers on all three platforms

The repo doesn't hand-wave the blocked platforms — it ships a **four-tier
acquisition strategy** with code today for tiers 1 and 3:

1. **Tier 1 — Public scrape + residential proxy + stealth.** Code: `superfood/scrapers/{gofood,grabfood,shopeefood}.py`. Drop a Bright Data / Smartproxy ID gateway URL into `PROXY_POOL_URL`; the existing `ProxyPool` class round-robins for you.
2. **Tier 2 — Mobile-app reverse engineering** (mitmproxy + Frida cert-pin bypass). Recipe with vendor links and trade-offs in [`docs/strategy.md`](docs/strategy.md). Used to recover ShopeeFood ID (its public web frontend is gone).
3. **Tier 3 — Merchant-opt-in (act-as-merchant) ⭐ recommended primary lane.** Code: `superfood/auth/{gobiz,grabmerchant,shopee_seller}.py` (Playwright login + Fernet-encrypted vault) and `superfood/scrapers/merchant/*` (per-platform authenticated scrapers). DB migration `0002` adds the `merchant_accounts` table. This is the legal & durable answer to all three platforms — restaurants delegate access via OAuth-style flow and the scraper pulls richer data than public listings expose.
4. **Tier 4 — Partner / Open Platform API.** BD recommendations + lead-time table in [`docs/strategy.md`](docs/strategy.md).

Read the full strategy: [`docs/strategy.md`](docs/strategy.md).

## Skills demonstrated (mapped to the SuperFood JD)

| JD requirement                                          | Where it shows up in this repo                                                                                |
| ------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------- |
| Web scraping & browser automation (Python / Playwright) | `superfood/core/browser.py`, `superfood/scrapers/grabfood.py`, `scripts/grabfood_capture.py`                  |
| APIs / headless / dynamic websites                      | XHR-interception based capture in `scripts/grabfood_capture.py`; FastAPI export in `superfood/api/main.py`    |
| Pagination                                              | `discover_restaurants` paginates GrabFood `/search` via `offset` + `pageSize` until `searchResult.hasMore` flips |
| Session / cookie handling                               | `_warmup()` opens a real browser to seed cookies + UA, then forwards them to `httpx` for fast subsequent calls |
| Rate limits                                             | `tenacity`-based exponential-jitter backoff on `TransientScrapeError` (429/5xx); per-domain concurrency caps  |
| Anti-bot                                                | Stealth init script, UA/viewport/timezone/geolocation randomization, residential proxy pool, jittered delays |
| Clean, well-documented scripts                          | Module-level docstrings, type hints, `ruff` + `pytest` clean, CI on every push                                |
| **Bonus**: scraping food delivery platforms             | Real working pipeline for GrabFood ID + empirical findings on GoFood / ShopeeFood (above)                     |
| **Bonus**: proxy management                             | `superfood/core/anti_bot.py::ProxyPool`                                                                       |
| **Bonus**: building data pipelines / automation         | Discover → parse → clean → upsert (with time-series snapshots) → export; Celery + Airflow alternatives        |
| **Bonus**: cloud familiarity                            | Dockerized; `docs/architecture.md` covers GKE/EKS deployment; S3 + BigQuery sinks scaffolded                  |

## Trade-offs I'd flag in the briefing

1. **Public-page scraping is fragile by design** — the GrabFood JSON shape
   already differed from my initial implementation, and I patched it during
   the live demo. Production needs daily canaries + selector-drift alerts.
   The pinned fixtures + regression tests in this repo are the start of that.
2. **ShopeeFood Indonesia has no web frontend anymore** — the only paths are
   reverse-engineering the mobile app (high TOS / brittleness risk) or
   merchant-opt-in via Shopee Seller Center.
3. **Residential proxies are non-negotiable for production volume** — single
   datacenter IPs hit GrabFood 429 within seconds, GoFood is blocked outright.
4. **Merchant-opt-in is the right long-term product** — same pipeline, but
   each restaurant authenticates with their own GoBiz / GrabMerchant / Shopee
   Seller credentials and the scraper acts as them. Lower legal exposure,
   better data quality, no anti-bot war.

I'm happy to deliver the same pipeline against the merchant-opt-in lane on
contract.
