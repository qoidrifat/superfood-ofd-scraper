#!/usr/bin/env python3
"""Demo Merchant Portal Flow -- automated Playwright walkthrough.

Demonstrates the full merchant onboarding lifecycle:
  landing page > dashboard > merchant list > onboard new > login > TOTP > session

Usage:
    python demo_merchant_portal.py
"""
from __future__ import annotations

import json
import sys
import urllib.request
from pathlib import Path

from playwright.sync_api import sync_playwright

HERE = Path(__file__).resolve().parent.parent  # Go up from scripts/ to project root
OUT = HERE / "portfolio-assets" / "screenshots"
OUT.mkdir(parents=True, exist_ok=True)

API_URL = "http://localhost:8000"
APP_URL = "http://localhost:5173"


def check_server(url: str, name: str) -> None:
    try:
        urllib.request.urlopen(url, timeout=3)
        print(f"  [OK] {name} is running")
    except Exception:
        print(f"  [FAIL] {name} is NOT running -- start it first!")
        sys.exit(1)


def screenshot(page, name: str) -> Path:
    path = OUT / name
    page.screenshot(path=str(path), full_page=True)
    sz = path.stat().st_size
    print(f"  [SS] {name}  ({sz // 1024} KB)")
    return path


def main():
    check_server(f"{API_URL}/healthz", "Mock API")
    check_server(APP_URL, "Svelte Frontend")

    print("\n=== Starting Merchant Portal Demo ===\n")

    browser = None
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            context = browser.new_context(
                viewport={"width": 1920, "height": 1080},
                device_scale_factor=2,
            )

            context.add_init_script(
                "localStorage.setItem('superfood_api_key', 'portfolio-key-789');"
            )

            page = context.new_page()

            # 1. Landing Page
            print("1. Loading Landing Page...")
            page.goto(APP_URL, wait_until="networkidle", timeout=20000)
            page.wait_for_timeout(2000)
            screenshot(page, "01-merchant-landing.png")

            # 2. Click Dashboard to enter the app with sidebar
            print("\n2. Entering Dashboard (to reveal sidebar)...")
            try:
                dashboard_btn = page.locator("button:has-text('Dashboard')").first
                dashboard_btn.wait_for(timeout=5000)
                dashboard_btn.click()
                page.wait_for_timeout(2000)
                page.wait_for_load_state("networkidle")
                print("   [OK] Clicked Dashboard button")
            except Exception as e:
                print(f"   [WARN] Dashboard button not found, trying direct URL: {e}")
                page.goto(f"{APP_URL}/#/dashboard", wait_until="networkidle", timeout=10000)
                page.wait_for_timeout(1000)

            print(f"   URL: {page.url}")
            screenshot(page, "02-dashboard-with-sidebar.png")

            # 3. Navigate to Merchant Portal via sidebar
            print("\n3. Navigating to Merchant Portal...")
            try:
                # The sidebar link uses use:link from svelte-spa-router
                # Each item is an <a> with href like #/merchant
                merchant_link = page.locator("a[href='#/merchant']").first
                merchant_link.wait_for(timeout=5000)
                merchant_link.click()
                page.wait_for_timeout(1500)
                page.wait_for_load_state("networkidle")
                print("   [OK] Clicked Merchant Portal link")
            except Exception as e:
                print(f"   [WARN] Could not find merchant link: {e}")
                # Fallback: try sidebar items
                sidebar_links = page.locator("a[href*='merchant']")
                if sidebar_links.count() > 0:
                    sidebar_links.first.click()
                    page.wait_for_timeout(1500)
                    page.wait_for_load_state("networkidle")
                    print("   [OK] Clicked merchant link via fallback")
                else:
                    # Direct navigation
                    page.goto(f"{APP_URL}/#/merchant", wait_until="networkidle", timeout=10000)
                    page.wait_for_timeout(1000)
                    print("   [OK] Navigated directly to /#/merchant")

            print(f"   URL: {page.url}")
            screenshot(page, "03-merchant-accounts-list.png")

            # 4. Verify seeded accounts
            print("\n4. Verifying seeded merchant accounts...")
            try:
                page.locator("text=warung.makmur").wait_for(timeout=5000)
                print("   [OK] Found: warung.makmur@email.com (GrabFood)")
                page.locator("text=+6281234567890").wait_for(timeout=3000)
                print("   [OK] Found: +6281234567890 (GoFood)")
                page.locator("text=bebek_bengil").wait_for(timeout=3000)
                print("   [OK] Found: bebek_bengil_shop (ShopeeFood)")
            except Exception as e:
                print(f"   [WARN] Account verification issue: {e}")

            # 5. Click New Account button
            print("\n5. Opening onboard form...")
            try:
                new_btn = page.locator("button:has-text('New Account')").first
                new_btn.wait_for(timeout=3000)
                new_btn.click()
                page.wait_for_timeout(800)
                print("   [OK] Form opened")
                screenshot(page, "04-merchant-onboard-form.png")
            except Exception as e:
                print(f"   [WARN] Could not click New Account: {e}")

            # 6. Fill onboarding form
            print("\n6. Filling onboarding form...")
            try:
                select = page.locator("select").first
                select.wait_for(timeout=3000)
                options_count = select.locator("option").count()
                print(f"   Select has {options_count} options")
                if options_count > 1:
                    select.select_option(index=1)
                    print("   [OK] Selected first restaurant")

                # Fill login handle
                text_inputs = page.locator("input[type=text]")
                for i in range(text_inputs.count()):
                    placeholder = text_inputs.nth(i).get_attribute("placeholder") or ""
                    if "Email" in placeholder or "phone" in placeholder or "merchant" in placeholder.lower() or placeholder == "":
                        # This is the login handle field
                        text_inputs.nth(i).fill("demo.merchant@superfood.id")
                        print("   [OK] Filled login handle")
                        break

                # Fill password
                pass_input = page.locator("input[type=password]").first
                if pass_input:
                    pass_input.fill("secure-demo-password-2024")
                    print("   [OK] Filled password")

                # Expand TOTP section
                details_summary = page.locator("summary:has-text('TOTP')").first
                if details_summary:
                    details_summary.click()
                    page.wait_for_timeout(500)
                    print("   [OK] Expanded TOTP section")

                    # Fill TOTP fields
                    text_inputs = page.locator("input[type=text]")
                    for i in range(text_inputs.count()):
                        placeholder = text_inputs.nth(i).get_attribute("placeholder") or ""
                        val = text_inputs.nth(i).input_value() or ""
                        if "JBSWY" in placeholder and val == "":
                            text_inputs.nth(i).fill("JBSWY3DPEHPK3PXP")
                            print("   [OK] Filled TOTP seed")
                        elif "Shopee" in placeholder or "e.g." in placeholder:
                            text_inputs.nth(i).fill("Demo Merchant 2FA")
                            print("   [OK] Filled TOTP label")

                screenshot(page, "05-merchant-form-filled.png")
            except Exception as e:
                print(f"   [WARN] Form fill issue: {e}")

            # 7. Submit
            print("\n7. Submitting onboarding form...")
            try:
                submit = page.locator("button[type=submit]:has-text('Register')").first
                submit.wait_for(timeout=3000)
                submit.click()
                page.wait_for_timeout(2000)
                print("   [OK] Form submitted")
                screenshot(page, "06-merchant-onboarded.png")
            except Exception as e:
                print(f"   [WARN] Submit issue: {e}")

            # 8. Verify new account
            print("\n8. Verifying new account in list...")
            page.wait_for_timeout(1000)
            try:
                page.locator("text=demo.merchant").wait_for(timeout=5000)
                print("   [OK] New account 'demo.merchant@superfood.id' appears!")
            except Exception:
                if "demo.merchant" in page.content():
                    print("   [OK] Found in page content")
                else:
                    print("   [WARN] Not found")

            screenshot(page, "07-merchant-accounts-updated.png")

            # 9. Login to GoFood account
            print("\n9. Logging into GoFood (No Session) account...")
            try:
                login_btns = page.locator("button:has-text('Login')")
                count = login_btns.count()
                print(f"   Found {count} Login buttons")

                # Find the button inside the No Session card
                for i in range(count):
                    try:
                        btn = login_btns.nth(i)
                        # Go up to the card container
                        card = btn.locator("xpath=ancestor::div[contains(@class, 'rounded-2xl')]")
                        if card.count() > 0:
                            text = card.text_content()
                            if "No Session" in (text or ""):
                                btn.click()
                                page.wait_for_timeout(2000)
                                print("   [OK] Login triggered for No Session account")
                                break
                    except Exception:
                        continue
                else:
                    # Fallback: click first Login button
                    if count > 0:
                        login_btns.first.click()
                        page.wait_for_timeout(2000)
                        print("   [OK] Login triggered (first button)")

                screenshot(page, "08-merchant-login-result.png")
            except Exception as e:
                print(f"   [WARN] Login issue: {e}")

            # 10. Final capture
            print("\n10. Capturing final state...")
            page.wait_for_timeout(1000)
            screenshot(page, "09-merchant-portal-final.png")

            print("\n=== Demo Complete ===\n")

            # 11. Verify via API
            print("Verifying login via API...")
            resp = urllib.request.urlopen(f"{API_URL}/v1/merchant/accounts/2/session", timeout=5)
            data = json.loads(resp.read())
            if data.get("has_session") or data.get("is_valid"):
                print(f"   [OK] Account #2 (GoFood) now has active session")
            else:
                print("   [WARN] Account #2 still has no session")

            resp2 = urllib.request.urlopen(f"{API_URL}/v1/merchant/accounts", timeout=5)
            accounts = json.loads(resp2.read())
            print(f"\n   Total accounts: {len(accounts)}")
            print(f"   Active sessions: {sum(1 for a in accounts if a.get('has_valid_session'))}")
            print(f"   TOTP configured: {sum(1 for a in accounts if a.get('has_totp'))}")

            context.close()
            browser.close()

    except Exception as e:
        print(f"\n[ERROR] {e}")
        if browser:
            try:
                browser.close()
            except Exception:
                pass
        raise

    print("\n[DONE] Merchant Portal Demo completed!")
    print(f"   Screenshots: {OUT}")
    print(f"   Usage: cd {HERE} && python scripts/demo_merchant_portal.py")


if __name__ == "__main__":
    main()
