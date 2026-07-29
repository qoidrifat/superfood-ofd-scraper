"""SQLAlchemy ORM models — normalized OLTP schema."""
from __future__ import annotations

from datetime import datetime
from decimal import Decimal

from sqlalchemy import (
    CHAR,
    Boolean,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    LargeBinary,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(DeclarativeBase):
    pass


class Restaurant(Base):
    __tablename__ = "restaurants"

    id: Mapped[int] = mapped_column(primary_key=True)
    platform: Mapped[str] = mapped_column(String(16), nullable=False)
    restaurant_id: Mapped[str] = mapped_column(String(64), nullable=False)
    restaurant_name: Mapped[str] = mapped_column(String(255), nullable=False)
    city: Mapped[str] = mapped_column(String(64), nullable=False)
    location_lat: Mapped[float | None] = mapped_column(Numeric(10, 7))
    location_lng: Mapped[float | None] = mapped_column(Numeric(10, 7))
    category: Mapped[str | None] = mapped_column(String(255))
    rating: Mapped[float | None] = mapped_column(Numeric(3, 2))
    total_reviews: Mapped[int | None] = mapped_column(Integer)
    delivery_fee: Mapped[Decimal | None] = mapped_column(Numeric(12, 2))
    estimated_delivery_time: Mapped[int | None] = mapped_column(Integer)
    url: Mapped[str | None] = mapped_column(Text)
    first_seen_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    last_seen_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    menus: Mapped[list[MenuItem]] = relationship(back_populates="restaurant")
    promotions: Mapped[list[Promotion]] = relationship(back_populates="restaurant")
    reviews: Mapped[list[Review]] = relationship(back_populates="restaurant")
    merchant_accounts: Mapped[list[MerchantAccount]] = relationship(
        back_populates="restaurant"
    )

    __table_args__ = (
        UniqueConstraint("platform", "restaurant_id", name="uq_platform_rid"),
        Index("ix_restaurants_city", "city"),
        Index("ix_restaurants_rating", "rating"),
    )


class MenuItem(Base):
    __tablename__ = "menu_items"

    id: Mapped[int] = mapped_column(primary_key=True)
    restaurant_pk: Mapped[int] = mapped_column(
        ForeignKey("restaurants.id", ondelete="CASCADE"), nullable=False
    )
    menu_category: Mapped[str | None] = mapped_column(String(128))
    menu_name: Mapped[str] = mapped_column(String(255), nullable=False)
    price: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    discount: Mapped[Decimal | None] = mapped_column(Numeric(12, 2))
    final_price: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    is_bestseller: Mapped[bool] = mapped_column(Boolean, default=False)
    is_promo: Mapped[bool] = mapped_column(Boolean, default=False)
    image_url: Mapped[str | None] = mapped_column(Text)
    fingerprint: Mapped[str] = mapped_column(CHAR(64), nullable=False)  # sha256(name+cat)
    captured_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    restaurant: Mapped[Restaurant] = relationship(back_populates="menus")

    __table_args__ = (
        UniqueConstraint("restaurant_pk", "fingerprint", "captured_at", name="uq_menu_snapshot"),
        Index("ix_menu_restaurant", "restaurant_pk"),
    )


class Promotion(Base):
    __tablename__ = "promotions"

    id: Mapped[int] = mapped_column(primary_key=True)
    restaurant_pk: Mapped[int] = mapped_column(
        ForeignKey("restaurants.id", ondelete="CASCADE"), nullable=False
    )
    promo_title: Mapped[str] = mapped_column(String(255), nullable=False)
    promo_type: Mapped[str] = mapped_column(String(32), nullable=False)
    promo_percentage: Mapped[float | None] = mapped_column(Numeric(5, 2))
    promo_conditions: Mapped[str | None] = mapped_column(Text)
    valid_from: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    valid_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    captured_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    restaurant: Mapped[Restaurant] = relationship(back_populates="promotions")

    __table_args__ = (Index("ix_promo_restaurant", "restaurant_pk"),)


class MerchantAccount(Base):
    """A restaurant's *own* credentials for the merchant portal of a platform.

    SuperFood operates these on behalf of the restaurant after the restaurant
    consents (OAuth-style flow). The scraper logs in *as the merchant* and
    pulls data only that merchant is allowed to see — the legal & sustainable
    counterpart to public scraping.
    """

    __tablename__ = "merchant_accounts"

    id: Mapped[int] = mapped_column(primary_key=True)
    restaurant_pk: Mapped[int] = mapped_column(
        ForeignKey("restaurants.id", ondelete="CASCADE"), nullable=False
    )
    platform: Mapped[str] = mapped_column(String(16), nullable=False)
    # Free-form identifier the merchant uses to log in (email / phone / username).
    # Stored as plaintext because most portals allow the merchant to look it up
    # in their welcome email anyway.
    login_handle: Mapped[str] = mapped_column(String(255), nullable=False)
    # Encrypted (Fernet) credential blob. Never log this column.
    # Encrypted (Fernet) credential blob. Never log this column.
    encrypted_secret: Mapped[bytes] = mapped_column(LargeBinary, nullable=False)
    # JSON blob of cookies / tokens captured after a successful login,
    # encrypted at rest.
    encrypted_session: Mapped[bytes | None] = mapped_column(LargeBinary)
    session_expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # Fernet-encrypted TOTP seed for automated 2FA code generation
    encrypted_totp_seed: Mapped[bytes | None] = mapped_column(LargeBinary, nullable=True)
    # Human-readable label for the TOTP seed (e.g. 'Shopee Seller Center')
    totp_label: Mapped[str | None] = mapped_column(String(128), nullable=True)
    last_login_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    restaurant: Mapped[Restaurant] = relationship(back_populates="merchant_accounts")

    @property
    def has_valid_session(self) -> bool:
        """Check if the stored session is still valid (not expired)."""
        from datetime import UTC, datetime

        if self.session_expires_at is None:
            return False
        return self.session_expires_at > datetime.now(UTC)

    @property
    def has_totp(self) -> bool:
        """Check if a TOTP seed is configured for this account."""
        return self.encrypted_totp_seed is not None and self.totp_label is not None

    __table_args__ = (
        UniqueConstraint(
            "restaurant_pk", "platform", "login_handle", name="uq_merchant_account"
        ),
        Index("ix_merchant_account_platform", "platform"),
    )


class Review(Base):
    __tablename__ = "reviews"

    id: Mapped[int] = mapped_column(primary_key=True)
    restaurant_pk: Mapped[int] = mapped_column(
        ForeignKey("restaurants.id", ondelete="CASCADE"), nullable=False
    )
    reviewer: Mapped[str | None] = mapped_column(String(128))
    rating: Mapped[float] = mapped_column(Numeric(3, 2), nullable=False)
    comment: Mapped[str | None] = mapped_column(Text)
    posted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    captured_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    restaurant: Mapped[Restaurant] = relationship(back_populates="reviews")
