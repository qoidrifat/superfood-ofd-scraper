"""Open one merchant detail page and capture its menu API."""
from __future__ import annotations

import asyncio
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from playwright.async_api import async_playwright  # noqa: E402

OUT = Path("/tmp/grabfood-menu")
OUT.mkdir(exist_ok=True)


async def main() -> None:
    api_pat = re.compile(r"/foodweb/(guest/)?v\d+", re.I)
    async with async_playwright() as pw:
        browser = await pw.chromium.launch(headless=True)
        ctx = await browser.new_context(
            user_agent=(
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/127.0.0.0 Safari/537.36"
            ),
            locale="id-ID",
            timezone_id="Asia/Jakarta",
            viewport={"width": 1366, "height": 768},
            geolocation={"latitude": -6.2088, "longitude": 106.8456},
            permissions=["geolocation"],
            extra_http_headers={"Accept-Language": "id-ID,id;q=0.9,en;q=0.7"},
        )
        page = await ctx.new_page()

        seq = 0

        async def on_response(resp):  # noqa: ANN001
            nonlocal seq
            try:
                if api_pat.search(resp.url) and "json" in (
                    resp.headers.get("content-type") or ""
                ):
                    body = await resp.text()
                    safe = re.sub(r"[^A-Za-z0-9._-]", "_", resp.url.split("/")[-1])[:60]
                    fname = f"{seq:03d}-{resp.status}-{safe}.json"
                    (OUT / fname).write_text(body)
                    print(f"saved {fname} ({len(body)} bytes) from {resp.url}", flush=True)
                    seq += 1
            except Exception as e:
                print("on_response err:", e, flush=True)

        page.on("response", on_response)

        # Need to get cookies first via the listing page (lat/lng based)
        try:
            print("→ priming via listing page", flush=True)
            r = await page.goto(
                "https://food.grab.com/id/id/restaurants",
                wait_until="domcontentloaded",
                timeout=45_000,
                referer="https://www.google.co.id/",
            )
            print("doc:", r.status if r else None, flush=True)
        except Exception as e:
            print("nav err:", e, flush=True)

        try:
            await page.wait_for_load_state("networkidle", timeout=20_000)
        except Exception:
            pass

        # Pick a known merchant ID and open its detail page.
        # From our captured search payload: McDonald's - Gambir = IDGFSTI00001mce
        mid = "IDGFSTI00001mce"
        print(f"→ navigating merchant detail for {mid}", flush=True)
        try:
            r = await page.goto(
                f"https://food.grab.com/id/id/restaurant/-/{mid}",
                wait_until="domcontentloaded",
                timeout=45_000,
            )
            print("doc:", r.status if r else None, flush=True)
        except Exception as e:
            print("nav err:", e, flush=True)

        try:
            await page.wait_for_load_state("networkidle", timeout=20_000)
        except Exception:
            pass

        for _ in range(3):
            await page.mouse.wheel(0, 4000)
            await page.wait_for_timeout(700)

        await page.screenshot(path=str(OUT / "merchant.png"), full_page=False)
        await browser.close()
    print(f"\n→ {seq} JSON bodies saved to {OUT}")


if __name__ == "__main__":
    asyncio.run(main())
