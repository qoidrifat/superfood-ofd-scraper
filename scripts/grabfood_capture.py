"""Single-shot capture of GrabFood Jakarta listing — saves the full JSON bodies.

Supports proxy from .env (PROXY_POOL_URL).
"""
from __future__ import annotations

import asyncio
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from playwright.async_api import async_playwright  # noqa: E402
from superfood.utils.config import get_settings  # noqa: E402


OUT = Path("/tmp/grabfood-capture")
OUT.mkdir(exist_ok=True)


async def main() -> None:
    settings = get_settings()
    api_pat = re.compile(r"/foodweb/(guest/)?v\d+", re.I)

    launch_kwargs = {"headless": True}
    if settings.proxy_pool_url:
        launch_kwargs["proxy"] = {"server": settings.proxy_pool_url}
        print(f"Proxy: {settings.proxy_pool_url[:60]}...", flush=True)
    else:
        print("No proxy configured — using direct connection", flush=True)

    async with async_playwright() as pw:
        browser = await pw.chromium.launch(**launch_kwargs)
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
                    fname = f"{seq:03d}-{resp.status}-{resp.url.rsplit('/', 1)[-1][:40]}.json"
                    fname = re.sub(r"[^A-Za-z0-9._-]", "_", fname)
                    (OUT / fname).write_text(body)
                    print(f"saved {fname} ({len(body)} bytes)", flush=True)
                    seq += 1
            except Exception as e:
                print("on_response err:", e, flush=True)

        page.on("response", on_response)

        try:
            resp = await page.goto(
                "https://food.grab.com/id/id/restaurants",
                wait_until="domcontentloaded",
                timeout=45_000,
                referer="https://www.google.co.id/",
            )
            print("doc:", resp.status if resp else None, await page.title(), flush=True)
        except Exception as e:
            print("nav err:", e, flush=True)

        try:
            await page.wait_for_load_state("networkidle", timeout=20_000)
        except Exception:
            pass

        for _ in range(8):
            await page.mouse.wheel(0, 4000)
            await page.wait_for_timeout(800)

        await page.screenshot(path=str(OUT / "listing.png"), full_page=False)
        await browser.close()
    print(f"\n→ {seq} JSON bodies saved to {OUT}")


if __name__ == "__main__":
    asyncio.run(main())
