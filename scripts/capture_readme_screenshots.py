#!/usr/bin/env python3
"""Capture fresh screenshots of the SuperFood dashboard for README.md."""

import subprocess
import sys
import time
from pathlib import Path

try:
    from playwright.sync_api import sync_playwright
except ImportError:
    print("Installing playwright...")
    subprocess.run([sys.executable, "-m", "pip", "install", "playwright"], check=True)
    subprocess.run([sys.executable, "-m", "playwright", "install", "chromium"], check=True)
    from playwright.sync_api import sync_playwright

BASE_URL = "http://localhost:5173"
OUTPUT = Path("docs/img")
OUTPUT.mkdir(parents=True, exist_ok=True)


def capture(name, page, full=False):
    dest = OUTPUT / name
    opts = {"path": str(dest), "full_page": full}
    if not full:
        opts["clip"] = {"x": 0, "y": 0, "width": 1440, "height": 900}
    page.screenshot(**opts)
    kb = dest.stat().st_size / 1024
    print(f"  OK {dest.name}  ({kb:.0f} KB)")


def verify(page):
    page.wait_for_timeout(2000)
    broken = page.evaluate("""() => {
        return Array.from(document.querySelectorAll('img'))
            .filter(img => !img.complete || img.naturalWidth === 0)
            .map(img => img.src || img.alt);
    }""")
    if broken:
        print(f"  WARNING: Broken images: {broken}")


def main():
    print("\n=== Capturing fresh screenshots for README.md ===\n")

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)

        # Desktop context
        ctx = browser.new_context(
            viewport={"width": 1440, "height": 900},
            device_scale_factor=2,
        )
        ctx.add_init_script(
            "localStorage.setItem('superfood_api_key', 'portfolio-key-789')"
        )
        page = ctx.new_page()

        # 1. Landing Page (hero image)
        print("1. Landing Page...")
        page.goto(f"{BASE_URL}/#/", wait_until="networkidle", timeout=15000)
        time.sleep(4)
        verify(page)
        capture("landing-page.png", page, full=True)

        # 2. Analytics Dashboard
        print("2. Analytics Dashboard...")
        page.goto(f"{BASE_URL}/#/dashboard", wait_until="networkidle", timeout=15000)
        time.sleep(3)
        verify(page)
        capture("analytics-dashboard.png", page, full=True)

        # 3. Restaurants / Data Browser
        print("3. Restaurants Data Browser...")
        page.goto(f"{BASE_URL}/#/restaurants", wait_until="networkidle", timeout=15000)
        time.sleep(2)
        verify(page)
        capture("restaurants-filters.png", page, full=True)

        # 4. Results Table (scrolled down)
        print("4. Results Table (scrolled)...")
        page.evaluate("window.scrollTo(0, 250)")
        time.sleep(0.5)
        verify(page)
        capture("results-table.png", page)

        # 5. Mobile Dashboard
        print("5. Mobile Dashboard...")
        mobile_ctx = browser.new_context(
            viewport={"width": 390, "height": 844},
            device_scale_factor=3,
        )
        mobile_ctx.add_init_script(
            "localStorage.setItem('superfood_api_key', 'portfolio-key-789')"
        )
        mobile = mobile_ctx.new_page()
        mobile.goto(f"{BASE_URL}/#/dashboard", wait_until="networkidle", timeout=15000)
        time.sleep(3)
        verify(mobile)
        mobile.screenshot(
            path=str(OUTPUT / "mobile-dashboard.png"),
        )
        kb = (OUTPUT / "mobile-dashboard.png").stat().st_size / 1024
        print(f"  OK mobile-dashboard.png  ({kb:.0f} KB)")
        mobile_ctx.close()

        # 6. Merchant Portal: Accounts List
        print("6. Merchant Portal - Accounts List...")
        page.goto(f"{BASE_URL}/#/merchant", wait_until="networkidle", timeout=15000)
        time.sleep(2)
        verify(page)
        capture("merchant-accounts-list.png", page, full=True)

        # 7. Merchant Portal: Onboard Form
        print("7. Merchant Onboard Form...")
        page.goto(f"{BASE_URL}/#/merchant", wait_until="networkidle", timeout=15000)
        time.sleep(1)
        btn = page.locator('button:has-text("New Account")')
        if btn.is_visible():
            btn.click()
            time.sleep(0.5)
        verify(page)
        capture("merchant-onboard-form.png", page)

        # 8. Merchant Portal: Form Filled
        print("8. Merchant Form Filled...")
        try:
            sel = page.locator("select").first
            if sel.is_visible():
                sel.select_option(index=1)
            inp = page.locator('input[placeholder*="Email"]')
            if inp.is_visible():
                inp.fill("merchant@example.com")
            pwd = page.locator('input[placeholder*="Password"]')
            if pwd.is_visible():
                pwd.fill("********")
            time.sleep(0.3)
        except Exception as e:
            print(f"  WARNING: Form fill issue: {e}")
        verify(page)
        capture("merchant-form-filled.png", page)

        # 9. Merchant Portal: Login Result
        print("9. Merchant Login Result...")
        page.goto(f"{BASE_URL}/#/merchant", wait_until="networkidle", timeout=15000)
        time.sleep(1)
        try:
            login_btn = page.locator('button:has-text("Login")').first
            if login_btn.is_visible():
                login_btn.click()
                time.sleep(2)
        except Exception as e:
            print(f"  WARNING: Login click issue: {e}")
        verify(page)
        capture("merchant-login-result.png", page)

        ctx.close()
        browser.close()

    # Summary
    print("\nScreenshots captured:")
    png_files = sorted(OUTPUT.glob("*.png"))
    total = 0
    for f in png_files:
        sz = f.stat().st_size
        total += sz
        print(f"  {f.name}  ({sz / 1024:.0f} KB)")
    print(f"  ----")
    print(f"  {len(png_files)} files  ({total / 1024:.0f} KB total)")
    print(f"\nDone. All screenshots saved to docs/img/\n")


if __name__ == "__main__":
    main()
