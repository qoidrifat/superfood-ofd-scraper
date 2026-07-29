#!/usr/bin/env python3
"""Debug: check API key modal state and page rendering."""
import sys
import time
from pathlib import Path
from playwright.sync_api import sync_playwright

VITE_URL = "http://localhost:5173"

with sync_playwright() as p:
    browser = p.chromium.launch(headless=True, args=["--no-sandbox"])
    page = browser.new_page(viewport={"width": 1920, "height": 1080})

    # Set API key before anything else
    page.add_init_script("localStorage.setItem('superfood_api_key', 'test-key-123')")

    # Navigate to restaurants
    page.goto(f"{VITE_URL}/#/restaurants", wait_until="networkidle", timeout=30000)
    time.sleep(3)

    # Check localStorage
    ls_key = page.evaluate("localStorage.getItem('superfood_api_key')")
    print(f"localStorage key: '{ls_key}'")

    # Check if API key modal is visible
    fixed_count = page.evaluate("document.querySelectorAll('[class*=\"fixed\"]').length")
    print(f"Fixed/overlay elements: {fixed_count}")

    # Check text content (safe encoding)
    text = page.evaluate("document.body ? document.body.innerText.substring(0, 1000) : 'NO BODY'")
    safe_text = text.encode('ascii', errors='replace').decode('ascii')
    print(f"\nBody text (first 1000 chars):\n{safe_text}")

    # Check API key store value
    store_key = page.evaluate("""
        () => {
            // Try to find the apiKey store value via the Svelte component tree
            const appEl = document.querySelector('#app') || document.body;
            return appEl.__svelte?.ctx?.find?.(v => typeof v === 'string' && v.startsWith('test')) || 'NOT FOUND';
        }
    """)
    print(f"\nStore key: {store_key}")

    # Check if there's a "API Key Required" heading
    api_key_heading = page.evaluate("document.body.innerText.includes('API Key Required')")
    print(f"'API Key Required' visible: {api_key_heading}")

    # Check the page container structure
    classes = page.evaluate("""
        () => {
            const main = document.querySelector('main');
            if (!main) return 'NO MAIN';
            return Array.from(main.querySelectorAll('*')).slice(0, 50).map(el => 
                el.tagName + (el.className ? '.' + el.className.split(' ')[0] : '')
            ).join(', ');
        }
    """)
    print(f"\nMain content structure: {classes[:500]}")

    browser.close()
