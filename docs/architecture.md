# SuperFood OFD Data Pipeline — Architecture

## 1. Goals & non-goals

**Goals**

- Continuously discover restaurants, menus, promotions, and reviews from
  GoFood, GrabFood, and ShopeeFood across the top Indonesian cities.
- Land everything in a normalized PostgreSQL OLTP store and a BigQuery analytics
  store, with raw HTML/JSON archived in S3 for re-parsing.
- Expose the cleaned data via a REST API and bulk JSON/CSV exports.
- Operate within reasonable cost (<US$1.5k / month at 5 cities × daily cadence).

**Non-goals**

- Real-time order placement or write actions.
- Uplift to >100 cities without a partner-API agreement (legal/compliance risk).
- Bypassing CAPTCHAs that require genuine human input.

---

## 2. Logical pipeline

```
                          ┌──────────────┐
              cron / DAG  │  Scheduler   │   (Celery beat or Airflow)
                          └──────┬───────┘
                                 │ enqueue (platform, city)
                                 ▼
                          ┌──────────────┐
                          │  Discovery   │   StealthBrowser → listing JSON
                          │  Scrapers    │   yields RestaurantDTO
                          └──────┬───────┘
                                 │ Celery fan-out (one task per restaurant)
                                 ▼
                          ┌──────────────┐
                          │  Detail      │   httpx + cookies/JWT from browser
                          │  Scrapers    │   yields MenuItemDTO / PromotionDTO
                          └──────┬───────┘
                                 │
                                 ▼
                          ┌──────────────┐
                          │  Parsers +   │   Pydantic validation, IDR cleanup,
                          │  Cleaners    │   rating/review-count normalization
                          └──────┬───────┘
                                 │
                                 ▼
                          ┌──────────────┐
                          │  Persistence │   Upsert restaurants, snapshot menus
                          │  (Postgres)  │   (immutable rows for time series)
                          └──────┬───────┘
                                 │  CDC (Debezium) / scheduled COPY
                                 ▼
                          ┌──────────────┐         ┌──────────────┐
                          │  Analytics   │ ◀─────  │  S3 (raw +   │
                          │  (BigQuery)  │         │  snapshots)  │
                          └──────┬───────┘         └──────────────┘
                                 │
                                 ▼
                          ┌──────────────┐
                          │  Export API  │   FastAPI: REST + JSON/CSV streaming
                          └──────────────┘
```

Why this shape:

- **Discovery and Detail are separate tasks.** Discovery is browser-heavy (one
  pageload + scroll); Detail is HTTP-only after cookies are minted. Splitting
  them lets us scale the cheap part horizontally.
- **DTOs are the only contract** between scrapers and persistence. Adding a
  new platform = implement `BaseScraper`, register in `scrapers/__init__.py`.
- **Menus are immutable snapshots.** Re-running the pipeline appends rows; the
  `(restaurant_pk, fingerprint, captured_at)` UNIQUE prevents duplicate writes
  inside the same run while still recording every price change.

---

## 3. Anti-bot strategy

| Threat                 | Mitigation                                                                                  |
| ---------------------- | ------------------------------------------------------------------------------------------- |
| IP rate-limiting / 403 | Residential proxy pool (Bright Data/Smartproxy) keyed to ID exits, rotated per session.     |
| TLS fingerprinting     | Playwright Chromium + `playwright-stealth` patches (`navigator.webdriver`, plugins, langs). |
| JS challenges          | Always use a real browser for the *first* page-load to collect cookies; reuse for httpx.    |
| Behavioral profiling   | Random viewport, random UA, random delay (1.5–4.5s), human-like scroll + mouse jitter.      |
| Account-locked APIs    | Treat 401/403 as `TransientScrapeError` → tenacity exponential backoff, swap proxy.         |
| CAPTCHA                | Forward to 2Captcha worker queue; if rate exceeds budget, pause that platform for 1h.       |
| Honeypot links         | Allowlist URLs by regex; never follow arbitrary anchors from listing pages.                 |

Per-domain concurrency is capped by `MAX_CONCURRENCY_PER_DOMAIN` (default 2).
Celery worker concurrency × proxy diversity gives us linear scale-out without
hammering any single IP.

---

## 4. Data model

See `migrations/versions/0001_initial.py` for the canonical DDL.

```
restaurants                         (1) ────< (N) menu_items
  id PK                                           id PK
  (platform, restaurant_id) UNIQUE                restaurant_pk FK
  restaurant_name                                 menu_name
  city, location_lat, location_lng                price, discount, final_price
  category                                        is_bestseller, is_promo
  rating, total_reviews                           fingerprint  (sha256)
  delivery_fee, estimated_delivery_time           captured_at
  url
  first_seen_at, last_seen_at      (1) ────< (N) promotions
                                                  id PK
                                                  restaurant_pk FK
                                                  promo_title, promo_type, promo_percentage
                                                  promo_conditions
                                                  valid_from, valid_until
                                                  captured_at

                                   (1) ────< (N) reviews
                                                  id PK
                                                  restaurant_pk FK
                                                  reviewer, rating, comment
                                                  posted_at, captured_at
```

Indexes worth calling out:

- `restaurants(city)` and `restaurants(rating)` — almost every analytics query
  filters on these.
- Menu uniqueness is a composite of restaurant + content fingerprint + capture
  time so we never collapse a real price change.

For OLAP we mirror the same schema in BigQuery via a daily Debezium → Pub/Sub
→ Dataflow (or simpler: nightly `COPY` to S3 → BigQuery transfer).

---

## 5. Scheduler & cadences

| Cadence | Trigger                                  | Purpose                                                       |
| ------- | ---------------------------------------- | ------------------------------------------------------------- |
| 6h      | Celery beat `discover-every-6h`          | Refresh restaurant listings — catches new openings & ratings. |
| Daily   | Celery beat `scrape-menus-daily`         | Re-pull menus + promos for every recently-seen restaurant.    |
| Weekly  | Celery beat `export-snapshot-weekly`     | Full COPY → S3 → BigQuery sync for analytics.                 |
| On-demand | `poetry run superfood run-once`        | Manual invocation; useful for one-off backfills.              |

Airflow DAG (`airflow/dags/superfood_daily.py`) is provided as an alternative
when you need richer dependency graphs or per-task SLAs.

---

## 6. Export API

FastAPI (`superfood/api/main.py`) exposes:

- `GET /v1/restaurants?platform=&city=&min_rating=`
- `GET /v1/restaurants/{id}` — detail with menus & promos
- `GET /v1/menus?is_promo=true&platform=gofood`
- `GET /v1/promotions`
- `GET /v1/exports/json?entity=restaurants` — streaming JSON
- `GET /v1/exports/csv?entity=menus` — streaming CSV

For BI tools, point Looker / Metabase directly at the PostgreSQL replica or
BigQuery dataset; the REST API is for app integrations.

---

## 7. Deployment

**Dev:** `docker compose up` — Postgres, Redis, API, worker, beat, Flower.

**Prod (recommended):**

```
        ┌────────────┐
        │  Ingress   │  (Cloud Load Balancer + TLS)
        └─────┬──────┘
              ▼
        ┌────────────────────────┐
        │ FastAPI Deployment     │  (3 pods, HPA on CPU)
        └─────┬──────────────────┘
              ▼
        ┌────────────────────────┐
        │ Cloud SQL / RDS        │  PostgreSQL 16, HA, daily backups
        └────────────────────────┘
              ▲
              │
        ┌────────────────────────┐    ┌────────────────────────┐
        │ Celery worker pool     │ ─▶ │ Proxy pool (Smartproxy)│
        │  - scrape queue (4)    │    └────────────────────────┘
        │  - parse queue  (16)   │
        │  - export queue (2)    │
        └─────┬──────────────────┘
              ▼
        ┌────────────────────────┐
        │ Redis (Memorystore)    │
        └────────────────────────┘
              ▲
        ┌─────┴──────────────────┐
        │ Celery beat (1 pod)    │
        │ or Airflow (separate)  │
        └────────────────────────┘
```

Helm chart skeleton lives in `deploy/helm/` (TODO — wired into the same
`Dockerfile`). All secrets come from GCP Secret Manager / AWS SM.

---

## 8. Observability

- **Logs:** loguru emits JSON to stdout → Fluent Bit → Loki / CloudWatch.
- **Metrics:** `prometheus_client` exposes per-platform success rate, scrape
  duration, retry count, and proxy health on `/metrics`.
- **Tracing:** OpenTelemetry SDK on FastAPI + Celery (`@celery.signal`).
- **Alerts:** Grafana — alert when success_rate < 90% over 30 min, or when
  any platform produces zero rows for >2 cycles.

---

## 9. Scaling strategy

| Bottleneck                | Lever                                                           |
| ------------------------- | --------------------------------------------------------------- |
| IP/CAPTCHA rejection      | Bigger residential pool, more diverse mobile UAs.               |
| Browser CPU               | Limit Playwright to discovery; HTTP-only for detail when possible. |
| Postgres write throughput | Partition `menu_items` by month; vacuum on schedule.            |
| Celery queue depth        | HPA workers on queue length (KEDA `redis-list` trigger).        |
| Coverage breadth          | Add cities to `DEFAULT_CITIES`; gate by SLA cost budget.        |
| Latency to BigQuery       | Switch from nightly COPY → Debezium CDC for streaming.          |

For 10× traffic: shard the discovery queue by city (one beat schedule per city),
move BigQuery sync to streaming, and migrate Celery to KEDA-driven autoscaling
on GKE.

---

## 10. Roadmap

1. Wire `playwright-stealth` 2.x and verify against Cloudflare Turnstile.
2. Add a `merchants_optin` table so authenticated restaurants pull *their own*
   data via official partner API instead of public scraping.
3. Add ML-based dedup on restaurant_name + lat/lng for cross-platform matching
   (so SuperFood can show "your restaurant" across all 3 apps in one view).
4. Add price-elasticity analytics view on top of menu snapshots.
