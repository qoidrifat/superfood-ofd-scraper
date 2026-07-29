# Merchant Portal Demo — SuperFood OFD Scraper

## Demo Flow Documentation

### Overview

The Merchant Portal is the **Tier-3** data acquisition strategy for the SuperFood OFD Scraper platform. Instead of scraping public restaurant pages (which are increasingly blocked by anti-bot systems), this approach authenticates *as the restaurant owner* via the platform's official merchant dashboard (GoBiz, GrabMerchant, Shopee Seller Center) and pulls data that the merchant is authorized to see.

This is the **production-ready** data acquisition strategy, as:
- ✅ Merchant-API traffic is treated as first-class by all three platforms
- ✅ Authenticated sessions bypass WAF and rate-limiting
- ✅ Richer data (orders, GMV, reviews, performance metrics)
- ✅ Legally sound — data the merchant already owns

---

### Demo Walkthrough

The automated demo (`demo_merchant_portal.py`) performs the following flow:

#### Step 1: Landing Page
The user is greeted with a premium SaaS landing page showcasing the platform's value proposition, supported platforms, and call-to-action buttons.

**Screenshot:** `01-merchant-landing.png`

#### Step 2: Dashboard
Clicking "Dashboard" reveals the main application interface with sidebar navigation, stat cards, and data overview. The sidebar contains links to all major sections including Merchant Portal.

**Screenshot:** `02-dashboard-with-sidebar.png`

#### Step 3: Merchant Accounts List
Navigating to the Merchant Portal page shows the list of registered merchant accounts with:
- Login handle (email/phone/username)
- Platform badge (GrabFood/GoFood/ShopeeFood)
- Session status indicator (green = active, amber = no session)
- TOTP configuration status
- Session expiration time
- Last login timestamp

Three pre-seeded demo accounts are displayed on first load:
| Account | Platform | Session | TOTP |
|---------|----------|---------|------|
| warung.makmur@email.com | GrabFood | ✅ Active | ✅ GrabMerchant OTP |
| +6281234567890 | GoFood | ❌ None | ❌ Not configured |
| bebek_bengil_shop | ShopeeFood | ✅ Active | ✅ Shopee Seller Center |

**Screenshot:** `03-merchant-accounts-list.png`

#### Step 4: Onboarding Form
Clicking "New Account" opens a registration form with:
- Restaurant selection dropdown (populated from database)
- Platform selector (GrabFood/GoFood/ShopeeFood)
- Login handle (email/phone/merchant ID)
- Password field (labeled "encrypted at rest")
- Expandable TOTP (2FA) configuration section

**Screenshot:** `04-merchant-onboard-form.png`

#### Step 5: Form Filled
The form is populated with realistic demo data:
- Restaurant selected from existing entries
- Platform: GrabFood
- Login handle: `demo.merchant@superfood.id`
- TOTP seed: `JBSWY3DPEHPK3PXP` (Base32)
- TOTP label: `Demo Merchant 2FA`

The TOTP section is expandable, keeping the form clean until needed.

**Screenshot:** `05-merchant-form-filled.png`

#### Step 6: Onboarding Complete
After submission, the new account appears at the top of the list with:
- Correct platform badge
- "No Session" status (pending first login)
- All detail fields populated

A success toast notification confirms the registration (not visible in static screenshot).

**Screenshot:** `06-merchant-onboarded.png`

#### Step 7: Accounts Updated
The full account list now shows 4 registered accounts including the new one.

**Screenshot:** `07-merchant-accounts-updated.png`

#### Step 8: Login Triggered
Clicking "Login" on the GoFood account (previously "No Session") triggers a simulated merchant portal login:
- The mock server creates a session cookie
- Sets session expiration (8 hours from now)
- Updates the account state to "Session Active"
- Returns success response

The login button shows a loading spinner during the request, then displays a success message.

**Screenshot:** `08-merchant-login-result.png`

#### Step 9: Final State
All 4 accounts now show active sessions. The demo flow is complete.

**Screenshot:** `09-merchant-portal-final.png`

---

### API Verification

After the browser demo, the script verifies the backend state via direct API calls:

```
GET /v1/merchant/accounts/2/session
  -> has_session: true
  -> session active ✓

GET /v1/merchant/accounts
  -> Total accounts: 4
  -> Active sessions: 4
  -> TOTP configured: 3
```

---

### Architecture

```
┌─ Browser (Svelte SPA) ─────────────────────┐
│                                              │
│  MerchantOnboarding.svelte                   │
│    ├── List accounts     ← GET /v1/merchant/accounts │
│    ├── Onboard form      → POST /v1/merchant/onboard │
│    ├── Login trigger     → POST /v1/merchant/accounts/{id}/login │
│    ├── Store TOTP        → POST /v1/merchant/accounts/{id}/totp │
│    ├── Check session     → GET /v1/merchant/accounts/{id}/session │
│    └── Delete account    → DELETE /v1/merchant/accounts/{id} │
│                                              │
└──────────────┬───────────────────────────────┘
               │ X-API-Key auth + JSON
┌──────────────▼───────────────────────────────┐
│  Backend (FastAPI / Mock Server)              │
│                                              │
│  /v1/merchant/* endpoints                    │
│    ├── List / Get / Delete accounts          │
│    ├── Onboard (store encrypted credentials) │
│    ├── Login (simulate portal auth)          │
│    └── TOTP (store 2FA seed)                 │
│                                              │
│  In-memory store (non-production)            │
│  Pre-seeded with 3 demo accounts             │
└──────────────────────────────────────────────┘
```

---

### Production Equivalent

The production implementation (`superfood/api/merchant.py`) uses:
- **PostgreSQL** for persistent account storage
- **CredentialVault** (Fernet encryption) for credential storage
- **Real merchant scrapers** (GoBiz, GrabMerchant, Shopee Seller)
- **Session refresh automation**
- **TOTP generation** via `pyotp` library
- **Circuit breaker** for failure isolation

The mock server used in this demo replicates the exact API contract so the frontend works identically in both development and production modes.

---

### Portfolio Impact

This feature demonstrates:

| Aspect | Demonstration |
|--------|--------------|
| **Full-stack** | Svelte SPA + FastAPI backend + database |
| **Security** | Encrypted credential storage, API key auth |
| **UX Design** | Clean onboarding flow, status indicators, loading states |
| **Error Handling** | Toast notifications, form validation, loading spinners |
| **Responsive** | Works on desktop and mobile viewports |
| **API Design** | RESTful endpoints with consistent error responses |
| **Automation** | Self-serve merchant registration, no manual intervention |
