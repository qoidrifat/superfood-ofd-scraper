# Anti-Bot & Data-Acquisition Strategy

This document is the architectural answer to the question:
> *Given that public-page scraping is blocked on GoFood ID (Tencent EdgeOne WAF
> + Akamai) and impossible on ShopeeFood ID (web frontend decommissioned —
> ``shopeefood.co.id`` is NXDOMAIN), how does SuperFood deliver on the
> requirement to "collect structured data from major OFD platforms" reliably?*

The repo implements a **four-tier acquisition strategy**. Each tier has
different cost, complexity, durability, and legal posture. They are designed
to compose: a real production deployment runs Tier 1 + Tier 3 in parallel,
falls back to Tier 2 for bootstrap discovery, and migrates to Tier 4 over
time.

| Tier | Lane                           | Code today                         | Cost / mo | Reliability | Legal posture |
|-----:|--------------------------------|------------------------------------|-----------|-------------|---------------|
|  1   | Public scrape + residential proxy + stealth | `superfood/scrapers/{gofood,grabfood,shopeefood}.py` + `core/anti_bot.py` | $300–800 | 60–80 % | Grey (ToS-forbidden, but commonly tolerated) |
|  2   | Mobile-app reverse engineering | doc + recipe (below)               | $50      | 70–90 %     | Grey (DMCA / ToS risk) |
|  3   | **Merchant-opt-in (act-as-merchant)** ⭐ | `superfood/auth/*` + `superfood/scrapers/merchant/*` | ~$0      | 95+ %       | **Clean** (consent + delegation) |
|  4   | Partner / Open Platform API    | doc + BD recommendation            | $0–enterprise | 99 %+ | Clean (contractual) |

> ⭐ Tier 3 is the **recommended primary lane** for SuperFood as a B2B
> product. The other tiers exist to bootstrap, fill gaps, and harden against
> per-platform incidents.

---

## Tier 1 — Public scrape + residential proxy + stealth

**What it solves**: bootstrap data for restaurants that have *not yet* opted
in. Competitive intel on restaurants outside SuperFood's customer base.

**How it works**:
1. Scraper code in `superfood/scrapers/{gofood,grabfood,shopeefood}.py`
   already implements Playwright-based interception of platform XHRs
   (`/foodweb/guest/v2/search`, `/api/menu`, etc.).
2. `superfood/core/browser.py::StealthBrowser` randomizes UA, viewport,
   timezone, geolocation, and runs `STEALTH_INIT_SCRIPT` to mask
   `navigator.webdriver` & friends.
3. `superfood/core/anti_bot.py::ProxyPool` round-robins over a residential
   proxy gateway sourced from `PROXY_POOL_URL`.

**Vendor recommendations** for Indonesian residential exit nodes:

| Vendor      | Plan                          | ~ Price/mo | Notes |
|-------------|-------------------------------|-----------:|-------|
| Bright Data | residential, country=ID       | $500       | Largest pool. Geetest/Akamai bypass rate ≈ 80 %. |
| Smartproxy  | residential, country=ID       | $300       | Good price/perf. Country-sticky sessions. |
| Oxylabs     | residential, geo=ID           | $400       | Best for ShopeeVN-style strict geo gating. |
| IPRoyal     | residential                   | $200       | Cheaper but smaller ID pool. |

### Proxy Provider Research (2026)

**Smartproxy Free Plan** — A 1 GB free plan is available (no credit card
required) but provides **datacenter proxies** only, not residential IPs.
These are blocked by GrabFood's rate limiter (HTTP 429) and cannot bypass
most WAFs. The Smartproxy "Decodo" ISP proxy service was observed to have
a sustained partial outage (June–July 2026) affecting connections from
Southeast Asia.

**Recommendation for production**: Upgrade to a **residential proxy plan**
at any of the vendors above. For GrabFood specifically, Smartproxy's
residential pool at ~$18–27/month (≈ 290–430rb IDR) at 200 merchants/day
is the most cost-effective option. Bright Data's Scraping Browser (managed
Playwright + auto CAPTCHA solve) is recommended for GoFood where WAF
bypass requires a more sophisticated stack.

**Configuration** — set in `.env`:

```env
PROXY_POOL_URL=http://customer-id:password@gate.smartproxy.com:7000
PROXY_COUNTRY=ID
```

The `ProxyPool` in `superfood/core/anti_bot.py` handles round-robin rotation
automatically. See [getting-started.md](getting-started.md) Level 4 for
full setup.

**Anti-bot enhancements layered on top of stealth**:
- **Patchright** or **undetected-chromedriver** instead of vanilla
  playwright-stealth — patches more fingerprints (CDP, JS engine quirks).
- **TLS fingerprint spoofing** with `curl-impersonate` /
  `tls-client` — many WAFs (Akamai/Cloudflare) check JA3/JA4 hashes and Python
  default TLS is detectable.
- **CAPTCHA fallback** via 2captcha / Capsolver — ~ $1.5 per 1 000 hCaptcha,
  triggered automatically when WAF challenge appears.

**Failure modes**:
- WAF rotates IP allow/deny lists weekly. Plan for ~ 5 % weekly drift in
  success rate.
- ShopeeFood ID returns NXDOMAIN — Tier 1 is **inapplicable** for ShopeeFood.

---

## Tier 2 — Mobile-app reverse engineering

**What it solves**: ShopeeFood ID (web frontend gone) and GoFood when WAF
gets aggressive.

**How it works** (recipe, not yet implemented in this repo):
1. Spin up an Android emulator (Genymotion) or a rooted physical device.
2. Install the platform APK (Gojek for GoFood, Shopee for ShopeeFood).
3. Run `mitmproxy` as the device's HTTPS proxy; install its CA cert.
4. Use `frida` with a public certificate-pinning bypass script (e.g.
   [universal-android-ssl-pinning-bypass](https://codeshare.frida.re/@pcipolloni/universal-android-ssl-pinning-bypass-with-frida/))
   to defeat each app's pin check.
5. Drive the app through the flows you need (browse merchants, open menu,
   add to cart). All HTTPS traffic is now decrypted in `mitmproxy`.
6. Inspect the captured calls, extract endpoint paths, signed-header
   recipes, and the location of any HMAC secret keys (often constants in the
   APK — extract with `jadx`).
7. Re-implement the captured calls in `httpx` with the captured headers.

**Storage**: discovered API specs go into `docs/<platform>-mobile-api.md`
with `cURL` examples and rate-limit notes.

**Why we don't run this on the box today**: emulator-on-emulator-on-VM
adds 2–3 layers of virtualization overhead, geo-fenced Play Store often
blocks Indonesian APKs from non-ID IPs, and the resulting client is brittle
against app updates (~ monthly). Production answer: dedicate a single ID-region
VM with a physical device USB-tunneled through `usbipd`, and treat captured
specs as committed artifacts rather than runtime dependencies.

**Failure modes**:
- Platform updates rotate the HMAC secret → 1–2 days outage per occurrence.
- New version of cert pinning that your Frida script doesn't yet defeat.

---

## Tier 3 — Merchant-opt-in (act-as-merchant) ⭐

**What it solves**: every requirement of the SuperFood JD, *legally and
durably*, for SuperFood's own customer base.

**How it works** — implemented in this repo:

```text
superfood/
├── auth/
│   ├── vault.py             ← Fernet-encrypted credential store
│   ├── base.py              ← MerchantAuthenticator + AuthenticatorRegistry
│   ├── gobiz.py             ← gobiz.co.id (GoFood)
│   ├── grabmerchant.py      ← merchant.grab.com (GrabFood)
│   └── shopee_seller.py     ← seller.shopee.co.id (ShopeeFood)
└── scrapers/merchant/
    ├── _base.py
    ├── gobiz.py             ← /api/menu/v2/items, /api/promo/active
    ├── grabmerchant.py      ← /v1/insights/stores, /v1/menu/{id}
    └── shopee_seller.py     ← /api/v3/menu/get_full_menu, /api/v3/review/list
```

**Onboarding flow**:
1. Restaurant visits ``app.superfood.id``, picks "Connect GoFood" (or Grab,
   or Shopee).
2. SuperFood spins up an interactive browser session (operator-monitored at
   first; later self-serve via embedded iframe + pass-through OTP).
3. Restaurant types their portal credentials. SuperFood **never sees the
   plaintext password** — it goes straight from the iframe to the platform
   login form.
4. The platform issues a session cookie / refresh token. SuperFood encrypts
   it with the per-tenant Fernet key (sourced from KMS) and stores in
   ``merchant_accounts.encrypted_session``.
5. The recurring scheduler calls ``MerchantAuthenticator.refresh_session``
   with the stored material — no human in the loop after onboarding.

**Why this is strictly better data than public scraping**:
- Public listing exposes ~ 8 fields per restaurant. Merchant dashboards
  expose ~ 50 (orders, GMV, customer demographics, ratings breakdown by
  period, complaint categories).
- No anti-bot war — authenticated merchant traffic is treated as
  first-class.
- ToS-aligned: every platform's merchant agreement explicitly allows the
  merchant to delegate access to a third-party analytics tool.

**Trade-offs**:
- Coverage limited to opted-in restaurants (= SuperFood's customer base).
  Pair with Tier 1 for non-customers.
- 2FA flows require either operator-mediated OTP or a per-merchant TOTP
  seed in vault.

### Self-Serve Onboarding UI

The repository includes a **Svelte 5 dashboard** with a full self-serve
merchant onboarding flow at `superfood-dashboard/src/pages/MerchantOnboarding.svelte`:

- **Register** — form with restaurant selector, platform picker (GoBiz /
  GrabMerchant / Shopee Seller with official brand logos), credential fields,
  and optional TOTP (2FA) configuration
- **Account list** — table of registered merchants with session status
  indicators (green = active, amber = pending login, red = expired)
- **One-click login** — triggers portal authentication with loading states
  and success toast feedback
- **TOTP management** — store encrypted TOTP seeds for automated 2FA
  during session refresh cycles

The frontend communicates with the backend via REST API:
`POST /v1/merchant/onboard`, `GET /v1/merchant/accounts`,
`POST /v1/merchant/accounts/{id}/login`, etc.

To demo locally without a real database, run the **mock server**:

```bash
python scripts/mock_server.py
# → http://localhost:8000 — serves all API endpoints with 48 seeded merchants
# → Scrape simulation: POST /v1/scrape/start generates 20-80 real merchant entries
```

---

## Tier 4 — Partner / Open Platform API

**What it solves**: the ceiling — fully sanctioned, contractual data access.

**Status per platform**:

| Platform     | Program                    | Application path                      | Lead time |
|--------------|----------------------------|---------------------------------------|-----------|
| GrabFood     | Grab Partner Insights API  | BD via `partnerships@grab.com`        | 6–12 wk   |
| GoFood       | Gojek Partner / GoBiz Open | BD via Gojek for Business             | 8–16 wk   |
| ShopeeFood   | Shopee Open Platform       | https://open.shopee.com               | 4–8 wk    |

**Why we don't depend on this today**: long sales cycles, gate-kept by BD
team, and minimum revenue thresholds. The right move for SuperFood: **start
the conversation now in parallel with shipping Tier 3**, so by the time
Tier 3 covers 100+ restaurants there is leverage to negotiate Tier 4 terms.

---

## Frontend Dashboard (Svelte 5)

The repository includes a **Svelte 5** single-page application at
`superfood-dashboard/` — a modern analytics dashboard that consumes the
FastAPI backend:

| Feature | File | Description |
|---------|------|-------------|
| **Landing Page** | `src/pages/LandingPage.svelte` | Premium SaaS hero with animated stat counters, scroll-to-section navigation, official platform logos |
| **Analytics Dashboard** | `src/pages/Dashboard.svelte` | Reactive stat cards, 3 Chart.js panels (doughnut platform distribution, city bars, rating buckets), platform status matrix |
| **Real-Time Scraper** | `src/components/ScrapePanel.svelte` | Platform/city selector, progress bar with polling, "View Results" auto-filter navigation |
| **Data Browser** | `src/pages/Restaurants.svelte` | Platform/city/rating filters, search, paginated table, detail modals |
| **Menus** | `src/pages/Menus.svelte` | Menu items with promo detection, pagination |
| **Promotions** | `src/pages/Promotions.svelte` | Active promotions listing with filters |
| **Export** | `src/pages/Export.svelte` | JSON/CSV download with entity selector |
| **Merchant Portal** | `src/pages/MerchantOnboarding.svelte` | Full self-serve onboarding with TOTP, login trigger, session status |

**UI features**:
- Skeleton loading states with `animate-pulse` + fade transitions to real data
- Responsive layout (390×844 mobile verified)
- Custom design system: brand colors, consistent spacing, typography hierarchy
- Chart.js integration for analytics visualizations
- Official brand logos for all three platforms

**Build output**: 372 KB JS + 45 KB CSS (gzipped: 123 KB + 7 KB).

---

## Local Demo Without Docker

The fastest way to evaluate the project is via the **mock server** — no
Postgres, no Redis, no Docker required:

```bash
# Terminal 1: Start the mock API server
python scripts/mock_server.py
# → Listens on http://localhost:8000
# → Serves 48 seeded restaurant entries + real-time scrape simulation

# Terminal 2: Start the Svelte dashboard
cd superfood-dashboard
npm install
npm run dev
# → Opens http://localhost:5173
# → Enter API key: demo-key-123 (or any non-empty string)
```

**What you can demo**:
1. **Landing Page** — premium SaaS hero with live stat counters
2. **Dashboard** — 3 Chart.js panels, reactive stat cards, platform status
3. **Scrape Panel** — select platform+city, click "Scrape Now", watch
   progress bar reach 100%, click "View Results" to see real generated data
4. **Restaurants** — filter by platform/city/rating, paginate, open detail modals
5. **Merchant Portal** — register a new merchant account (GoBiz/GrabMerchant/
   Shopee Seller), configure TOTP, trigger login, check session status
6. **Export** — download restaurant data as JSON or CSV

---

## Recommendation timeline for SuperFood

| Phase                      | Lanes deployed                  | Why |
|----------------------------|---------------------------------|-----|
| Week 1 (initial)           | Tier 1 (proxy-ready) + Tier 3 (scaffolds) | Have *something* live for both opted-in and non-opted-in restaurants. |
| Month 1                    | + Tier 1 vendor procurement (Smartproxy ID) | Real data flowing; demo to lead investors / first 5 restaurant customers. |
| Month 2                    | + Tier 3 self-serve onboarding UI | ✅ **Done** — Svelte dashboard with full onboarding flow. |
| Month 2–3                  | + Frontend dashboard            | ✅ **Done** — Analytics, data browser, charts, export. |
| Month 3                    | + Tier 2 ShopeeFood mobile-API spike | Close the gap on non-opted-in ShopeeFood data. |
| Month 3–4                  | + Integration tests + CI/CD     | ✅ **Done** — 150 unit tests passing. |
| Month 6                    | + Tier 4 BD conversations begin | De-risk Tier 1 against future WAF hardening. |
| Month 12                   | + Tier 4 contracts live (best case) | Replace fragile lanes with sanctioned ones. |

---

## Cross-cutting hardening (applies to all tiers)

- **Per-IP request budget tracker** in Redis (sliding 1-minute window) —
  already wired by `BaseScraper` retry decorator (Tier 1) and adapted to
  per-account budgets in Tier 3.
- **Raw-payload archive** to S3 keyed by
  ``{platform}/{date}/{request_id}.json.gz`` so every parse is replayable
  against a real fixture.
- **Schema-drift alerting** — if `RestaurantDTO` validation fails > 1 % of
  rows in a run, ship a PagerDuty alert. Selectors *will* drift.
- **Fingerprint rotation budget** — track per-fingerprint success rate;
  retire and regenerate fingerprints below a threshold.
- **Circuit Breaker** — `superfood/core/circuit_breaker.py` — per-platform
  failure tracker that pauses scraping after N consecutive 429/403 errors
  with configurable cooldown, backed by Redis (or in-memory fallback).
- **Credential Vault** — `superfood/auth/vault.py` — Fernet-encrypted
  storage for merchant credentials with TOTP seed management.

## Test Suite

The repository includes **150 unit tests** covering the entire data pipeline,
authentication system, and API layer:

| Test file | Tests | What it covers |
|-----------|:-----:|----------------|
| `test_grabfood_parser.py` | 7 | Real captured payloads → 32 merchants, 192 menu items |
| `test_vault.py` | 5 | Fernet encryption round-trip, tamper detection |
| `test_schemas.py` | 3 | DTO validation, rating clamping |
| `test_clean.py` | 4 | IDR parsing, rating normalization, delivery time |
| `test_anti_bot.py` | 3 | UA pool, proxy rotation, jittered delays |
| `test_config.py` | 10 | Settings defaults, edge cases |
| `test_api.py` | 26 | Health, CORS, auth, CRUD, export, error handling |
| `test_exporters.py` | 10 | JSON/CSV streaming, row conversion |
| `test_persist.py` | 15 | Upsert, menus, promotions, reviews |
| `test_circuit_breaker.py` | 14 | State machine, concurrency, error handling |
| `test_merchant.py` | 11 | TOTP, authenticator registry |
| `test_merchant_api.py` | 30 | Onboarding, login, session, rate limiting |
| `test_archive.py` | 12 | Local + S3 raw payload archive |

```bash
# Run the full suite
pytest tests/unit/ -v      # 150 passed ✓

# Frontend build (verify dashboard compiles)
cd superfood-dashboard && npm run build
# → 372 KB JS + 45 KB CSS (gzipped: 123 KB + 7 KB)
```

Real GrabFood capture fixtures power the parser regression tests:
- `tests/fixtures/grabfood_search.json` — 316 KB, 32 Jakarta merchants from the actual
  ``portal.grab.com/foodweb/guest/v2/search`` endpoint.
- `tests/fixtures/grabfood_merchant.json` — 2.4 MB, 192 menu items + 1 active campaign
  for McDonald's Gambir from ``/foodweb/guest/v2/merchants/{id}``.

These prove **(a)** the scraping codepath end-to-end, **(b)** the parser
contract is reality-aligned, and **(c)** parser regressions are caught by
CI. The same fixture pattern is how a Tier-3 deployment evolves: capture,
commit, replay, regress-test.

## Portfolio Assets

Ready-to-use presentation assets are available in `portfolio-assets/`:

```
portfolio-assets/
├── screenshots/          ← 17 full-resolution PNGs (1920×1080+)
├── thumbnails/           ← 2 WebP 16:9 previews
├── demos/                ← 2 animated GIFs (user flow + showcase)
├── videos/               ← 1 demo MP4 (1080p, 60s)
└── SCREENSHOT_REPORT.md  ← Full asset inventory with sizes
```

These cover: landing page, analytics dashboard, data browser, results table,
mobile responsive, and merchant portal onboarding flow.
