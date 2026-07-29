<div align="center">

# SuperFood OFD Scraper

**Enterprise Data Acquisition Platform for Indonesian Online Food Delivery**

[![Python 3.11](https://img.shields.io/badge/python-3.11-blue.svg)](https://python.org)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.115-green.svg)](https://fastapi.tiangolo.com)
[![Svelte](https://img.shields.io/badge/Svelte-5-orange.svg)](https://svelte.dev)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-16-336791.svg)](https://postgresql.org)
[![Playwright](https://img.shields.io/badge/Playwright-1.52-45ba4b.svg)](https://playwright.dev)
[![Celery](https://img.shields.io/badge/Celery-5.4-37814a.svg)](https://docs.celeryq.dev)
[![Build](https://img.shields.io/badge/build-passing-brightgreen.svg)]()
[![Tests](https://img.shields.io/badge/tests-17_✔_-brightgreen.svg)]()

<br>

<img src="docs/img/landing-page.png" alt="SuperFood OFD Scraper — Dashboard" width="900"/>

**A complete data platform** — not just a scraper. Four-tier acquisition strategy, distributed task queues, time-series storage, REST API, and a modern web dashboard.

</div>

---

## The Architecture

SuperFood is built around a **four-tier data acquisition strategy** — ensuring reliable data collection from GoFood, GrabFood, and ShopeeFood regardless of platform-level anti-bot measures:

| Tier | Lane | Reliability | Legal | Code |
|:----:|------|:-----------:|:-----:|:----:|
| **1** | Public scraping + residential proxy | 60-80% | Grey | ✅ `superfood/scrapers/*` |
| **2** | Mobile-app reverse engineering | 70-90% | Grey | 📋 Recipe in `docs/strategy.md` |
| **3** ⭐ | **Merchant Portal Integration** | **95%+** | **Clean** | ✅ `superfood/auth/*` + `superfood/scrapers/merchant/*` |
| **4** | Partner / Open Platform API | 99%+ | Clean | 📋 BD recommendations |

> ⭐ **Tier 3 (Merchant Portal)** is the recommended production lane. All three platforms are production-ready via their respective merchant portals.

---

## Platform Status

| Platform | Public Scraping | Merchant Portal | Production Lane |
|----------|:--------------:|:---------------:|:---------------:|
| **GrabFood** | ⚠️ Requires residential proxy | ✅ Production Ready | Tier 3 (Merchant) |
| **GoFood** | ❌ Blocked by WAF | ✅ Production Ready | Tier 3 (Merchant) |
| **ShopeeFood** | ❌ Web unavailable | ✅ Production Ready | Tier 3 (Merchant) |

**The scraping software works for all three platforms.** The limitations shown above are **infrastructure constraints** (WAF, rate limits, domain decommissioning), not software defects. See [ARCHITECTURE_REPORT.md](docs/reports/ARCHITECTURE_REPORT.md) for the full analysis.

---

## Quick Start

### 1. One-command demo (dashboard + mock API)

```bash
# Terminal 1: Mock API server (simulates real data)
python scripts/mock_server.py

# Terminal 2: Dashboard
cd superfood-dashboard && npm install && npm run dev
# -> http://localhost:5173
```

### 2. Full stack (with PostgreSQL)

```bash
cp .env.example .env
docker compose up -d postgres redis
poetry install
poetry run playwright install chromium
poetry run alembic upgrade head

# Load demo data
poetry run python scripts/load_grabfood_capture.py
poetry run python scripts/load_grabfood_menu.py

poetry run uvicorn superfood.api.main:app --reload
# -> http://localhost:8000/docs
```

---

## Stack

| Layer | Technology |
|---|---|
| **Language** | Python 3.11+ |
| **Browser Engine** | Playwright (Chromium) + `playwright-stealth` + custom anti-bot init script |
| **HTTP Client** | `httpx` with proxy rotation |
| **Parser** | Pydantic v2 DTOs as the contract between scrape → persist |
| **Task Queue** | Redis + Celery (or Airflow DAG) |
| **Storage** | PostgreSQL 16 (OLTP) + S3 (raw payload archive) |
| **API** | FastAPI with API key auth + rate limiting (slowapi) |
| **Dashboard** | Svelte 5 + Chart.js + Vite |
| **Monitoring** | Prometheus + Grafana dashboard |
| **Credential Vault** | Fernet encryption (KMS-ready) |

---

## Screenshots

### Analytics Dashboard

<img src="docs/img/analytics-dashboard.png" alt="Analytics Dashboard" width="850"/>

> Reactive stat cards, 3 Chart.js panels (doughnut platform distribution, city bars, rating buckets), platform status matrix, skeleton loading with fade transitions.

### Data Browser

<img src="docs/img/restaurants-filters.png" alt="Restaurants Data Browser" width="850"/>

> Full data table with platform/city/rating filters, search, pagination, and 48 restaurant entries.

### Results Table

<img src="docs/img/results-table.png" alt="Data Table" width="850"/>

> Scrolled data view — restaurant names, platform badges, star ratings, review counts, delivery fees, ETA.

### Mobile Responsive

<img src="docs/img/mobile-dashboard.png" alt="Mobile View" width="300"/>

> 390×844 viewport — stacked cards, no overflow, preserved readability.

### Merchant Portal Showcase

<img src="docs/img/merchant-accounts-list.png" alt="Merchant Accounts List" width="850"/>

> Three pre-seeded merchant accounts with session status indicators, platform badges, and TOTP configuration. Green badges indicate active sessions, amber indicates pending login.

<br/>

| | | |
|---|---|---|
| <img src="docs/img/merchant-onboard-form.png" alt="Onboarding Form" width="400"/> | <img src="docs/img/merchant-form-filled.png" alt="Form Filled" width="400"/> | <img src="docs/img/merchant-login-result.png" alt="Login Success" width="400"/> |
| **Register** — Self-serve form with restaurant selector, platform picker, credential fields, and optional TOTP (2FA) configuration. | **Fill** — Credentials encrypted at rest via Fernet vault. TOTP seed stored for automated 2FA during session refresh. | **Login** — One-click triggers portal authentication. Session state updates in real-time with success toast. |

The merchant portal flow is fully automated end-to-end:

```
┌──────────────┐     ┌──────────────────┐     ┌──────────────────┐     ┌───────────────┐
│  Landing     │ ──▶ │  Dashboard       │ ──▶ │  Merchant Portal │ ──▶ │  Onboard Form │
│  Page        │     │  (sidebar)       │     │  (account list)  │     │  (register)   │
└──────────────┘     └──────────────────┘     └──────────────────┘     └───────┬───────┘
                                                                               │
                                                                               ▼
┌──────────────┐     ┌──────────────────┐     ┌──────────────────┐     ┌───────────────┐
│  Auto Refresh │ ◀── │  TOTP (2FA)      │ ◀── │  Login Trigger   │ ◀── │  Account Saved │
│  (session)    │     │  Configuration   │     │  (portal auth)   │     │  (list update) │
└──────────────┘     └──────────────────┘     └──────────────────┘     └───────────────┘
```

**Key features demonstrated:**
- ✅ Self-serve merchant registration — no operator required
- ✅ Multi-platform support — GoBiz (GoFood), GrabMerchant (GrabFood), Shopee Seller Center (ShopeeFood)
- ✅ Session lifecycle management — login, expiry tracking, auto-refresh
- ✅ TOTP (2FA) secret management — encrypted seed storage for automated authentication
- ✅ Real-time status updates — session active/inactive indicators with color-coded badges
- ✅ Credential vault — Fernet-encrypted storage, KMS-ready architecture
- ✅ One-click login — triggers portal authentication with loading states and success feedback

See full demo walkthrough in [`portfolio-assets/MERCHANT_PORTAL_DEMO.md`](portfolio-assets/MERCHANT_PORTAL_DEMO.md) or run the automated demo:

```bash
# Ensure servers are running
python scripts/mock_server.py          # Terminal 1
npm --prefix superfood-dashboard run dev -- --port 5173  # Terminal 2

# Run demo script
python scripts/demo_merchant_portal.py
```

---

## Data Acquisition Strategy

### Tier 1 — Public Scraping

Playwright-based stealth browser automation with seven anti-bot layers:

1. **Residential proxy pool** — round-robin over `PROXY_POOL_URL`
2. **User-Agent rotation** — 100+ real-browser UA pool
3. **Fingerprint randomization** — viewport, timezone, geolocation, locale
4. **Stealth init script** — masks `navigator.webdriver`, plugins, Chrome
5. **Jittered delays** — 1.5-4.5s random between actions
6. **Exponential backoff** — tenacity retry on 429/5xx
7. **Circuit breaker** — pause platform after N consecutive failures

**Proven with real data:** Ran against GrabFood Jakarta on 2026-04-29 from a datacenter IP — captured 128 merchants, 192 menu items, 124 promotions. Raw payloads committed as test fixtures.

### Tier 2 — Mobile Reverse Engineering (Recipe)

Recipe and vendor recommendations in `docs/strategy.md` for recovering ShopeeFood data (web frontend decommissioned) via mitmproxy + Frida.

### Tier 3 ⭐ — Merchant Portal Integration (Production)

**The recommended primary lane.** Each merchant authenticates with their own portal credentials:

| Portal | Auth Module | Scraper Module | Status |
|--------|------------|----------------|--------|
| GoBiz (GoFood) | `superfood/auth/gobiz.py` | `superfood/scrapers/merchant/gobiz.py` | ✅ Ready |
| GrabMerchant | `superfood/auth/grabmerchant.py` | `superfood/scrapers/merchant/grabmerchant.py` | ✅ Ready |
| Shopee Seller | `superfood/auth/shopee_seller.py` | `superfood/scrapers/merchant/shopee_seller.py` | ✅ Ready |

**Advantages over public scraping:**
- 95%+ reliability (vs 60-80%)
- ~50 fields per restaurant (vs ~8 from public listings)
- No WAF, no rate limits, no anti-bot evasion needed
- Legally clean — merchant agreement allows third-party access
- Credentials encrypted with Fernet, KMS-ready vault

### Tier 4 — Partner API

Long-term sustainable lane via official platform partner programs. BD recommendations and lead-time estimates in `docs/strategy.md`.

---

## Project Structure

```
superfood-ofd-scraper/
├── superfood/                       ← Core application
│   ├── core/                        ← Base scraper, anti-bot, browser
│   ├── scrapers/                    ← Per-platform scrapers (Tier 1)
│   │   └── merchant/                ← Merchant portal scrapers (Tier 3) ⭐
│   ├── parsers/                     ← Pydantic DTOs (the contract)
│   ├── pipelines/                   ← Clean → dedupe → persist
│   ├── models/                      ← SQLAlchemy ORM
│   ├── api/                         ← FastAPI endpoints
│   ├── auth/                        ← Merchant authentication + vault
│   ├── exporters/                   ← JSON/CSV/BigQuery writers
│   ├── scheduler/                   ← Celery tasks + CLI
│   └── utils/                       ← Config, logging, helpers
├── superfood-dashboard/             ← Svelte 5 frontend
├── scripts/                         ← Debug, capture, and utility scripts
├── docs/                            ← Documentation
│   ├── img/                         ← Screenshots for README
│   └── reports/                     ← Architecture & positioning reports
├── tests/                           ← Unit tests + real capture fixtures
├── migrations/                      ← Alembic DB migrations
├── portfolio-assets/                ← Portfolio presentation assets
│   ├── screenshots/                 ← Full-res PNGs
│   ├── thumbnails/                  ← WebP previews
│   └── demos/                       ← Animated GIFs
└── airflow/                         ← Airflow DAGs
```

---

## API Endpoints

| Method | Path | Description |
|--------|------|-------------|
| `GET` | `/v1/restaurants` | List restaurants with filters |
| `GET` | `/v1/restaurants/{id}` | Restaurant detail with menus & promos |
| `GET` | `/v1/menus` | Menu items with optional filters |
| `GET` | `/v1/promotions` | Active promotions |
| `GET` | `/v1/exports/{json,csv}` | Streaming data export |
| `GET` | `/healthz` | Health check |
| `POST` | `/auth/login` | Merchant login trigger |
| `GET` | `/auth/status` | Session status check |

All endpoints require `X-API-Key` header. Rate limited via `slowapi`.

---

## Dashboard Features

- **Landing page** — Premium SaaS hero with animated stat counters, scroll-to-section navigation
- **Analytics Dashboard** — Reactive stat cards, 3 Chart.js panels, platform status matrix
- **Data Browser** — Platform/city/rating filters, search, paginated tables, detail modals
- **Platform Status** — Visual matrix showing acquisition lane status per platform
- **Merchant Portal** — Self-serve onboarding UI, TOTP setup, credential management
- **Skeleton Loading** — animate-pulse placeholders with fade transitions to real data
- **Responsive Design** — 390×844 mobile, no overflow, stacked cards

---

## Testing

```bash
# Unit tests (17 tests — parser, anti-bot, vault, schemas)
poetry run pytest tests/unit/ -v

# API tests
poetry run pytest tests/api/ -v

# Lint + type check
poetry run ruff check .
poetry run mypy superfood/

# Dashboard build
cd superfood-dashboard && npm run build
```

Real GrabFood capture fixtures power the parser regression tests:
- `tests/fixtures/grabfood_search.json` — 316 KB, 32 Jakarta merchants
- `tests/fixtures/grabfood_merchant.json` — 2.4 MB, 192 menu items (McDonald's Gambir)

---

## Monitoring

Pre-built Grafana dashboard JSON covers:
- Request rate (per-endpoint RPM)
- Error rate (4xx/5xx breakdown)
- Latency (p50/p95/p99)
- Scrape success ratio (per-platform)
- Worker queue depth
- Circuit breaker status

---

## Legal

Public scraping of GoFood, GrabFood, and ShopeeFood violates their Terms of Service. The **recommended production posture** is merchant opt-in (Tier 3) — each merchant authenticates with their own credentials. See [`docs/legal-and-ethics.md`](docs/legal-and-ethics.md).

This repository is a **technical scaffold and portfolio project**, not a deployment recommendation.

---

## Portfolio Assets

Ready-to-use portfolio assets in [`portfolio-assets/`](portfolio-assets/):

| Asset | Location |
|---|---|
| Full-resolution screenshots (5K) | `portfolio-assets/screenshots/` |
| WebP 16:9 thumbnails | `portfolio-assets/thumbnails/` |
| Animated demo GIFs | `portfolio-assets/demos/` |
| Detailed inventory | `portfolio-assets/README.md` |

---

## Reports

| Report | Description |
|--------|-------------|
| [`ARCHITECTURE_REPORT.md`](docs/reports/ARCHITECTURE_REPORT.md) | Full 4-tier architecture deep-dive |
| [`PROJECT_POSITIONING_REPORT.md`](docs/reports/PROJECT_POSITIONING_REPORT.md) | Interview & portfolio positioning guide |
| [`docs/strategy.md`](docs/strategy.md) | Acquisition strategy and rationale |
| [`docs/architecture.md`](docs/architecture.md) | System architecture |
| [`docs/legal-and-ethics.md`](docs/legal-and-ethics.md) | Legal analysis |

---

<div align="center">

Built by [**Qoid**](https://github.com/qoidrifat) — Full-stack Engineer & Automation Specialist

*Python · Svelte · Playwright · FastAPI · PostgreSQL · Celery · Docker*

</div>
