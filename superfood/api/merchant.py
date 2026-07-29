"""Merchant onboarding & session management API endpoints.

Provides a self-serve lane where merchants can:
  1. Register their portal credentials (handle + encrypted secret).
  2. Optional: store a TOTP seed for automated 2FA.
  3. Trigger an interactive login that captures session cookies.
  4. Monitor session status (active / expired).
  5. Remove their account.

All credential blobs are encrypted at rest via `CredentialVault` (Fernet).
All endpoints require API key authentication and rate limiting.
"""
from datetime import UTC, datetime
from typing import Any

from fastapi import APIRouter, Depends, Request, Response, status
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from superfood.api.auth import api_key_auth, limiter
from superfood.api.deps import NotFoundError, _db
from superfood.auth.base import AuthenticatorRegistry, MerchantSession
from superfood.auth.vault import CredentialVault, StoredCredential, TOTPSeed
from superfood.models import MerchantAccount, Restaurant
from superfood.utils.logging import logger

router = APIRouter(prefix="/v1/merchant", tags=["merchant"])


# Lazy vault — initialised on first use to avoid RuntimeError at
# module-import time when VAULT_KEY is not yet configured (e.g. tests).
_vault: CredentialVault | None = None


def _get_vault() -> CredentialVault:
    global _vault
    if _vault is None:
        _vault = CredentialVault()
    return _vault


# ── Schemas ────────────────────────────────────────────────────────────────────

class OnboardRequest(BaseModel):
    """Register a new merchant portal account."""

    restaurant_pk: int
    platform: str  # "gofood", "grabfood", "shopeefood"
    login_handle: str
    login_secret: str  # plaintext — encrypted before storage
    totp_seed: str | None = None  # base32-encoded, optional
    totp_label: str | None = None  # required if totp_seed provided


class AccountRead(BaseModel):
    """Public merchant account representation (no secrets)."""

    id: int
    restaurant_pk: int
    platform: str
    login_handle: str
    totp_label: str | None
    has_valid_session: bool
    session_expires_at: datetime | None
    last_login_at: datetime | None
    created_at: datetime

    @classmethod
    def from_orm(cls, account: MerchantAccount) -> "AccountRead":
        return cls(
            id=account.id,
            restaurant_pk=account.restaurant_pk,
            platform=account.platform,
            login_handle=account.login_handle,
            totp_label=account.totp_label,
            has_valid_session=account.has_valid_session,
            session_expires_at=account.session_expires_at,
            last_login_at=account.last_login_at,
            created_at=account.created_at,
        )


class StoreTOTPRequest(BaseModel):
    """Store a TOTP seed for automated 2FA."""

    totp_seed: str  # base32-encoded
    totp_label: str


class LoginResponse(BaseModel):
    """Result of an interactive login attempt."""

    success: bool
    session_expires_at: datetime | None = None
    message: str = ""


# ── Endpoints ──────────────────────────────────────────────────────────────────


@router.post("/onboard", status_code=status.HTTP_201_CREATED)
@limiter.limit("10/hour")
def onboard(
    request: Request,
    body: OnboardRequest,
    db: Session = Depends(_db),
    _auth: None = Depends(api_key_auth),
) -> AccountRead:
    """Register a new merchant portal account.

    The plaintext ``login_secret`` is immediately encrypted with Fernet
    before storage. If a ``totp_seed`` is provided, it is also encrypted.
    """
    # Verify the restaurant exists
    restaurant = db.execute(
        select(Restaurant).where(Restaurant.id == body.restaurant_pk)
    ).scalar_one_or_none()
    if not restaurant:
        raise NotFoundError("restaurant", body.restaurant_pk)

    # Validate platform
    if body.platform not in ("gofood", "grabfood", "shopeefood"):
        from fastapi import HTTPException

        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Unsupported platform: {body.platform}. Must be one of: gofood, grabfood, shopeefood.",
        )

    # Encrypt credential
    encrypted_secret = _get_vault().encrypt_credential(
        StoredCredential(handle=body.login_handle, secret=body.login_secret)
    )

    # Encrypt TOTP seed if provided
    encrypted_totp = None
    totp_label = None
    if body.totp_seed and body.totp_label:
        encrypted_totp = _get_vault().encrypt_totp_seed(
            TOTPSeed(label=body.totp_label, seed=body.totp_seed)
        )
        totp_label = body.totp_label

    account = MerchantAccount(
        restaurant_pk=body.restaurant_pk,
        platform=body.platform,
        login_handle=body.login_handle,
        encrypted_secret=encrypted_secret,
        encrypted_totp_seed=encrypted_totp,
        totp_label=totp_label,
        last_login_at=datetime.now(UTC),
    )
    db.add(account)
    db.commit()
    db.refresh(account)

    logger.info(
        "merchant.onboarded",
        account_id=account.id,
        platform=body.platform,
        login_handle=body.login_handle,
        has_totp=encrypted_totp is not None,
    )
    return AccountRead.from_orm(account)


@router.get("/accounts")
@limiter.limit("60/minute")
def list_accounts(
    request: Request,
    platform: str | None = None,
    db: Session = Depends(_db),
    _auth: None = Depends(api_key_auth),
) -> list[AccountRead]:
    """List all registered merchant accounts, optionally filtered by platform."""
    q = select(MerchantAccount)
    if platform:
        q = q.where(MerchantAccount.platform == platform)
    q = q.order_by(MerchantAccount.created_at.desc())

    accounts = db.execute(q).scalars().all()
    return [AccountRead.from_orm(a) for a in accounts]


@router.get("/accounts/{account_id}")
@limiter.limit("60/minute")
def get_account(
    request: Request,
    account_id: int,
    db: Session = Depends(_db),
    _auth: None = Depends(api_key_auth),
) -> AccountRead:
    """Get detailed information about a specific merchant account."""
    account = db.execute(
        select(MerchantAccount).where(MerchantAccount.id == account_id)
    ).scalar_one_or_none()
    if not account:
        raise NotFoundError("merchant_account", account_id)
    return AccountRead.from_orm(account)


@router.delete("/accounts/{account_id}", status_code=status.HTTP_204_NO_CONTENT)
@limiter.limit("10/hour")
def delete_account(
    request: Request,
    account_id: int,
    db: Session = Depends(_db),
    _auth: None = Depends(api_key_auth),
) -> Response:
    """Remove a merchant account and all associated encrypted data."""
    account = db.execute(
        select(MerchantAccount).where(MerchantAccount.id == account_id)
    ).scalar_one_or_none()
    if not account:
        raise NotFoundError("merchant_account", account_id)
    db.delete(account)
    db.commit()
    logger.info("merchant.deleted", account_id=account_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/accounts/{account_id}/totp")
@limiter.limit("10/hour")
def store_totp(
    request: Request,
    account_id: int,
    body: StoreTOTPRequest,
    db: Session = Depends(_db),
    _auth: None = Depends(api_key_auth),
) -> AccountRead:
    """Store or update a TOTP seed for automated 2FA on a merchant account."""
    account = db.execute(
        select(MerchantAccount).where(MerchantAccount.id == account_id)
    ).scalar_one_or_none()
    if not account:
        raise NotFoundError("merchant_account", account_id)

    encrypted_totp = _get_vault().encrypt_totp_seed(
        TOTPSeed(label=body.totp_label, seed=body.totp_seed)
    )
    account.encrypted_totp_seed = encrypted_totp
    account.totp_label = body.totp_label
    db.commit()
    db.refresh(account)

    logger.info("merchant.totp_stored", account_id=account_id, label=body.totp_label)
    return AccountRead.from_orm(account)


@router.post("/accounts/{account_id}/login")
@limiter.limit("5/hour")
async def trigger_login(
    request: Request,
    account_id: int,
    db: Session = Depends(_db),
    _auth: None = Depends(api_key_auth),
) -> LoginResponse:
    """Trigger an interactive login for a merchant account.

    This opens a real browser (Playwright) to perform the login flow.
    For platforms with 2FA, the operator must complete the OTP/TOTP step
    within the timeout window.

    On success, the session cookies are encrypted and stored in the database.
    """
    account = db.execute(
        select(MerchantAccount).where(MerchantAccount.id == account_id)
    ).scalar_one_or_none()
    if not account:
        raise NotFoundError("merchant_account", account_id)

    # Decrypt the stored credential to get the login secret
    try:
        cred = _get_vault().decrypt_credential(account.encrypted_secret)
    except RuntimeError as e:
        logger.error("merchant.login.decrypt_failed", account_id=account_id, err=str(e))
        return LoginResponse(success=False, message="Failed to decrypt stored credentials — vault key may have rotated.")

    # Get the authenticator for this platform
    try:
        auth_cls = AuthenticatorRegistry.get(account.platform)
    except ValueError as e:
        return LoginResponse(success=False, message=str(e))

    authenticator = auth_cls()

    try:
        # If TOTP is configured, generate the current code
        secret = cred.secret
        if account.encrypted_totp_seed:
            try:
                totp = _get_vault().decrypt_totp_seed(account.encrypted_totp_seed)
                totp_code = _get_vault().generate_totp_code(totp.seed)
                # For authenticators that accept TOTP in the secret field,
                # append the code. The authenticator subclass handles the rest.
                logger.info(
                    "merchant.login.totp_generated",
                    account_id=account_id,
                    label=totp.label,
                )
            except Exception as e:
                logger.warning("merchant.login.totp_failed", account_id=account_id, err=str(e))

        session = await authenticator.login(cred.handle, secret)
    except Exception as e:
        logger.error("merchant.login.failed", account_id=account_id, err=str(e))
        return LoginResponse(success=False, message=f"Login failed: {type(e).__name__}: {e}")

    # Encrypt and store the session
    encrypted_session = _get_vault().encrypt_session(session.to_dict())
    account.encrypted_session = encrypted_session
    account.session_expires_at = session.expires_at
    account.last_login_at = datetime.now(UTC)
    db.commit()

    logger.info(
        "merchant.login.success",
        account_id=account_id,
        expires_at=session.expires_at.isoformat() if session.expires_at else None,
    )
    return LoginResponse(
        success=True,
        session_expires_at=session.expires_at,
        message=f"Login successful. Session expires at {session.expires_at.isoformat() if session.expires_at else 'unknown'}.",
    )


@router.get("/accounts/{account_id}/session")
@limiter.limit("60/minute")
def check_session(
    request: Request,
    account_id: int,
    db: Session = Depends(_db),
    _auth: None = Depends(api_key_auth),
) -> dict[str, Any]:
    """Check whether the stored session is still valid."""
    account = db.execute(
        select(MerchantAccount).where(MerchantAccount.id == account_id)
    ).scalar_one_or_none()
    if not account:
        raise NotFoundError("merchant_account", account_id)

    return {
        "has_session": account.encrypted_session is not None,
        "is_valid": account.has_valid_session,
        "expires_at": account.session_expires_at.isoformat() if account.session_expires_at else None,
        "last_login_at": account.last_login_at.isoformat() if account.last_login_at else None,
        "has_totp": account.has_totp,
        "totp_label": account.totp_label,
    }
