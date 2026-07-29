from decimal import Decimal

import pytest
from pydantic import ValidationError

from superfood.parsers.schemas import MenuItemDTO, Platform, RestaurantDTO


def test_restaurant_dto_clamps_rating():
    r = RestaurantDTO(
        platform=Platform.GOFOOD,
        restaurant_id="123",
        restaurant_name="Mie Gacoan",
        city="jakarta",
        rating=4.789,
    )
    assert r.rating == 4.79


def test_restaurant_dto_rejects_rating_above_5():
    with pytest.raises(ValidationError):
        RestaurantDTO(
            platform=Platform.GOFOOD,
            restaurant_id="x",
            restaurant_name="x",
            city="x",
            rating=6,
        )


def test_menu_item_dto_basic():
    m = MenuItemDTO(
        platform=Platform.GRABFOOD,
        restaurant_id="abc",
        menu_name="Es Teh",
        price=Decimal("5000"),
        final_price=Decimal("4000"),
        is_promo=True,
    )
    assert m.is_promo is True
    assert m.final_price == Decimal("4000")
