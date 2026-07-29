"""Add TOTP seed columns to merchant_accounts for automated 2FA handling

Revision ID: 0004
Revises: 0003
Create Date: 2026-07-28
"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0004"
down_revision = "0003"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "merchant_accounts",
        sa.Column(
            "encrypted_totp_seed",
            sa.LargeBinary,
            nullable=True,
            comment="Fernet-encrypted TOTP seed for automated 2FA code generation",
        ),
    )
    op.add_column(
        "merchant_accounts",
        sa.Column(
            "totp_label",
            sa.String(128),
            nullable=True,
            comment="Human-readable label for the TOTP seed (e.g. 'Shopee Seller Center')",
        ),
    )
    # Index for finding accounts with TOTP enabled
    op.create_index(
        "ix_merchant_account_totp",
        "merchant_accounts",
        ["encrypted_totp_seed"],
        postgresql_where=sa.text("encrypted_totp_seed IS NOT NULL"),
    )


def downgrade() -> None:
    op.drop_index("ix_merchant_account_totp", table_name="merchant_accounts")
    op.drop_column("merchant_accounts", "totp_label")
    op.drop_column("merchant_accounts", "encrypted_totp_seed")
