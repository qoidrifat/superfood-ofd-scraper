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

## Recommendation timeline for SuperFood

| Phase                      | Lanes deployed                  | Why |
|----------------------------|---------------------------------|-----|
| Week 1 (this PR)           | Tier 1 (proxy-ready) + Tier 3 (scaffolds) | Have *something* live for both opted-in and non-opted-in restaurants. |
| Month 1                    | + Tier 1 vendor procurement (Smartproxy ID) | Real data flowing; demo to lead investors / first 5 restaurant customers. |
| Month 2                    | + Tier 3 self-serve onboarding UI | Reduce operator cost per merchant; scales the durable lane. |
| Month 3                    | + Tier 2 ShopeeFood mobile-API spike | Close the gap on non-opted-in ShopeeFood data. |
| Month 6                    | + Tier 4 BD conversations begin | De-risk Tier 1 against future WAF hardening. |
| Month 12                   | + Tier 4 contracts live (best case) | Replace fragile lanes with sanctioned ones. |

---

## Cross-cutting hardening (applies to all tiers)

- **Per-IP request budget tracker** in Redis (sliding 1-minute window) —
  already wired by `BaseScraper` retry decorator (Tier 1) and adapted to
  per-account budgets in Tier 3.
- **Raw-payload archive** to S3 keyed by
  ``{platform}/{date}/{request_id}.json.gz`` so every parse is replayable
  against a real fixture (we have two such fixtures committed today —
  ``tests/fixtures/grabfood_*.json``).
- **Schema-drift alerting** — if `RestaurantDTO` validation fails > 1 % of
  rows in a run, ship a PagerDuty alert. Selectors *will* drift.
- **Fingerprint rotation budget** — track per-fingerprint success rate;
  retire and regenerate fingerprints below a threshold.

## What `tests/fixtures/grabfood_*.json` proves

We have two real captured payloads committed:

- `grabfood_search.json` — 316 KB, 32 Jakarta merchants from the actual
  ``portal.grab.com/foodweb/guest/v2/search`` endpoint.
- `grabfood_merchant.json` — 2.4 MB, 192 menu items + 1 active campaign
  for McDonald's Gambir from ``/foodweb/guest/v2/merchants/{id}``.

These prove **(a)** the scraping codepath end-to-end, **(b)** the parser
contract is reality-aligned, and **(c)** parser regressions are caught by
CI (`tests/unit/test_grabfood_parser.py`). The same fixture pattern is
how a Tier-3 deployment evolves: capture, commit, replay, regress-test.
