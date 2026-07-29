"""merchant_accounts table for the merchant-opt-in lane

Revision ID: 0002
Revises: 0001
Create Date: 2026-04-29
"""
import sqlalchemy as sa
from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "merchant_accounts",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column(
            "restaurant_pk",
            sa.Integer,
            sa.ForeignKey("restaurants.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("platform", sa.String(16), nullable=False),
        sa.Column("login_handle", sa.String(255), nullable=False),
        sa.Column("encrypted_secret", sa.LargeBinary, nullable=False),
        sa.Column("encrypted_session", sa.LargeBinary),
        sa.Column("session_expires_at", sa.DateTime(timezone=True)),
        sa.Column("last_login_at", sa.DateTime(timezone=True)),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
        ),
        sa.UniqueConstraint(
            "restaurant_pk", "platform", "login_handle", name="uq_merchant_account"
        ),
    )
    op.create_index(
        "ix_merchant_account_platform", "merchant_accounts", ["platform"]
    )


def downgrade() -> None:
    op.drop_index("ix_merchant_account_platform", "merchant_accounts")
    op.drop_table("merchant_accounts")
