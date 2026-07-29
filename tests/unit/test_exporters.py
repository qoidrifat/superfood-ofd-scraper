"""Tests for the JSON and CSV streaming exporters."""
from __future__ import annotations

import json
from decimal import Decimal
from unittest.mock import MagicMock, patch

import pytest

from superfood.exporters.flat import _TABLES, _row_to_dict, iter_csv, iter_json
from superfood.models import MenuItem, Promotion, Restaurant


# ── Mock Row Helper ─────────────────────────────────────────────────────────────

def _make_mock_row(model_class, **kwargs) -> MagicMock:
    """Create a mock SQLAlchemy row with the given column values."""
    row = MagicMock(spec=model_class)
    for k, v in kwargs.items():
        setattr(row, k, v)
    return row


# ── _row_to_dict ────────────────────────────────────────────────────────────────

class TestRowToDict:
    def test_converts_basic_fields(self) -> None:
        row = _make_mock_row(Restaurant, id=1, platform="grabfood", restaurant_name="Test")
        result = _row_to_dict(row)
        assert result["id"] == 1
        assert result["platform"] == "grabfood"
        assert result["restaurant_name"] == "Test"

    def test_converts_decimal_to_str(self) -> None:
        row = _make_mock_row(MenuItem, price=Decimal("25000"), final_price=Decimal("20000"))
        result = _row_to_dict(row)
        assert isinstance(result["price"], str)
        assert result["price"] == "25000"

    def test_converts_none_fields(self) -> None:
        row = _make_mock_row(Restaurant, id=1, category=None, rating=None)
        result = _row_to_dict(row)
        assert result["category"] is None
        assert result["rating"] is None

    def test_exports_all_table_columns(self) -> None:
        row = _make_mock_row(
            Restaurant,
            id=1, platform="grabfood", restaurant_id="abc123",
            restaurant_name="Test", city="jakarta",
            location_lat=Decimal("-6.2"), location_lng=Decimal("106.8"),
            category="Food", rating=Decimal("4.5"),
            total_reviews=100, delivery_fee=None,
            estimated_delivery_time=30, url="https://example.com",
        )
        result = _row_to_dict(row)
        expected_cols = {c.name for c in Restaurant.__table__.columns}
        assert set(result.keys()) == expected_cols


# ── iter_json ───────────────────────────────────────────────────────────────────

class TestIterJson:
    def test_empty_table_returns_empty_array(self) -> None:
        mock_db = MagicMock()
        mock_query = MagicMock()
        mock_db.execute.return_value = mock_query
        mock_query.scalars.return_value.yield_per.return_value = []

        result = b"".join(iter_json(mock_db, "restaurants"))
        assert result == b"[]"

    def test_single_row_returns_valid_json(self) -> None:
        row = MagicMock(spec=Restaurant)
        row.id = 1
        row.platform = "grabfood"
        row.restaurant_id = "abc123"
        row.restaurant_name = "Test"
        row.city = "jakarta"
        row.location_lat = None
        row.location_lng = None
        row.category = None
        row.rating = Decimal("4.5")
        row.total_reviews = 100
        row.delivery_fee = None
        row.estimated_delivery_time = None
        row.url = None
        row.first_seen_at = None
        row.last_seen_at = None

        mock_db = MagicMock()
        mock_query = MagicMock()
        mock_db.execute.return_value = mock_query
        mock_query.scalars.return_value.yield_per.return_value = [row]

        result = b"".join(iter_json(mock_db, "restaurants"))
        parsed = json.loads(result)
        assert isinstance(parsed, list)
        assert len(parsed) == 1
        assert parsed[0]["platform"] == "grabfood"
        assert parsed[0]["restaurant_name"] == "Test"
        assert parsed[0]["rating"] == "4.50"

    def test_multiple_rows_produces_valid_json_array(self) -> None:
        rows = []
        for i in range(3):
            r = MagicMock(spec=Restaurant)
            r.id = i
            r.platform = "grabfood"
            r.restaurant_id = f"id_{i}"
            r.restaurant_name = f"Resto {i}"
            r.city = "jakarta"
            r.location_lat = None
            r.location_lng = None
            r.category = None
            r.rating = None
            r.total_reviews = None
            r.delivery_fee = None
            r.estimated_delivery_time = None
            r.url = None
            r.first_seen_at = None
            r.last_seen_at = None
            rows.append(r)

        mock_db = MagicMock()
        mock_query = MagicMock()
        mock_db.execute.return_value = mock_query
        mock_query.scalars.return_value.yield_per.return_value = iter(rows)

        result = b"".join(iter_json(mock_db, "restaurants"))
        parsed = json.loads(result)
        assert len(parsed) == 3

    def test_known_table_keys(self) -> None:
        """All three known entities should be in _TABLES."""
        assert "restaurants" in _TABLES
        assert "menus" in _TABLES
        assert "promotions" in _TABLES
        assert _TABLES["restaurants"] is Restaurant
        assert _TABLES["menus"] is MenuItem
        assert _TABLES["promotions"] is Promotion


# ── iter_csv ────────────────────────────────────────────────────────────────────

class TestIterCsv:
    def test_empty_table_returns_header_only(self) -> None:
        mock_db = MagicMock()
        mock_query = MagicMock()
        mock_db.execute.return_value = mock_query
        mock_query.scalars.return_value.yield_per.return_value = []

        result = b"".join(iter_csv(mock_db, "restaurants"))
        assert result.startswith(b"id")
        lines = result.split(b"\n")
        assert len(lines) == 2  # header + blank line at end

    def test_csv_includes_data_rows(self) -> None:
        row = MagicMock(spec=Restaurant)
        row.id = 1
        row.platform = "grabfood"
        row.restaurant_id = "abc123"
        row.restaurant_name = "Test Restaurant"
        row.city = "jakarta"
        row.location_lat = None
        row.location_lng = None
        row.category = None
        row.rating = None
        row.total_reviews = None
        row.delivery_fee = None
        row.estimated_delivery_time = None
        row.url = None
        row.first_seen_at = None
        row.last_seen_at = None

        mock_db = MagicMock()
        mock_query = MagicMock()
        mock_db.execute.return_value = mock_query
        mock_query.scalars.return_value.yield_per.return_value = [row]

        result = b"".join(iter_csv(mock_db, "restaurants"))
        assert b"Test Restaurant" in result
        assert b"grabfood" in result
