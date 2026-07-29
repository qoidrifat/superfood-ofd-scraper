#!/usr/bin/env python3
"""Debug: understand what the restaurants page actually renders."""
import time
from pathlib import Path
from playwright.sync_api import sync_playwright

VITE_URL = "http://localhost:5173"
MOCK_URL = "http://localhost:8000"

with sync_playwright() as p:
    browser = p.chromium.launch(headless=True, args=["--no-sandbox"])
    page = browser.new_page(viewport={"width": 1920, "height": 1080})

    # Set API key before anything else
    page.add_init_script("localStorage.setItem('superfood_api_key', 'test-key-123')")

    # Navigate to restaurants
    page.goto(f"{VITE_URL}/#/restaurants", wait_until="domcontentloaded", timeout=30000)
    time.sleep(3)

    # Capture what's visible
    debug_dir = Path("debug_output")
    debug_dir.mkdir(exist_ok=True)
    page.screenshot(path=str(debug_dir / "after_nav.png"))
    
    # Check what's on the page
    html = page.content()
    with open(debug_dir / "page.html", "w", encoding="utf-8") as f:
        f.write(html)
    
    # Look for specific elements
    selectors = ["table", ".card", "h2", ".btn-primary", ".animate-fade-in", 
                 '[class*="fixed"]', "[class*=\"modal\"]", ".skeleton"]
    for sel in selectors:
        count = page.evaluate(f"document.querySelectorAll('{sel}').length")
        print(f"  {sel}: {count} elements")

    texts = page.evaluate("document.body?.innerText?.substring(0, 500) || 'NO BODY'")
    print(f"\nBody text (first 500 chars):\n{texts}")

    # Check if there's an API key modal
    modal = page.evaluate("!!document.querySelector('[class*=\"fixed\"]')")
    print(f"\nModal visible: {modal}")
    
    # Check localStorage and api
    ls_key = page.evaluate("localStorage.getItem('superfood_api_key')")
    print(f"localStorage key: '{ls_key}'")

    # Check console errors
    errors = page.evaluate("""
        () => {
            const entries = performance.getEntriesByType('resource');
            const failed = entries.filter(e => e.initiatorType === 'fetch' && e.responseStatus >= 400);
            return failed.map(e => e.name);
        }
    """)
    print(f"Failed API calls: {errors}")

    # Try fetching directly
    import urllib.request
    try:
        r = urllib.request.urlopen(f"{MOCK_URL}/v1/restaurants?limit=5&offset=0", timeout=3)
        data = r.read().decode()
        print(f"Direct API: OK ({len(data)} bytes)")
    except Exception as e:
        print(f"Direct API FAILED: {e}")

    browser.close()
