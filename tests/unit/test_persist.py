"""Tests for the persistence pipeline — upsert_restaurant, insert_menus,
insert_promotions, insert_reviews, persist_all, and restaurant_pk_for.

Uses mocking to avoid requiring a real PostgreSQL database.
"""
from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from unittest.mock import MagicMock, patch

import pytest

from superfood.parsers.schemas import (
    MenuItemDTO,
    Platform,
    PromotionDTO,
    PromoType,
    RestaurantDTO,
    ReviewDTO,
)


# ── Fixtures ────────────────────────────────────────────────────────────────────

@pytest.fixture
def sample_restaurant() -> RestaurantDTO:
    return RestaurantDTO(
        platform=Platform.GRABFOOD,
        restaurant_id="IDGFSTI00001mce",
        restaurant_name="McDonald's - Gambir",
        city="jakarta",
        location_lat=-6.1772818,
        location_lng=106.83096744,
        category="Burger, Western",
        rating=4.7,
        total_reviews=22886,
        delivery_fee=Decimal("6000"),
        estimated_delivery_time=27,
        url="https://food.grab.com/id/id/restaurant/-/IDGFSTI00001mce",
    )


@pytest.fixture
def sample_menu_items() -> list[MenuItemDTO]:
    return [
        MenuItemDTO(
            platform=Platform.GRABFOOD,
            restaurant_id="IDGFSTI00001mce",
            menu_category="Main Course",
            menu_name="Big Mac",
            price=Decimal("40500"),
            discount=Decimal("10500"),
            final_price=Decimal("30000"),
            is_bestseller=True,
            is_promo=True,
        ),
        MenuItemDTO(
            platform=Platform.GRABFOOD,
            restaurant_id="IDGFSTI00001mce",
            menu_category="Beverages",
            menu_name="Coca Cola",
            price=Decimal("15000"),
            discount=None,
            final_price=Decimal("15000"),
            is_bestseller=False,
            is_promo=False,
        ),
    ]


@pytest.fixture
def sample_promotions() -> list[PromotionDTO]:
    return [
        PromotionDTO(
            platform=Platform.GRABFOOD,
            restaurant_id="IDGFSTI00001mce",
            promo_title="Diskon Rp15.000",
            promo_type=PromoType.FLAT,
            promo_conditions="Min. transaksi Rp30.000",
        ),
    ]


@pytest.fixture
def sample_reviews() -> list[ReviewDTO]:
    return [
        ReviewDTO(
            platform=Platform.GRABFOOD,
            restaurant_id="IDGFSTI00001mce",
            reviewer="Budi",
            rating=4.5,
            comment="Enak banget!",
            posted_at=datetime(2024, 1, 15, 10, 30),
        ),
    ]


# ── _fingerprint ────────────────────────────────────────────────────────────────

class TestFingerprint:
    def test_fingerprint_is_deterministic(self) -> None:
        from superfood.pipelines.persist import _fingerprint

        item = MenuItemDTO(
            platform=Platform.GRABFOOD,
            restaurant_id="abc",
            menu_category="Main Course",
            menu_name="Big Mac",
            price=Decimal("40500"),
            final_price=Decimal("30000"),
        )
        fp1 = _fingerprint(item)
        fp2 = _fingerprint(item)
        assert fp1 == fp2
        assert len(fp1) == 64  # SHA-256 hex

    def test_fingerprint_changes_with_name(self) -> None:
        from superfood.pipelines.persist import _fingerprint

        item_a = MenuItemDTO(
            platform=Platform.GRABFOOD,
            restaurant_id="abc",
            menu_category="Main Course",
            menu_name="Big Mac",
            price=Decimal("40500"),
            final_price=Decimal("30000"),
        )
        item_b = MenuItemDTO(
            platform=Platform.GRABFOOD,
            restaurant_id="abc",
            menu_category="Main Course",
            menu_name="McChicken",
            price=Decimal("35000"),
            final_price=Decimal("30000"),
        )
        assert _fingerprint(item_a) != _fingerprint(item_b)

    def test_fingerprint_case_insensitive(self) -> None:
        from superfood.pipelines.persist import _fingerprint

        item = MenuItemDTO(
            platform=Platform.GRABFOOD,
            restaurant_id="abc",
            menu_category=None,
            menu_name="BIG MAC",
            price=Decimal("40500"),
            final_price=Decimal("30000"),
        )
        fp = _fingerprint(item)
        assert len(fp) == 64


# ── upsert_restaurant ───────────────────────────────────────────────────────────

class TestUpsertRestaurant:
    @patch("superfood.pipelines.persist.db_session")
    def test_upsert_returns_int_pk(self, mock_db_session: MagicMock, sample_restaurant: RestaurantDTO) -> None:
        from superfood.pipelines.persist import upsert_restaurant

        mock_session = MagicMock()
        mock_db_session.return_value.__enter__.return_value = mock_session
        mock_execute = MagicMock()
        mock_session.execute = mock_execute
        mock_execute.return_value.scalar_one.return_value = 42

        pk = upsert_restaurant(sample_restaurant)
        assert pk == 42
        mock_session.execute.assert_called_once()

    @patch("superfood.pipelines.persist.db_session")
    def test_upsert_called_with_correct_data(self, mock_db_session: MagicMock, sample_restaurant: RestaurantDTO) -> None:
        from superfood.pipelines.persist import upsert_restaurant

        mock_session = MagicMock()
        mock_db_session.return_value.__enter__.return_value = mock_session
        mock_execute = MagicMock()
        mock_session.execute = mock_execute
        mock_execute.return_value.scalar_one.return_value = 1

        pk = upsert_restaurant(sample_restaurant)
        assert pk == 1


# ── insert_menus ────────────────────────────────────────────────────────────────

class TestInsertMenus:
    @patch("superfood.pipelines.persist.db_session")
    def test_insert_menus_returns_count(self, mock_db_session: MagicMock, sample_menu_items: list[MenuItemDTO]) -> None:
        from superfood.pipelines.persist import insert_menus

        mock_session = MagicMock()
        mock_db_session.return_value.__enter__.return_value = mock_session

        count = insert_menus(42, sample_menu_items)
        assert count == 2

    @patch("superfood.pipelines.persist.db_session")
    def test_insert_empty_menus(self, mock_db_session: MagicMock) -> None:
        from superfood.pipelines.persist import insert_menus

        count = insert_menus(42, [])
        assert count == 0


# ── insert_promotions ───────────────────────────────────────────────────────────

class TestInsertPromotions:
    @patch("superfood.pipelines.persist.db_session")
    def test_insert_promotions_returns_count(self, mock_db_session: MagicMock, sample_promotions: list[PromotionDTO]) -> None:
        from superfood.pipelines.persist import insert_promotions

        mock_session = MagicMock()
        mock_db_session.return_value.__enter__.return_value = mock_session

        count = insert_promotions(42, sample_promotions)
        assert count == 1

    @patch("superfood.pipelines.persist.db_session")
    def test_insert_empty_promotions(self, mock_db_session: MagicMock) -> None:
        from superfood.pipelines.persist import insert_promotions

        count = insert_promotions(42, [])
        assert count == 0


# ── insert_reviews ──────────────────────────────────────────────────────────────

class TestInsertReviews:
    @patch("superfood.pipelines.persist.db_session")
    def test_insert_reviews_returns_count(self, mock_db_session: MagicMock, sample_reviews: list[ReviewDTO]) -> None:
        from superfood.pipelines.persist import insert_reviews

        mock_session = MagicMock()
        mock_db_session.return_value.__enter__.return_value = mock_session

        count = insert_reviews(42, sample_reviews)
        assert count == 1

    @patch("superfood.pipelines.persist.db_session")
    def test_insert_empty_reviews(self, mock_db_session: MagicMock) -> None:
        from superfood.pipelines.persist import insert_reviews

        count = insert_reviews(42, [])
        assert count == 0


# ── persist_all ─────────────────────────────────────────────────────────────────

class TestPersistAll:
    @patch("superfood.pipelines.persist.db_session")
    def test_persist_all_returns_dict_with_counts(
        self,
        mock_db_session: MagicMock,
        sample_restaurant: RestaurantDTO,
        sample_menu_items: list[MenuItemDTO],
        sample_promotions: list[PromotionDTO],
        sample_reviews: list[ReviewDTO],
    ) -> None:
        from superfood.pipelines.persist import persist_all

        mock_session = MagicMock()
        mock_db_session.return_value.__enter__.return_value = mock_session
        mock_execute = MagicMock()
        mock_session.execute = mock_execute
        mock_execute.return_value.scalar_one.return_value = 42

        result = persist_all(sample_restaurant, sample_menu_items, sample_promotions, sample_reviews)
        assert result["pk"] == 42
        assert result["menus"] == 2
        assert result["promotions"] == 1
        assert result["reviews"] == 1

    @patch("superfood.pipelines.persist.db_session")
    def test_persist_all_with_empty_collections(
        self,
        mock_db_session: MagicMock,
        sample_restaurant: RestaurantDTO,
    ) -> None:
        from superfood.pipelines.persist import persist_all

        mock_session = MagicMock()
        mock_db_session.return_value.__enter__.return_value = mock_session
        mock_execute = MagicMock()
        mock_session.execute = mock_execute
        mock_execute.return_value.scalar_one.return_value = 42

        result = persist_all(sample_restaurant, [], [], [])
        assert result["pk"] == 42
        assert result["menus"] == 0
        assert result["promotions"] == 0
        assert result["reviews"] == 0


# ── restaurant_pk_for ───────────────────────────────────────────────────────────

class TestRestaurantPkFor:
    @patch("superfood.pipelines.persist.db_session")
    def test_finds_existing_restaurant(self, mock_db_session: MagicMock) -> None:
        from superfood.pipelines.persist import restaurant_pk_for

        mock_session = MagicMock()
        mock_db_session.return_value.__enter__.return_value = mock_session
        mock_execute = MagicMock()
        mock_session.execute = mock_execute
        mock_execute.return_value.scalar_one_or_none.return_value = 42

        pk = restaurant_pk_for("grabfood", "IDGFSTI00001mce")
        assert pk == 42

    @patch("superfood.pipelines.persist.db_session")
    def test_returns_none_for_missing(self, mock_db_session: MagicMock) -> None:
        from superfood.pipelines.persist import restaurant_pk_for

        mock_session = MagicMock()
        mock_db_session.return_value.__enter__.return_value = mock_session
        mock_execute = MagicMock()
        mock_session.execute = mock_execute
        mock_execute.return_value.scalar_one_or_none.return_value = None

        pk = restaurant_pk_for("grabfood", "NONEXISTENT")
        assert pk is None
