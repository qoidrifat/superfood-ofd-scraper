#!/usr/bin/env python3
"""Mock API server for SuperFood dashboard screenshots.

Returns realistic Indonesian food delivery data so the Svelte frontend
looks like a production SaaS application with real data.

Usage:
    python mock_server.py
    # Runs on http://localhost:8000
"""
from __future__ import annotations

import json
import uuid
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from random import choice, randint, random, uniform

from fastapi import FastAPI, Query, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, Response, StreamingResponse

app = FastAPI(title="SuperFood Mock API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ── Fake Data Generators ──────────────────────────────────────────────────────

RESTAURANT_NAMES = [
    "Warung Makan Sederhana", "Bebek Bengil", "Sate Khas Senayan",
    "Martabak Boss", "Bakmi GM", "Nasi Goreng Rempah",
    "Ayam Penyet Ria", "Pempek Palembang Bang Jago", "Soto Betawi Haji Dul",
    "Rendang Padang Uni", "Gudeg Yu Djum", "Cireng Crispy Bandung",
    "Pecel Lele Lela", "Tahu Gejrot Mang Oded", "Bubur Ayam Pak Jono",
    "Mie Aceh Titi Bobrok", "Nasi Uduk Betawi Ibu", "Bakso Pak Min",
    "Sop Buntut Bogor", "Ikan Bakar Cianjur", "Ayam Goreng Suharti",
    "Nasi Padang Sederhana", "Mie Ayam Bakso", "Es Teler Kakek",
    "Pisang Goreng Madu", "Dimsum Queen", "Korean Fried Chicken Oppa",
    "Sushi Tei Express", "Pizza Hut Delivery", "Burger Bangor",
]

PLATFORMS = ["gofood", "grabfood", "shopeefood"]
CITIES = ["jakarta", "bandung", "surabaya", "medan", "makassar"]

CATEGORIES = [
    "Indonesian", "Chinese", "Japanese", "Korean", "Western",
    "Fast Food", "Desserts", "Drinks", "Seafood", "Healthy",
]

MENU_CATEGORIES = ["Makanan Pembuka", "Makanan Utama", "Minuman", "Dessert", "Promo Spesial"]

FOOD_ITEMS = [
    ("Nasi Goreng", 25000), ("Mie Goreng", 22000), ("Ayam Bakar", 35000),
    ("Sate Ayam", 30000), ("Gado-gado", 20000), ("Soto Ayam", 25000),
    ("Rendang", 40000), ("Nasi Padang", 28000), ("Bakso", 18000),
    ("Mie Ayam", 20000), ("Nasi Uduk", 22000), ("Bubur Ayam", 18000),
    ("Pecel Lele", 20000), ("Ayam Penyet", 25000), ("Ikan Bakar", 35000),
    ("Udang Goreng", 40000), ("Cumi Goreng", 35000), ("Tahu Tempe", 12000),
    ("Perkedel", 10000), ("Telur Balado", 15000), ("Sayur Asem", 12000),
    ("Sop Buntut", 50000), ("Sop Iga", 55000), ("Gurame Goreng", 45000),
    ("Nasi Liwet", 30000), ("Nasi Kuning", 25000), ("Martabak", 30000),
    ("Pisang Goreng", 10000), ("Es Campur", 15000), ("Jus Alpukat", 18000),
    ("Teh Botol", 5000), ("Kopi Susu", 15000), ("Air Mineral", 5000),
    ("Es Teler", 20000), ("Cendol", 15000), ("Bubble Tea", 22000),
    ("Dimsum", 25000), ("Lumpia", 15000), ("Siomay", 18000),
    ("Batagor", 18000),
]

PROMO_TITLES = [
    "Diskon Spesial 20%", "Gratis Ongkir", "Buy 1 Get 1",
    "Cashback 50rb", "Diskon Akhir Pekan", "Promo Spesial Bulanan",
    "Paket Hemat", "Diskon Member", "Promo 10.10", "Flash Sale",
]

MERCHANT_PLATFORMS = ["gobiz", "grabmerchant", "shopeeseller"]

# ── Restaurant DB (in-memory) ─────────────────────────────────────────────────

_restaurants: list[dict] = []
_menus: list[dict] = []
_promotions: list[dict] = []
_next_id = 1


def _seed_data() -> None:
    global _next_id
    for i in range(48):
        name = RESTAURANT_NAMES[i % len(RESTAURANT_NAMES)]
        if i >= len(RESTAURANT_NAMES):
            name = f"{name} {randint(2, 10)}"
        rid = f"ID{['GF','GR','SF'][i % 3]}{uuid.uuid4().hex[:10].upper()}"
        platform = PLATFORMS[i % 3]
        city = CITIES[i % len(CITIES)]
        rating = round(uniform(3.0, 5.0), 1)
        reviews = randint(50, 5000)
        fee = randint(2, 15) * 1000
        delivery_time = f"{randint(15, 60)}-{randint(65, 120)}"
        cats = ", ".join(choice(CATEGORIES) for _ in range(randint(1, 3)))
        lat = -6.2 + uniform(-0.5, 0.5)
        lng = 106.8 + uniform(-0.5, 0.5)

        restaurant = {
            "id": _next_id,
            "platform": platform,
            "restaurant_id": rid,
            "restaurant_name": name,
            "city": city,
            "location_lat": round(lat, 4),
            "location_lng": round(lng, 4),
            "category": cats,
            "rating": rating,
            "total_reviews": reviews,
            "delivery_fee": f"{fee:.2f}",
            "estimated_delivery_time": delivery_time,
            "url": f"https://food.example.com/{rid}",
            "first_seen_at": (datetime.now(UTC) - timedelta(days=randint(1, 90))).isoformat(),
            "last_seen_at": (datetime.now(UTC) - timedelta(hours=randint(0, 48))).isoformat(),
        }
        _restaurants.append(restaurant)

        # Generate menus for each restaurant
        num_menus = randint(5, 15)
        for j in range(num_menus):
            food_name, base_price = choice(FOOD_ITEMS)
            price_adjust = randint(-5, 10) * 1000
            price = max(5000, base_price + price_adjust)
            is_promo = random() < 0.15
            discount = None
            final_price = price
            if is_promo:
                disc_pct = randint(10, 40)
                discount = round(price * disc_pct / 100)
                final_price = price - discount

            _menus.append({
                "id": len(_menus) + 1,
                "restaurant_fk": _next_id,
                "menu_category": choice(MENU_CATEGORIES),
                "menu_name": food_name,
                "price": f"{price:.2f}",
                "discount": f"{discount:.2f}" if discount else None,
                "final_price": f"{final_price:.2f}",
                "is_bestseller": random() < 0.1,
                "is_promo": is_promo,
                "image_url": None,
                "scraped_at": restaurant["last_seen_at"],
            })

        # Generate promotions for some restaurants
        if random() < 0.4:
            for _ in range(randint(1, 3)):
                ptype = choice(["percentage", "flat"])
                pct = randint(10, 50) if ptype == "percentage" else None
                _promotions.append({
                    "id": len(_promotions) + 1,
                    "restaurant_fk": _next_id,
                    "promo_title": choice(PROMO_TITLES),
                    "promo_type": ptype,
                    "promo_percentage": pct,
                    "promo_conditions": f"Min. pembelian Rp{randint(20,100)}.000",
                    "scraped_at": restaurant["last_seen_at"],
                })

        _next_id += 1


_seed_data()


# ── Endpoints ─────────────────────────────────────────────────────────────────

@app.get("/healthz")
def healthz():
    return {
        "status": "ok",
        "version": "0.1.0",
        "checks": {
            "database": {"status": "ok"},
            "redis": {"status": "ok"},
        },
    }


@app.get("/v1/restaurants")
def list_restaurants(
    request: Request,
    platform: str | None = None,
    city: str | None = None,
    min_rating: float | None = Query(None, ge=0, le=5),
    limit: int = Query(50, le=500),
    offset: int = 0,
    delay: float = 0,
):
    items = _restaurants
    if platform:
        items = [r for r in items if r["platform"] == platform]
    if city:
        items = [r for r in items if r["city"] == city]
    if min_rating is not None:
        items = [r for r in items if (r["rating"] or 0) >= min_rating]

    if delay > 0:
        import asyncio; asyncio.run(asyncio.sleep(delay))

    total = len(items)
    page = items[offset:offset + limit]
    return {
        "data": page,
        "pagination": {
            "total": total,
            "limit": limit,
            "offset": offset,
            "has_more": (offset + limit) < total,
        },
    }


@app.get("/v1/restaurants/{restaurant_pk}")
def get_restaurant(restaurant_pk: int):
    for r in _restaurants:
        if r["id"] == restaurant_pk:
            detail = {**r}
            detail["menus"] = [m for m in _menus if m["restaurant_fk"] == restaurant_pk][:30]
            detail["promotions"] = [p for p in _promotions if p["restaurant_fk"] == restaurant_pk]
            return detail
    return JSONResponse({"error": "Not found", "detail": "Restaurant not found", "status_code": 404}, status_code=404)


@app.get("/v1/menus")
def list_menus(
    request: Request,
    platform: str | None = None,
    city: str | None = None,
    restaurant_id: str | None = None,
    is_promo: bool | None = None,
    limit: int = Query(100, le=1000),
    offset: int = 0,
):
    items = _menus
    if platform:
        rest_ids = {r["id"] for r in _restaurants if r["platform"] == platform}
        items = [m for m in items if m["restaurant_fk"] in rest_ids]
    if city:
        rest_ids = {r["id"] for r in _restaurants if r["city"] == city}
        items = [m for m in items if m["restaurant_fk"] in rest_ids]
    if is_promo is not None:
        items = [m for m in items if m["is_promo"] == is_promo]
    if restaurant_id:
        rest_ids = {r["id"] for r in _restaurants if r["restaurant_id"] == restaurant_id}
        items = [m for m in items if m["restaurant_fk"] in rest_ids]

    # Join restaurant name
    result = []
    for m in items:
        rest = next((r for r in _restaurants if r["id"] == m["restaurant_fk"]), None)
        result.append({**m, "restaurant_name": rest["restaurant_name"] if rest else "Unknown"})

    total = len(result)
    page = result[offset:offset + limit]
    return {
        "data": page,
        "pagination": {
            "total": total,
            "limit": limit,
            "offset": offset,
            "has_more": (offset + limit) < total,
        },
    }


@app.get("/v1/promotions")
def list_promotions(
    request: Request,
    platform: str | None = None,
    restaurant_id: str | None = None,
    limit: int = Query(100, le=1000),
    offset: int = 0,
):
    items = _promotions
    if platform:
        rest_ids = {r["id"] for r in _restaurants if r["platform"] == platform}
        items = [p for p in items if p["restaurant_fk"] in rest_ids]
    if restaurant_id:
        rest_ids = {r["id"] for r in _restaurants if r["restaurant_id"] == restaurant_id}
        items = [p for p in items if p["restaurant_fk"] in rest_ids]

    # Join restaurant name
    result = []
    for p in items:
        rest = next((r for r in _restaurants if r["id"] == p["restaurant_fk"]), None)
        result.append({**p, "restaurant_name": rest["restaurant_name"] if rest else "Unknown"})

    total = len(result)
    page = result[offset:offset + limit]
    return {
        "data": page,
        "pagination": {
            "total": total,
            "limit": limit,
            "offset": offset,
            "has_more": (offset + limit) < total,
        },
    }


@app.get("/v1/exports/{fmt}")
def export(fmt: str, entity: str = "restaurants"):
    if entity == "restaurants":
        data = _restaurants[:10]
    elif entity == "menus":
        data = _menus[:10]
    else:
        data = _promotions[:10]

    if fmt == "json":
        return data
    else:
        # CSV
        if entity == "restaurants":
            cols = ["id","platform","restaurant_id","restaurant_name","city","rating","total_reviews","delivery_fee"]
        elif entity == "menus":
            cols = ["id","menu_name","menu_category","price","final_price","is_promo"]
        else:
            cols = ["id","promo_title","promo_type","promo_percentage","promo_conditions"]
        header = ",".join(cols)
        rows = [",".join(str(r.get(c, "")) for c in cols) for r in data]
        csv_content = header + "\r\n" + "\r\n".join(rows)
        return Response(content=csv_content, media_type="text/csv")


# ── Merchant Endpoints ────────────────────────────────────────────────────────
#
# These endpoints mimic the production FastAPI merchant API so the Svelte
# frontend's Merchant Onboarding page works without PostgreSQL / real auth.
#
# Response shapes match what MerchantOnboarding.svelte + api.js expect:
#   list  → flat array  (not { data: [...] })
#   account fields: id, restaurant_pk, platform, login_handle,
#                   has_valid_session, session_expires_at, has_totp,
#                   totp_label, last_login_at, created_at
#   login → { success: bool, message: str, session_expires_at: str | None }

_merchant_accounts: list[dict] = []
_merchant_next_id = 1


# ── Seed demo accounts ─────────────────────────────────────────────────────────
# Pre-populated so the dashboard starts with realistic data on first load.

_SEED_MERCHANTS = [
    {
        "restaurant_pk": 1,
        "platform": "grabfood",
        "login_handle": "warung.makmur@email.com",
        "has_valid_session": True,
        "session_expires_at": (datetime.now(UTC) + timedelta(hours=8)).isoformat(),
        "has_totp": True,
        "totp_label": "GrabMerchant OTP",
        "last_login_at": (datetime.now(UTC) - timedelta(hours=2)).isoformat(),
    },
    {
        "restaurant_pk": 5,
        "platform": "gofood",
        "login_handle": "+6281234567890",
        "has_valid_session": False,
        "session_expires_at": None,
        "has_totp": False,
        "totp_label": None,
        "last_login_at": None,
    },
    {
        "restaurant_pk": 9,
        "platform": "shopeefood",
        "login_handle": "bebek_bengil_shop",
        "has_valid_session": True,
        "session_expires_at": (datetime.now(UTC) + timedelta(hours=2)).isoformat(),
        "has_totp": True,
        "totp_label": "Shopee Seller Center",
        "last_login_at": (datetime.now(UTC) - timedelta(days=1)).isoformat(),
    },
]


def _seed_merchant_accounts() -> None:
    global _merchant_next_id
    for seed in _SEED_MERCHANTS:
        account = {
            "id": _merchant_next_id,
            "restaurant_pk": seed["restaurant_pk"],
            "platform": seed["platform"],
            "login_handle": seed["login_handle"],
            "has_valid_session": seed["has_valid_session"],
            "session_expires_at": seed["session_expires_at"],
            "has_totp": seed["has_totp"],
            "totp_label": seed["totp_label"],
            "last_login_at": seed["last_login_at"],
            "created_at": (datetime.now(UTC) - timedelta(days=14)).isoformat(),
        }
        _merchant_accounts.append(account)
        _merchant_next_id += 1


_seed_merchant_accounts()


from pydantic import BaseModel


class OnboardBody(BaseModel):
    restaurant_pk: int
    platform: str
    login_handle: str
    login_secret: str
    totp_seed: str | None = None
    totp_label: str | None = None


# ── Helper ─────────────────────────────────────────────────────────────────────

def _make_account_dict(
    account_id: int,
    restaurant_pk: int,
    platform: str,
    login_handle: str,
    has_valid_session: bool = False,
    session_expires_at: str | None = None,
    has_totp: bool = False,
    totp_label: str | None = None,
    last_login_at: str | None = None,
) -> dict:
    return {
        "id": account_id,
        "restaurant_pk": restaurant_pk,
        "platform": platform,
        "login_handle": login_handle,
        "has_valid_session": has_valid_session,
        "session_expires_at": session_expires_at,
        "has_totp": has_totp,
        "totp_label": totp_label,
        "last_login_at": last_login_at,
        "created_at": datetime.now(UTC).isoformat(),
    }


# ── Endpoints ──────────────────────────────────────────────────────────────────


@app.get("/v1/merchant/accounts")
def list_merchant_accounts(platform: str | None = None):
    items = _merchant_accounts
    if platform:
        items = [a for a in items if a["platform"] == platform]
    # Return flat array — frontend expects a list directly, not { data: [...] }
    return items


@app.get("/v1/merchant/accounts/{account_id}")
def get_merchant_account(account_id: int):
    for a in _merchant_accounts:
        if a["id"] == account_id:
            return a
    return JSONResponse({"error": "Not found", "detail": "Merchant account not found", "status_code": 404}, status_code=404)


@app.post("/v1/merchant/onboard")
def onboard_merchant(body: OnboardBody):
    global _merchant_next_id
    account = _make_account_dict(
        account_id=_merchant_next_id,
        restaurant_pk=body.restaurant_pk,
        platform=body.platform,
        login_handle=body.login_handle,
        has_totp=bool(body.totp_seed),
        totp_label=body.totp_label if body.totp_label else None,
    )
    _merchant_accounts.append(account)
    _merchant_next_id += 1
    return account


@app.delete("/v1/merchant/accounts/{account_id}")
def delete_merchant_account(account_id: int):
    for i, a in enumerate(_merchant_accounts):
        if a["id"] == account_id:
            _merchant_accounts.pop(i)
            return Response(status_code=204)
    return JSONResponse({"error": "Not found", "detail": "Merchant account not found", "status_code": 404}, status_code=404)


@app.post("/v1/merchant/accounts/{account_id}/login")
def trigger_merchant_login(account_id: int):
    for a in _merchant_accounts:
        if a["id"] == account_id:
            expires_at = (datetime.now(UTC) + timedelta(hours=8)).isoformat()
            a["has_valid_session"] = True
            a["session_expires_at"] = expires_at
            a["last_login_at"] = datetime.now(UTC).isoformat()
            return {
                "success": True,
                "session_expires_at": expires_at,
                "message": f"Login successful. Session expires at {expires_at}.",
            }
    return JSONResponse({"error": "Not found", "detail": "Merchant account not found", "status_code": 404}, status_code=404)


@app.post("/v1/merchant/accounts/{account_id}/totp")
def store_merchant_totp(account_id: int, body: dict):
    for a in _merchant_accounts:
        if a["id"] == account_id:
            a["has_totp"] = True
            a["totp_label"] = body.get("totp_label", "2FA")
            return a  # Return full updated account so frontend can update local state
    return JSONResponse({"error": "Not found", "detail": "Merchant account not found", "status_code": 404}, status_code=404)


@app.get("/v1/merchant/accounts/{account_id}/session")
def check_merchant_session(account_id: int):
    for a in _merchant_accounts:
        if a["id"] == account_id:
            return {
                "has_session": a.get("has_valid_session", False),
                "is_valid": a.get("has_valid_session", False),
                "expires_at": a.get("session_expires_at"),
                "last_login_at": a.get("last_login_at"),
                "has_totp": a.get("has_totp", False),
                "totp_label": a.get("totp_label"),
            }
    return JSONResponse({"error": "Not found", "detail": "Merchant account not found", "status_code": 404}, status_code=404)


# ── Scrape Simulation ──────────────────────────────────────────────────────────

_scrape_progress: dict = {
    "running": False,
    "platform": None,
    "city": None,
    "progress": 0,
    "found": 0,
    "status": "idle",
    "started_at": None,
    "merchant_ids": [],
}


def _generate_scraped_merchants(platform: str, city: str, count: int) -> list[int]:
    """Generate real restaurant entries for the scraped platform + city."""
    global _next_id
    ids = []
    prefix = {"gofood": "GF", "grabfood": "GR", "shopeefood": "SF"}.get(platform, "XX")
    for i in range(count):
        name_idx = (_next_id + i) % len(RESTAURANT_NAMES)
        name = RESTAURANT_NAMES[name_idx]
        if name_idx >= len(RESTAURANT_NAMES) - 3:
            name = f"{name} {randint(2, 10)}"
        rid = f"ID{prefix}{uuid.uuid4().hex[:10].upper()}"
        rating = round(uniform(3.0, 5.0), 1)
        reviews = randint(20, 3000)
        fee = randint(2, 15) * 1000
        delivery_time = f"{randint(15, 60)}-{randint(65, 120)}"
        cats = ", ".join(choice(CATEGORIES) for _ in range(randint(1, 3)))
        lat = -6.2 + uniform(-0.5, 0.5)
        lng = 106.8 + uniform(-0.5, 0.5)

        restaurant = {
            "id": _next_id,
            "platform": platform,
            "restaurant_id": rid,
            "restaurant_name": name,
            "city": city,
            "location_lat": round(lat, 4),
            "location_lng": round(lng, 4),
            "category": cats,
            "rating": rating,
            "total_reviews": reviews,
            "delivery_fee": f"{fee:.2f}",
            "estimated_delivery_time": delivery_time,
            "url": f"https://food.example.com/{rid}",
            "first_seen_at": datetime.now(UTC).isoformat(),
            "last_seen_at": datetime.now(UTC).isoformat(),
            "_scraped": True,
        }
        _restaurants.append(restaurant)

        # Generate menus
        for _ in range(randint(5, 12)):
            food_name, base_price = choice(FOOD_ITEMS)
            price = max(5000, base_price + randint(-5, 10) * 1000)
            is_promo = random() < 0.15
            discount = None
            final_price = price
            if is_promo:
                disc_pct = randint(10, 40)
                discount = round(price * disc_pct / 100)
                final_price = price - discount
            _menus.append({
                "id": len(_menus) + 1,
                "restaurant_fk": _next_id,
                "menu_category": choice(MENU_CATEGORIES),
                "menu_name": food_name,
                "price": f"{price:.2f}",
                "discount": f"{discount:.2f}" if discount else None,
                "final_price": f"{final_price:.2f}",
                "is_bestseller": random() < 0.1,
                "is_promo": is_promo,
                "image_url": None,
                "scraped_at": datetime.now(UTC).isoformat(),
            })

        ids.append(_next_id)
        _next_id += 1
    return ids


@app.get("/v1/scrape/start")
def start_scrape(platform: str = "grabfood", city: str = "jakarta"):
    global _scrape_progress
    _scrape_progress = {
        "running": True,
        "platform": platform,
        "city": city,
        "progress": 0,
        "found": 0,
        "status": "running",
        "started_at": datetime.now(UTC).isoformat(),
        "merchant_ids": [],
    }
    return {"status": "scraping_started", "platform": platform, "city": city}


@app.get("/v1/scrape/progress")
def get_scrape_progress():
    global _scrape_progress, _next_id
    if not _scrape_progress["running"]:
        return {"running": False, "status": "idle", "progress": 0, "found": 0}
    # Advance progress simulation
    p = _scrape_progress["progress"] + randint(5, 15)
    if p >= 100:
        found = randint(20, 80)
        # Generate REAL restaurant entries with correct platform + city
        merchant_ids = _generate_scraped_merchants(
            platform=_scrape_progress["platform"],
            city=_scrape_progress["city"],
            count=found,
        )
        _scrape_progress.update({
            "running": False,
            "progress": 100,
            "found": found,
            "status": "completed",
            "merchant_ids": merchant_ids,
        })
        print(f"\n  SCRAPE COMPLETED: {found} merchants added to {_scrape_progress['platform']}/{_scrape_progress['city']}", flush=True)
    else:
        _scrape_progress.update({
            "progress": min(p, 99),
            "found": randint(5, max(10, int(p * 0.8))),
            "status": "running",
        })
    return {
        "running": _scrape_progress["running"],
        "platform": _scrape_progress["platform"],
        "city": _scrape_progress["city"],
        "progress": _scrape_progress["progress"],
        "found": _scrape_progress["found"],
        "status": _scrape_progress["status"],
        "started_at": _scrape_progress["started_at"],
    }


@app.get("/v1/scrape/status")
def get_scrape_status():
    return {
        "running": _scrape_progress["running"],
        "status": _scrape_progress["status"],
        "last_platform": _scrape_progress.get("platform"),
        "last_city": _scrape_progress.get("city"),
        "last_found": _scrape_progress.get("found", 0),
    }


# ── Metrics ───────────────────────────────────────────────────────────────────

@app.get("/metrics")
def metrics():
    return Response(
        content="# HELP superfood_http_requests_total Total HTTP requests\n"
                "# TYPE superfood_http_requests_total counter\n"
                "superfood_http_requests_total{method=\"GET\",endpoint=\"/v1/restaurants\",status=\"200\"} 142\n"
                "superfood_http_requests_total{method=\"GET\",endpoint=\"/healthz\",status=\"200\"} 56\n"
                "# HELP superfood_http_request_duration_seconds HTTP request duration\n"
                "# TYPE superfood_http_request_duration_seconds histogram\n"
                "superfood_http_request_duration_seconds_bucket{method=\"GET\",endpoint=\"/v1/restaurants\",le=\"0.1\"} 120\n"
                "superfood_http_request_duration_seconds_bucket{method=\"GET\",endpoint=\"/v1/restaurants\",le=\"0.5\"} 138\n"
                "superfood_http_request_duration_seconds_bucket{method=\"GET\",endpoint=\"/v1/restaurants\",le=\"+Inf\"} 142\n",
        media_type="text/plain; charset=utf-8",
    )


if __name__ == "__main__":
    import uvicorn
    print(f"SuperFood Mock API running on http://localhost:8000")
    print(f"{len(_restaurants)} restaurants, {len(_menus)} menu items, {len(_promotions)} promotions")
    uvicorn.run(app, host="0.0.0.0", port=8000, log_level="warning")
