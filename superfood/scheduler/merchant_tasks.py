"""Celery tasks for merchant session lifecycle management.

- refresh_expiring_sessions: runs hourly, refreshes any session within 30 minutes
  of expiry using the authenticator's headless refresh flow.
- refresh_merchant_session: refreshes a specific session (used by the API
  and also callable directly for manual refresh).
"""
from __future__ import annotations

import asyncio
from datetime import UTC, datetime, timedelta

from sqlalchemy import select

from superfood.auth.base import AuthenticatorRegistry
from superfood.auth.vault import CredentialVault
from superfood.models import MerchantAccount
from superfood.models.session import db_session
from superfood.scheduler.celery_app import app
from superfood.utils.logging import logger

_vault = CredentialVault()


@app.task(
    name="superfood.scheduler.merchant.refresh_expiring_sessions",
    bind=True,
)
def refresh_expiring_sessions(self) -> dict:
    """Refresh all merchant sessions that expire within the next 30 minutes.

    Runs on the beat schedule (default: every 30 minutes). Uses each
    authenticator's headless ``refresh_session()`` method to avoid browser
    overhead. Only accounts with a stored session are checked.
    """
    now = datetime.now(UTC)
    threshold = now + timedelta(minutes=30)

    refreshed = 0
    failed = 0
    skipped = 0

    with db_session() as s:
        accounts = s.execute(
            select(MerchantAccount).where(
                MerchantAccount.encrypted_session.isnot(None),
                MerchantAccount.session_expires_at.isnot(None),
            )
        ).scalars().all()

        for account in accounts:
            # Skip sessions that are still fresh (> 30 min remaining)
            if account.session_expires_at and account.session_expires_at > threshold:
                skipped += 1
                continue

            result = _refresh_single(account)
            if result:
                refreshed += 1
            else:
                failed += 1

    logger.info(
        "merchant.refresh_batch",
        refreshed=refreshed,
        failed=failed,
        skipped=skipped,
    )
    return {"refreshed": refreshed, "failed": failed, "skipped": skipped}


@app.task(
    name="superfood.scheduler.merchant.refresh_session",
    bind=True,
    autoretry_for=(Exception,),
    retry_backoff=30,
    max_retries=2,
)
def refresh_merchant_session(self, account_id: int) -> bool:
    """Refresh a specific merchant account's session.

    Can be called manually via the Celery shell or triggered by the API.
    """
    with db_session() as s:
        account = s.execute(
            select(MerchantAccount).where(MerchantAccount.id == account_id)
        ).scalar_one_or_none()
        if not account:
            logger.error("merchant.refresh.not_found", account_id=account_id)
            return False

        return _refresh_single(account)


def _refresh_single(account: MerchantAccount) -> bool:
    """Refresh a single merchant account's session in-place.

    Uses the authenticator's headless ``refresh_session()`` to mint a new
    session from the stored cookies/tokens, then encrypts and stores it.
    """
    try:
        auth_cls = AuthenticatorRegistry.get(account.platform)
    except ValueError as e:
        logger.error("merchant.refresh.unknown_platform", platform=account.platform, err=str(e))
        return False

    # Decrypt the current stored session
    if not account.encrypted_session:
        logger.warning("merchant.refresh.no_session", account_id=account.id)
        return False

    try:
        stored_session = _vault.decrypt_session(account.encrypted_session)
    except RuntimeError:
        logger.error("merchant.refresh.decrypt_failed", account_id=account.id)
        return False

    from superfood.auth.base import MerchantSession

    current = MerchantSession.from_dict(stored_session)
    authenticator = auth_cls()

    # Create a fresh event loop to avoid RuntimeError when called
    # from an existing async context (Celery worker pools).
    loop = asyncio.new_event_loop()
    try:
        new_session = loop.run_until_complete(
            _do_refresh_one(authenticator, current, account)
        )
        return new_session
    finally:
        loop.close()


async def _do_refresh_one(
    authenticator: Any,
    current: Any,
    account: MerchantAccount,
) -> bool:
    """Inner async refresh — reusable from both synchronous Celery tasks
    and future async contexts.
    """
    try:
        new_session = await authenticator.refresh_session(current)
    except Exception as e:
        logger.error(
            "merchant.refresh.failed",
            account_id=account.id,
            platform=account.platform,
            err=str(e),
        )
        return False

    # Encrypt and store the refreshed session
    with db_session() as s:
        db_account = s.execute(
            select(MerchantAccount).where(MerchantAccount.id == account.id)
        ).scalar_one_or_none()
        if not db_account:
            return False

        encrypted = _vault.encrypt_session(new_session.to_dict())
        db_account.encrypted_session = encrypted
        db_account.session_expires_at = new_session.expires_at
        db_account.last_login_at = datetime.now(UTC)
        s.commit()

    logger.info(
        "merchant.refresh.success",
        account_id=account.id,
        platform=account.platform,
        expires_at=new_session.expires_at.isoformat() if new_session.expires_at else None,
    )
    return True
