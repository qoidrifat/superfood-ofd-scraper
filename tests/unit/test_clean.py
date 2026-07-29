from decimal import Decimal

from superfood.parsers.clean import (
    parse_delivery_minutes,
    parse_idr,
    parse_rating,
    parse_review_count,
)


def test_parse_idr_handles_dotted_thousands():
    assert parse_idr("Rp 25.000") == Decimal("25000")
    assert parse_idr("Rp25,000") == Decimal("25000")
    assert parse_idr("25k") == Decimal("25000")
    assert parse_idr(None) is None


def test_parse_rating_normalizes_comma_decimal():
    assert parse_rating("4,7") == 4.7
    assert parse_rating("Rating: 4.5/5") == 4.5
    assert parse_rating("") is None


def test_parse_review_count_handles_indonesian_units():
    assert parse_review_count("1.2rb+") == 1200
    assert parse_review_count("350 reviews") == 350


def test_parse_delivery_minutes_takes_midpoint():
    assert parse_delivery_minutes("25-30 min") == 27
    assert parse_delivery_minutes("20 min") == 20
