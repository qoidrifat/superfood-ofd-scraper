"""initial schema

Revision ID: 0001
Revises:
Create Date: 2024-10-01
"""
import sqlalchemy as sa
from alembic import op

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "restaurants",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("platform", sa.String(16), nullable=False),
        sa.Column("restaurant_id", sa.String(64), nullable=False),
        sa.Column("restaurant_name", sa.String(255), nullable=False),
        sa.Column("city", sa.String(64), nullable=False),
        sa.Column("location_lat", sa.Numeric(10, 7)),
        sa.Column("location_lng", sa.Numeric(10, 7)),
        sa.Column("category", sa.String(255)),
        sa.Column("rating", sa.Numeric(3, 2)),
        sa.Column("total_reviews", sa.Integer),
        sa.Column("delivery_fee", sa.Numeric(12, 2)),
        sa.Column("estimated_delivery_time", sa.Integer),
        sa.Column("url", sa.Text),
        sa.Column("first_seen_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("last_seen_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.UniqueConstraint("platform", "restaurant_id", name="uq_platform_rid"),
    )
    op.create_index("ix_restaurants_city", "restaurants", ["city"])
    op.create_index("ix_restaurants_rating", "restaurants", ["rating"])

    op.create_table(
        "menu_items",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column(
            "restaurant_pk",
            sa.Integer,
            sa.ForeignKey("restaurants.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("menu_category", sa.String(128)),
        sa.Column("menu_name", sa.String(255), nullable=False),
        sa.Column("price", sa.Numeric(12, 2), nullable=False),
        sa.Column("discount", sa.Numeric(12, 2)),
        sa.Column("final_price", sa.Numeric(12, 2), nullable=False),
        sa.Column("is_bestseller", sa.Boolean, server_default=sa.text("false")),
        sa.Column("is_promo", sa.Boolean, server_default=sa.text("false")),
        sa.Column("image_url", sa.Text),
        sa.Column("fingerprint", sa.CHAR(64), nullable=False),
        sa.Column("captured_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.UniqueConstraint(
            "restaurant_pk", "fingerprint", "captured_at", name="uq_menu_snapshot"
        ),
    )
    op.create_index("ix_menu_restaurant", "menu_items", ["restaurant_pk"])

    op.create_table(
        "promotions",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column(
            "restaurant_pk",
            sa.Integer,
            sa.ForeignKey("restaurants.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("promo_title", sa.String(255), nullable=False),
        sa.Column("promo_type", sa.String(32), nullable=False),
        sa.Column("promo_percentage", sa.Numeric(5, 2)),
        sa.Column("promo_conditions", sa.Text),
        sa.Column("valid_from", sa.DateTime(timezone=True)),
        sa.Column("valid_until", sa.DateTime(timezone=True)),
        sa.Column("captured_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )
    op.create_index("ix_promo_restaurant", "promotions", ["restaurant_pk"])

    op.create_table(
        "reviews",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column(
            "restaurant_pk",
            sa.Integer,
            sa.ForeignKey("restaurants.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("reviewer", sa.String(128)),
        sa.Column("rating", sa.Numeric(3, 2), nullable=False),
        sa.Column("comment", sa.Text),
        sa.Column("posted_at", sa.DateTime(timezone=True)),
        sa.Column("captured_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )


def downgrade() -> None:
    op.drop_table("reviews")
    op.drop_table("promotions")
    op.drop_table("menu_items")
    op.drop_table("restaurants")
