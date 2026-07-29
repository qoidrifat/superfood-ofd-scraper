# Architecture Report — SuperFood OFD Scraper

> **Enterprise-grade data acquisition platform for Indonesian Online Food Delivery ecosystems.**
> Last updated: July 28, 2026

---

## Executive Summary

SuperFood implements a **four-tier data acquisition strategy** designed to extract structured restaurant, menu, and promotion data from GoFood, GrabFood, and ShopeeFood — three platforms with fundamentally different technical and legal constraints.

The architecture separates **software capability** from **infrastructure dependency**: the scraping codebase is platform-agnostic and proven, but public-facing anti-bot systems (WAF, rate limits, domain decommissioning) create constraints that no software alone can bypass.

---

## Tier 1 — Public Marketplace Scraping

### Purpose

Bootstrap data discovery for restaurants that have **not yet opted in** to the merchant portal. Provides competitive intelligence and market coverage beyond the direct customer base.

### How It Works

```
Playwright stealth browser → XHR interception → JSON payload → Pydantic DTO → Postgres
```

1. **StealthBrowser** (`superfood/core/browser.py`) launches Chromium with randomized fingerprints (viewport, timezone, geolocation, user-agent)
2. Custom **init script** masks `navigator.webdriver`, `navigator.plugins`, `window.chrome`, and other detection vectors
3. The browser navigates to the platform's public listing page with a Google referrer
4. **XHR response interception** captures JSON API payloads without parsing DOM
5. Raw payloads are archived to S3 for replay and debugging
6. **Pydantic DTOs** (`parsers/schemas.py`) validate and transform the data
7. **Persistence pipeline** (`pipelines/persist.py`) upserts restaurants and snapshots menus

### Code References

| Component | Location |
|-----------|----------|
| Base scraper | `superfood/core/base_scraper.py` |
| Stealth browser | `superfood/core/browser.py` |
| Anti-bot helpers | `superfood/core/anti_bot.py` |
| GrabFood scraper | `superfood/scrapers/grabfood.py` |
| GoFood scraper | `superfood/scrapers/gofood.py` |
| ShopeeFood scraper | `superfood/scrapers/shopeefood.py` |
| DTOs | `superfood/parsers/schemas.py` |
| Parser tests | `tests/unit/test_grabfood_parser.py` |
| Live capture fixtures | `tests/fixtures/grabfood_search.json`, `grabfood_merchant.json` |

### Advantages

- **Zero merchant onboarding required** — covers the entire market immediately
- **Low operational overhead** — once proxy pool is configured, runs unattended
- **Competitive intelligence** — data on restaurants outside SuperFood's customer base
- **Proven effective** — successfully captured 128 Jakarta merchants from GrabFood

### Disadvantages

- **Fragile** — platform API changes break parsers (mitigated by fixture regression tests)
- **Rate-limited** — datacenter IPs hit 429 within seconds on GrabFood
- **WAF-blocked** — GoFood is blocked by Tencent Cloud + Akamai; requires residential proxy
- **Domain decommissioned** — ShopeeFood Indonesia's web frontend no longer exists
- **Legal grey zone** — violates platform Terms of Service
- **Limited data** — public listings expose only ~8 fields per restaurant

### Infrastructure Requirements

| Requirement | Config | Status |
|-------------|--------|--------|
| Residential proxy pool | `PROXY_POOL_URL` in .env | ⚠️ Not configured (default: `None`) |
| PostgreSQL | `docker compose up postgres` | ✅ Ready |
| Playwright + Chromium | `playwright install chromium` | ✅ Installed |
| Raw payload archive | `raw_archive_local_path` | ✅ Configured |

---

## Tier 2 — Mobile-Application Reverse Engineering

### Purpose

Recover ShopeeFood data access (web frontend decommissioned) and provide a fallback for GoFood when WAF blocks all proxy traffic.

### How It Would Work

1. Android emulator (Genymotion) or rooted physical device
2. `mitmproxy` as HTTPS proxy with custom CA certificate
3. `frida` with certificate-pinning bypass script
4. Drive the app through target flows (browse merchants, open menu)
5. Capture endpoint URLs, signed-header recipes, HMAC secret keys from APK (via `jadx`)
6. Re-implement as `httpx` calls with captured headers

### Status

> **Not yet implemented.** Recipe and vendor recommendations exist in [`docs/strategy.md`](strategy.md). This tier requires dedicated infrastructure (ID-region VM with physical device) and is sensitive to app updates.

### Why This Exists as Documentation

- ShopeeFood Indonesia has **no public web frontend** — the only non-merchant path is mobile API reverse engineering
- Mobile APIs are **significantly harder to block** than web scraping because they mimic genuine app traffic
- The recipe costs ~$50/month vs $300-800 for residential proxy pools

---

## Tier 3 — Merchant Portal Integration ⭐

### Purpose

**Production-recommended primary lane.** Each restaurant authenticates with their own GoBiz / GrabMerchant / Shopee Seller credentials, and the scraper acts *as the merchant* to pull data from official portal APIs.

### How It Works

```
Merchant UI → Login flow → Session cookie / JWT → Fernet-encrypted vault → Authenticated scraper → DTOs → Postgres
```

1. **Self-serve onboarding**: Merchant visits the SuperFood app, selects their platform, and logs into their portal through an embedded browser flow
2. **Credential vault** (`superfood/auth/vault.py`): Session tokens are encrypted with Fernet (symmetric key sourced from KMS in production) and stored in `merchant_accounts.encrypted_session`
3. **Authenticated scraping**: Portal scrapers (`superfood/scrapers/merchant/*`) use the stored sessions to call merchant endpoints directly — no anti-bot war
4. **Session refresh**: `MerchantAuthenticator.refresh_session()` handles token expiry automatically
5. **TOTP support**: Shopee Seller 2FA is handled via encrypted TOTP seeds in the vault

### Code References

| Component | Location |
|-----------|----------|
| Base authenticator | `superfood/auth/base.py` |
| GoBiz (GoFood) auth | `superfood/auth/gobiz.py` |
| GrabMerchant auth | `superfood/auth/grabmerchant.py` |
| Shopee Seller auth | `superfood/auth/shopee_seller.py` |
| Credential vault | `superfood/auth/vault.py` |
| Base merchant scraper | `superfood/scrapers/merchant/_base.py` |
| GoBiz scraper | `superfood/scrapers/merchant/gobiz.py` |
| GrabMerchant scraper | `superfood/scrapers/merchant/grabmerchant.py` |
| Shopee Seller scraper | `superfood/scrapers/merchant/shopee_seller.py` |
| DB migration | `migrations/versions/0002_merchant_accounts.py` |
| Vault tests | `tests/unit/test_vault.py` |

### Advantages

- **95%+ reliability** — authenticated merchant traffic is treated as first-class by all platforms
- **Legally clean** — every platform's merchant agreement allows delegation to third-party analytics tools
- **Richer data** — merchant dashboards expose ~50 fields per restaurant (orders, GMV, customer demographics, complaint categories) vs ~8 from public scraping
- **No anti-bot war** — no WAF, no rate limits, no fingerprint masking
- **Self-serve scaling** — merchants onboard themselves via the dashboard UI
- **Production-ready** — fully implemented with UI, API, vault, and session management

### Disadvantages

- **Coverage limited to opted-in restaurants** — requires customer acquisition
- **2FA handling** — Shopee Seller requires TOTP seed management (implemented but needs operator mediation for initial setup)
- **Portal changes** — platform portal redesigns can break scrapers (mitigated by alerts)

---

## Tier 4 — Partner / Open Platform API

### Purpose

The long-term sustainable lane: contractual, sanctioned, legally clean data access via official partner APIs.

### Status per Platform

| Platform | Program | Lead Time |
|----------|---------|-----------|
| GrabFood | Grab Partner Insights API | 6-12 weeks |
| GoFood (Gojek) | Gojek Partner / GoBiz Open | 8-16 weeks |
| ShopeeFood | Shopee Open Platform | 4-8 weeks |

### Recommendation

Start BD conversations **in parallel with shipping Tier 3**. By the time Tier 3 covers 100+ restaurants, there is leverage to negotiate Tier 4 terms.

---

## Tier Comparison

| Criteria | Tier 1 (Public Scrape) | Tier 2 (Mobile RE) | Tier 3 (Merchant) ⭐ | Tier 4 (Partner API) |
|----------|:---------------------:|:------------------:|:--------------------:|:--------------------:|
| **Reliability** | 60-80% | 70-90% | 95%+ | 99%+ |
| **Cost/month** | $300-800 | ~$50 | ~$0 | $0-enterprise |
| **Legal posture** | Grey (ToS) | Grey (DMCA) | **Clean** | **Clean** |
| **Data depth** | ~8 fields | ~15 fields | ~50 fields | Full |
| **Setup time** | Hours | Weeks | Days | Months |
| **Coverage** | Full market | Full market | Opted-in only | Full market |
| **Fragility** | High | Very High | Low | Very Low |
| **Code status** | ✅ Implemented | ⚠️ Recipe only | ✅ Implemented | ⚠️ BD phase |

---

## Platform Status Matrix

| Platform | Tier 1 (Public) | Tier 2 (Mobile) | Tier 3 (Merchant) ⭐ | Tier 4 (Partner) |
|----------|:--------------:|:---------------:|:-------------------:|:----------------:|
| **GrabFood** | ⚠️ Requires residential proxy for production | N/A | ✅ Ready | ⏳ BD |
| **GoFood** | ❌ Blocked by WAF | ⚠️ Recipe | ✅ Ready | ⏳ BD |
| **ShopeeFood** | ❌ Domain decommissioned | ⚠️ Recipe | ✅ Ready | ⏳ BD |

---

## Engineering Decisions

### Why DTOs Are the Contract

Every scraper produces standardized Pydantic DTOs (`RestaurantDTO`, `MenuItemDTO`, `PromotionDTO`). The persistence pipeline consumes DTOs — it never depends on platform-specific JSON shapes. Adding a new platform or tier means implementing a new scraper that produces the same DTOs. No pipeline changes needed.

### Why Menus Are Immutable Snapshots

Menu items are stored with a `(restaurant_pk, fingerprint(category+name), captured_at)` unique constraint. This means:
- Re-runs never duplicate data within the same run
- Every price change is recorded as a new row
- Time-series analytics are trivially queryable

### Why Two Queue Backends

- **Celery beat** is the default — lightweight, zero-infrastructure beyond Redis
- **Airflow DAG** is provided for teams that need richer dependency graphs, SLA tracking, and per-task retry policies
- Both are configured and ready; choose based on operational preference

### Why Circuit Breaker

After N consecutive `TransientScrapeError` (429, 5xx, proxy timeout), the circuit breaker pauses all scraping for that platform for `COOLDOWN_SECONDS`. This prevents:
- Hammering a rate-limited platform
- Wasting proxy budget on blocked endpoints
- Cascading failures across the worker pool

---

## Anti-Bot Architecture

Seven defense layers, all wired in `superfood/core/`:

| Layer | Implementation | Location |
|-------|---------------|----------|
| 1. Residential proxy pool | Round-robin over `PROXY_POOL_URL` | `anti_bot.py::ProxyPool` |
| 2. User-Agent rotation | 100+ real-browser UA pool | `utils/user_agents.txt` |
| 3. Fingerprint randomization | Viewport, timezone, geolocation, locale | `browser.py::StealthBrowser` |
| 4. Stealth init script | Masks `navigator.webdriver`, plugins, Chrome | `anti_bot.py::STEALTH_INIT_SCRIPT` |
| 5. Jittered delays | `random.uniform(MIN_DELAY_MS, MAX_DELAY_MS)` | `base_scraper.py` |
| 6. Exponential backoff | Tenacity retry on `TransientScrapeError` | `base_scraper.py` |
| 7. Circuit breaker | Pause platform after N consecutive failures | `utils/config.py` |

---

## Deployment Architecture

```text
┌──────────────┐
│   Ingress    │  Cloud Load Balancer + TLS
└──────┬───────┘
       ▼
┌──────────────────────┐
│   FastAPI (3 pods)   │  Rate-limited, API-key authenticated
└──────┬───────────────┘
       ▼
┌──────────────────────┐      ┌──────────────────────┐
│   PostgreSQL 16      │      │   Redis / Memorystore │
│   (Cloud SQL / RDS)  │      │   (Queue + Cache)     │
└──────────────────────┘      └──────────────────────┘
       ▲                              ▲
       │                              │
┌──────┴──────────────┐      ┌───────┴──────────────────┐
│  Celery Worker Pool │◀─────│  Celery Beat / Airflow   │
│  - scrape (4)       │      │  (Scheduler)             │
│  - parse  (16)      │      └──────────────────────────┘
│  - export (2)       │
└──────┬──────────────┘
       │
       ▼
┌──────────────────────┐
│  Proxy Pool          │  Bright Data / Smartproxy (ID residential)
└──────────────────────┘
```

---

## Monitoring & Observability

| Tool | Purpose |
|------|---------|
| **Prometheus** | Scrape success rate, duration, retry count, proxy health |
| **Grafana** | Dashboard: request rate, error rate, latency p50/p95/p99, worker queue depth, circuit breaker status |
| **Loguru** | Structured JSON logs → Fluent Bit → Loki / CloudWatch |
| **OpenTelemetry** | Tracing on FastAPI + Celery tasks |
| **Alerts** | Success rate < 90% over 30 min, zero rows for > 2 cycles |

---

## Scaling Strategy

| Bottleneck | Solution |
|------------|----------|
| IP/CAPTCHA rejection | Larger residential pool, more diverse mobile UAs |
| Browser CPU | Limit Playwright to discovery; HTTP-only for detail |
| Postgres write throughput | Partition `menu_items` by month |
| Celery queue depth | HPA workers on queue length (KEDA `redis-list`) |
| Coverage breadth | Add cities to `DEFAULT_CITIES` |
| Latency to BigQuery | Debezium CDC for streaming (vs nightly COPY) |

---

## Legal & Compliance

Public scraping of GoFood, GrabFood, and ShopeeFood violates their Terms of Service and exposes operators to UU ITE / UU PDP risk in Indonesia.

The **recommended production posture** is:
1. **Tier 3 (Merchant opt-in)** as the primary product — each merchant authenticates with their own credentials
2. **Tier 4 (Partner API)** as the long-term sustainable lane
3. **Tier 1 (Public scraping)** as R&D / fallback only, with aggressive rate limiting

See [`docs/legal-and-ethics.md`](legal-and-ethics.md) for the full legal analysis.
