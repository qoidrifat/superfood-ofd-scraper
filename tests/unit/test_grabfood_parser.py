"""Regression tests for the GrabFood parser, pinned to fixtures captured live on
2026-04-29 from food.grab.com/id/id/restaurants. Updating the captures means
re-running scripts/grabfood_capture.py + scripts/grabfood_menu_capture.py.
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from superfood.parsers.schemas import Platform, PromoType
from superfood.scrapers.grabfood import GrabFoodScraper, _minor_to_idr

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures"


@pytest.fixture(scope="module")
def search_payload() -> dict:
    return json.loads((FIXTURES / "grabfood_search.json").read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def merchant_payload() -> dict:
    return json.loads((FIXTURES / "grabfood_merchant.json").read_text(encoding="utf-8"))


def test_minor_to_idr_divides_by_100():
    from decimal import Decimal

    assert _minor_to_idr(4_050_000) == Decimal("40500")
    assert _minor_to_idr(0) == Decimal("0")
    assert _minor_to_idr(None) is None


def test_search_payload_yields_real_jakarta_merchants(search_payload):
    dtos = GrabFoodScraper.parse_search_payload(search_payload, city="jakarta")

    # The captured page has 32 merchants per the GrabFood pageSize.
    assert len(dtos) == 32
    assert all(d.platform is Platform.GRABFOOD for d in dtos)
    assert all(d.city == "jakarta" for d in dtos)
    # Coordinates should be plausibly Jakarta.
    assert all(-7 < d.location_lat < -5 for d in dtos)
    assert all(106 < d.location_lng < 107.5 for d in dtos)


def test_search_payload_extracts_mcdonalds_gambir(search_payload):
    dtos = GrabFoodScraper.parse_search_payload(search_payload, city="jakarta")
    mcd = next(d for d in dtos if d.restaurant_id == "IDGFSTI00001mce")
    assert mcd.restaurant_name == "McDonald's - Gambir"
    assert mcd.rating == pytest.approx(4.7)
    assert mcd.total_reviews == 22886
    assert "Burger" in (mcd.category or "")
    assert mcd.estimated_delivery_time == 27
    assert mcd.url == "https://food.grab.com/id/id/restaurant/-/IDGFSTI00001mce"


def test_search_payload_skips_malformed_records(search_payload):
    """Inject a bad merchant and make sure we don't blow up."""
    payload = {
        "searchResult": {
            "searchMerchants": [
                {"id": "MISSING_ADDR", "latlng": {"latitude": 0, "longitude": 0}},
                *search_payload["searchResult"]["searchMerchants"][:3],
            ]
        }
    }
    dtos = GrabFoodScraper.parse_search_payload(payload, city="jakarta")
    assert len(dtos) == 3  # bad one skipped


def test_menu_payload_extracts_priced_items(merchant_payload):
    items = GrabFoodScraper.parse_menu_payload(
        merchant_payload, restaurant_id="IDGFSTI00001mce"
    )
    assert len(items) > 50, f"expected lots of menu items, got {len(items)}"
    sample = items[0]
    assert sample.platform is Platform.GRABFOOD
    assert sample.restaurant_id == "IDGFSTI00001mce"
    # All prices should be non-negative.
    assert all(item.price >= 0 for item in items)
    # At least some items should be on promo.
    assert any(item.is_promo for item in items)


def test_menu_payload_handles_minor_unit_pricing(merchant_payload):
    """The first item in our captured payload was Rp 40.500 (priceV2.amountInMinor=4_050_000)."""
    from decimal import Decimal

    items = GrabFoodScraper.parse_menu_payload(
        merchant_payload, restaurant_id="IDGFSTI00001mce"
    )
    first = items[0]
    assert first.price == Decimal("40500")
    # Discounted to Rp 30.000 → discount of Rp 10.500.
    assert first.final_price == Decimal("30000")
    assert first.discount == Decimal("10500")
    assert first.is_promo is True


def test_promotions_payload_extracts_campaigns(merchant_payload):
    promos = GrabFoodScraper.parse_promotions_payload(
        merchant_payload, restaurant_id="IDGFSTI00001mce"
    )
    assert len(promos) >= 1
    p = promos[0]
    assert p.platform is Platform.GRABFOOD
    assert p.promo_type in (PromoType.FLAT, PromoType.PERCENTAGE)
    assert p.promo_title  # non-empty
