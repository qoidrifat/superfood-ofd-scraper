# Getting started — beginner walkthrough

This guide is for someone who knows the basics of web development but has
not used Python / Docker / Postgres heavily. By the end of *Level 3* below
you will have the FastAPI live on your laptop, serving real GrabFood
Jakarta data captured from `portal.grab.com`.

You do **not** need to buy a residential proxy or set up an Android emulator
to evaluate the project — the repo ships real captured fixtures so the full
pipeline (parse → persist → API) replays end-to-end on any laptop.

---

## Prerequisites

| Tool       | Version | Why                                    | Install |
|------------|---------|----------------------------------------|---------|
| Python     | 3.11+   | Runtime                                | https://www.python.org/downloads/ |
| Docker     | 24+     | Postgres + Redis containers            | https://www.docker.com/products/docker-desktop/ |
| Git        | any     | clone the repo                         | https://git-scm.com/downloads |

Optional (only for *Level 4* below):
| Tool       | Why |
|------------|-----|
| Playwright Chromium | run live scraping yourself |

---

## Level 1 — Read-only browse

If you just want to evaluate the project as a portfolio piece, read these,
in order:

1. [`README.md`](../README.md) — overview, live-demo evidence table,
   stack choices.
2. [`PORTFOLIO.md`](../PORTFOLIO.md) — one-page recap mapped to the
   freelance JD.
3. [`docs/strategy.md`](strategy.md) — the four-tier acquisition strategy
   that answers *how do you scrape all three platforms when GoFood is
   WAF-protected and ShopeeFood ID has no public web frontend?*
4. [`docs/architecture.md`](architecture.md) — full system design
   (scheduler → scraper → parser → cleaner → DB → API).

That's it. Total reading time ≈ 10 minutes.

---

## Level 2 — Run the test suite (no Docker)

Proves the parser + vault + DTO contracts work, without spinning up a
database. Good for a quick laptop sanity-check.

```bash
git clone https://github.com/qoidrifat/superfood-ofd-scraper.git
cd superfood-ofd-scraper

# create + activate a Python 3.11 virtualenv
python3.11 -m venv .venv
source .venv/bin/activate            # Windows: .venv\Scripts\activate

# install the runtime deps used by the unit tests
pip install -U pip
pip install \
  pydantic pydantic-settings httpx loguru \
  cryptography sqlalchemy alembic \
  pytest pytest-asyncio pytest-mock ruff

# run the unit tests
pytest tests/unit/ -v
# expected: 22 passed in ~0.5s

# lint check
ruff check .
# expected: All checks passed!
```

**What the tests prove**:
- `test_grabfood_parser.py` — the parser, when fed real captured payloads,
  extracts 32 Jakarta merchants and 192 menu items with correct prices,
  discounts, and ratings.
- `test_vault.py` — the Fernet credential vault round-trips and
  rejects tampered ciphertext / wrong keys.
- `test_schemas.py` — DTO contracts behave correctly under Pydantic
  validation.

---

## Level 3 — Full live demo with FastAPI (15 minutes)

This is the demo most worth running — it gets the FastAPI service live on
`http://localhost:8000` serving real GrabFood Jakarta data persisted into
Postgres.

```bash
# 1) start Postgres + Redis containers
docker compose up -d postgres redis

# 2) generate a Fernet key for the credential vault and paste it into .env
cp .env.example .env
python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
# copy that string and replace the empty VAULT_KEY= line in .env

# 3) install full deps (this includes Playwright but you can skip browser install)
pip install -U pip
pip install -e ".[dev]"   # if pyproject is set up
# or, ad-hoc:
pip install \
  fastapi uvicorn psycopg[binary] sqlalchemy alembic pydantic \
  pydantic-settings cryptography httpx loguru typer

# 4) run the database migrations
alembic upgrade head
# creates: restaurants, menu_items, promotions, reviews, merchant_accounts

# 5) load the captured GrabFood fixtures into Postgres
python scripts/load_grabfood_capture.py   # → 128 Jakarta restaurants + 124 promos
python scripts/load_grabfood_menu.py      # → 192 menu items for McDonald's Gambir

# 6) start the API
uvicorn superfood.api.main:app --reload
```

Open in your browser:

- **http://localhost:8000/docs** — interactive Swagger UI
- Try **`GET /v1/restaurants?city=jakarta&min_rating=4.5&limit=10`** →
  returns McDonald's Gambir 4.7★, Bakmi GM 4.8★, HokBen 4.8★, …
- Try **`GET /v1/menus?restaurant_id=IDGFSTI00001mce&limit=10`** → real
  McDonald's menu with discount math
- Try **`GET /v1/promotions?platform=grabfood`** → "Diskon Rp15.000",
  "Diskon 65%", …
- Try **`GET /v1/exports/csv?entity=restaurants`** → downloads CSV

This is exactly what you'd show a hiring manager — a screen recording of
your laptop hitting the Swagger UI is the strongest single artifact.

---

## Level 4 (optional) — Run the live scraper yourself

> ⚠️ Expect partial success. From a single datacenter IP, GrabFood works
> single-shot then 429s, GoFood is fully blocked by Tencent EdgeOne WAF,
> and ShopeeFood ID returns NXDOMAIN. To run at production cadence you
> need an Indonesian residential proxy gateway (Bright Data / Smartproxy /
> Oxylabs) — see [`docs/strategy.md`](strategy.md) Tier 1.

```bash
# install Chromium for Playwright
playwright install chromium

# run a one-off discovery against GrabFood Jakarta
python -m superfood.scheduler.cli run-once \
  --platform grabfood --city jakarta --limit 5

# or run the raw capture probes
python scripts/grabfood_capture.py
python scripts/grabfood_menu_capture.py
```

If you have a proxy URL, drop it into `.env`:

```bash
PROXY_POOL_URL=http://customer-id:password@gate.smartproxy.com:7000
```

The `ProxyPool` round-robin will pick it up on the next launch.

---

## Level 5 — Merchant-opt-in (Tier 3)

This is the **production lane** — restaurants log in to their own
GoBiz / GrabMerchant / Shopee Seller portal once, and the scraper acts on
their behalf afterwards. Requires a real merchant account (so it's not
something you can demo locally without consent from a restaurant).

Pseudo-code skeleton (full code in `superfood/auth/` and
`superfood/scrapers/merchant/`):

```python
import asyncio
from cryptography.fernet import Fernet
from superfood.auth import AuthenticatorRegistry, CredentialVault
from superfood.auth.vault import StoredCredential
from superfood.scrapers.merchant import GoBizMerchantScraper


async def main():
    vault = CredentialVault(key=Fernet.generate_key())  # in prod: KMS-managed

    # restaurant consents and provides credentials via OAuth-style flow
    cred = StoredCredential(handle="+628123456789", secret="<password>")
    encrypted_blob = vault.encrypt_credential(cred)
    # store encrypted_blob in merchant_accounts.encrypted_secret

    # later — recurring scheduler picks up the row, decrypts, logs in
    AuthCls = AuthenticatorRegistry.get("gofood")
    auth = AuthCls()
    session = await auth.login(cred.handle, cred.secret)
    # → opens a real browser, fills the form, waits for SMS OTP

    scraper = GoBizMerchantScraper(session, outlet_id="...")
    profile = await scraper.fetch_restaurant()
    async for item in scraper.fetch_menu():
        print(item.menu_name, item.final_price)


asyncio.run(main())
```

See [`docs/strategy.md`](strategy.md) §Tier 3 for the full architectural
breakdown (DB schema, KMS recommendations, onboarding UX).

---

## What if I get stuck?

| Symptom                                     | Likely cause                          | Fix |
|---------------------------------------------|---------------------------------------|-----|
| `psycopg.OperationalError`                  | Postgres container not up             | `docker compose ps postgres` |
| `alembic.util.exc.CommandError`             | Wrong working directory               | run from repo root |
| `RuntimeError: VAULT_KEY is empty`          | `.env` missing or VAULT_KEY blank     | regenerate with the `python -c` command above |
| `pytest` → `ModuleNotFoundError`            | venv not activated                    | `source .venv/bin/activate` |
| `playwright._impl._api_types.Error`         | Chromium not installed                | `playwright install chromium` |
| `403` / `429` from `food.grab.com`          | datacenter IP rate-limited            | wait 5+ min, or set `PROXY_POOL_URL` |

For anything else, open an issue on the repo with the full traceback.
