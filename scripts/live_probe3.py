"""Round-3 probe: try harder against the Indonesian frontends.

Angles tried:
  1. Mobile UA + mobile viewport (1 try per platform)
  2. Desktop Chrome with realistic Indonesian referrer chain (Google → SERP → site)
  3. CDP-attached real Chrome on the desktop (different rendering profile)
"""
from __future__ import annotations

import asyncio
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from playwright.async_api import async_playwright  # noqa: E402

OUT = Path("/tmp/superfood-probe3")
OUT.mkdir(exist_ok=True)


PLATFORMS = [
    ("gofood-id", "https://gofood.co.id/jakarta/restaurants"),
    ("grabfood-id", "https://food.grab.com/id/id/restaurants"),
    ("shopeefood-id", "https://shopeefood.co.id/"),
]


async def try_mobile(pw, url: str) -> dict:
    iphone = pw.devices["iPhone 13"]
    browser = await pw.chromium.launch(headless=True)
    ctx = await browser.new_context(**iphone, locale="id-ID", timezone_id="Asia/Jakarta")
    page = await ctx.new_page()
    out: dict = {"strategy": "mobile_ua", "url": url}
    try:
        resp = await page.goto(url, wait_until="domcontentloaded", timeout=30_000)
        out["doc_status"] = resp.status if resp else None
        out["title"] = await page.title()
        out["final_url"] = page.url
        html = (await page.content()).lower()
        out["wafy"] = any(s in html for s in ["waf", "interrupted", "captcha", "denied", "429"])
    except Exception as e:
        out["err"] = f"{type(e).__name__}: {e}"
    finally:
        await browser.close()
    return out


async def try_referrer(pw, url: str) -> dict:
    browser = await pw.chromium.launch(headless=True)
    ctx = await browser.new_context(
        user_agent=(
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/127.0.0.0 Safari/537.36"
        ),
        locale="id-ID",
        timezone_id="Asia/Jakarta",
        viewport={"width": 1366, "height": 768},
        extra_http_headers={
            "Accept-Language": "id-ID,id;q=0.9,en-US;q=0.8,en;q=0.7",
            "Sec-Ch-Ua": '"Chromium";v="127", "Not)A;Brand";v="99"',
            "Sec-Ch-Ua-Mobile": "?0",
            "Sec-Ch-Ua-Platform": '"Windows"',
        },
    )
    page = await ctx.new_page()
    out: dict = {"strategy": "google_referrer", "url": url}
    try:
        # Warm up via google.co.id so the request looks like a SERP click.
        await page.goto("https://www.google.co.id/", wait_until="domcontentloaded", timeout=20_000)
        await page.wait_for_timeout(1000)
        resp = await page.goto(
            url, wait_until="domcontentloaded", timeout=30_000, referer="https://www.google.co.id/"
        )
        out["doc_status"] = resp.status if resp else None
        out["title"] = await page.title()
        out["final_url"] = page.url
        html = (await page.content()).lower()
        out["wafy"] = any(s in html for s in ["waf", "interrupted", "captcha", "denied", "429"])
    except Exception as e:
        out["err"] = f"{type(e).__name__}: {e}"
    finally:
        await browser.close()
    return out


async def try_cdp_existing(pw, url: str) -> dict:
    """Attach to the already-running desktop Chrome (CDP at 29229)."""
    out: dict = {"strategy": "cdp_existing_chrome", "url": url}
    try:
        browser = await pw.chromium.connect_over_cdp("http://localhost:29229")
        ctx = browser.contexts[0]
        page = await ctx.new_page()
        try:
            resp = await page.goto(url, wait_until="domcontentloaded", timeout=30_000)
            out["doc_status"] = resp.status if resp else None
            out["title"] = await page.title()
            out["final_url"] = page.url
            html = (await page.content()).lower()
            out["wafy"] = any(s in html for s in ["waf", "interrupted", "captcha", "denied", "429"])
        finally:
            await page.close()
            await browser.close()
    except Exception as e:
        out["err"] = f"{type(e).__name__}: {e}"
    return out


async def main() -> None:
    findings: dict = {}
    async with async_playwright() as pw:
        for name, url in PLATFORMS:
            print(f"\n=== {name} ===", flush=True)
            findings[name] = []
            for fn in (try_mobile, try_referrer, try_cdp_existing):
                r = await fn(pw, url)
                findings[name].append(r)
                print(json.dumps(r, indent=2, ensure_ascii=False)[:600], flush=True)
                await asyncio.sleep(2)

    (OUT / "findings.json").write_text(json.dumps(findings, indent=2, ensure_ascii=False))
    print(f"\nfull findings -> {OUT / 'findings.json'}")


if __name__ == "__main__":
    asyncio.run(main())
