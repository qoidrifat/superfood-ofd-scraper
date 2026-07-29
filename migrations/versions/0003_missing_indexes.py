"""Add missing indexes for frequently filtered columns

Revision ID: 0003
Revises: 0002
Create Date: 2026-07-28
"""
from __future__ import annotations

from alembic import op

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Restaurants: platform is frequently filtered in API queries
    op.create_index("ix_restaurants_platform", "restaurants", ["platform"])

    # Menu items: is_promo is commonly filtered for promo-only views
    op.create_index("ix_menu_is_promo", "menu_items", ["is_promo"])

    # Promotions: valid_until is used for active-promotion queries
    op.create_index("ix_promo_valid_until", "promotions", ["valid_until"])

    # Composite index: platform + city is the most common query pattern
    op.create_index("ix_restaurants_platform_city", "restaurants", ["platform", "city"])

    # Composite index: restaurant_pk + is_promo for menu queries
    op.create_index("ix_menu_restaurant_promo", "menu_items", ["restaurant_pk", "is_promo"])


def downgrade() -> None:
    op.drop_index("ix_menu_restaurant_promo", table_name="menu_items")
    op.drop_index("ix_restaurants_platform_city", table_name="restaurants")
    op.drop_index("ix_promo_valid_until", table_name="promotions")
    op.drop_index("ix_menu_is_promo", table_name="menu_items")
    op.drop_index("ix_restaurants_platform", table_name="restaurants")
