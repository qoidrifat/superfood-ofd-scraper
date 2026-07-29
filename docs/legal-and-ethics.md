# Legal, ToS, and Ethics

> **TL;DR.** Public-page scraping of GoFood, GrabFood, and ShopeeFood violates
> their published Terms of Service. Indonesian law (UU ITE, UU PDP) further
> restricts unauthorized access to electronic systems and processing of
> personal data. SuperFood should treat the scraper here as a fallback and
> push hard for partner / merchant-opt-in paths in parallel.

## What the platforms say

- **GoFood / Gojek ToS** — "You may not access, monitor, or copy any content
  or information of this website using any robot, spider, scraper, or other
  automated means." (Gojek Terms of Service §6).
- **GrabFood / Grab ToS** — Section "Restrictions on Use" prohibits "any
  automated system that accesses the Services in a manner that sends more
  request messages to the Grab servers than a human can reasonably produce
  in the same period of time".
- **ShopeeFood / Shopee ToS** — "Members may not use any automated system,
  including without limitation 'robots,' 'spiders,' or 'offline readers'…"

## Indonesian law

- **UU ITE No. 11/2008 (as amended)** Art. 30: unauthorized access to an
  electronic system can carry up to 8 years' imprisonment.
- **UU PDP No. 27/2022** (Personal Data Protection Act): scraping reviewer
  names + comments is processing personal data and triggers consent /
  legitimate-interest obligations.

## Recommended posture for SuperFood

1. **Restaurant opt-in first.** Have each restaurant onboard via a
   `merchants_optin` flow where they share *their own* dashboard credentials
   (e.g. GoBiz, GrabMerchant, Shopee Seller Center). The scraper then runs as
   the merchant, fetching only that merchant's data — totally legitimate.
2. **Pursue partner-API access** with each platform's BD/data team. All three
   have private merchant analytics APIs.
3. **Use the public scraper here as R&D / fallback.** Cap volume aggressively,
   never store reviewer PII, and respect `robots.txt` even where ambiguous.
4. **Keep audit logs** of what was fetched and why; have legal sign off on the
   data-retention window (we default to 90 days for raw HTML).
5. **Geo-restrict.** Run only against ID exits; do not scale to other markets
   without separate legal review.

## What this repo does NOT do

- Does not bypass CAPTCHAs without a paid 3rd-party human-solver in the loop.
- Does not scrape reviewer email/phone — only username + rating + comment, and
  comments are configurable to be hashed before storage.
- Does not attempt to log into any platform without explicit merchant credentials.
