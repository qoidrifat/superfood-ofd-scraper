"""Deep dive on GrabFood — the round-3 probe found /id/id/restaurants returns 200.

Now we:
  1. Open the listing page in headful-style desktop config
  2. Trigger a location pick (or use existing geolocation)
  3. Capture every response matching `/api/` or `/foodweb`
  4. Save the first parseable JSON and pass it through our parser
"""
from __future__ import annotations

import asyncio
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from playwright.async_api import async_playwright  # noqa: E402

OUT = Path("/tmp/superfood-probe-grab")
OUT.mkdir(exist_ok=True)


async def main() -> None:
    api_pat = re.compile(r"/foodweb/v\d+|/api/v\d+|search|merchant", re.I)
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

        captured: list[dict] = []

        async def on_response(resp):  # noqa: ANN001
            try:
                if api_pat.search(resp.url):
                    body = ""
                    try:
                        body = await resp.text()
                    except Exception:
                        pass
                    captured.append(
                        {
                            "url": resp.url,
                            "status": resp.status,
                            "ct": resp.headers.get("content-type", ""),
                            "len": len(body),
                            "sample": body[:1500] if body else None,
                        }
                    )
            except Exception:
                pass

        page.on("response", on_response)

        print("→ navigating https://food.grab.com/id/id/restaurants", flush=True)
        try:
            resp = await page.goto(
                "https://food.grab.com/id/id/restaurants",
                wait_until="domcontentloaded",
                timeout=45_000,
                referer="https://www.google.co.id/",
            )
            print("doc:", resp.status, await page.title(), flush=True)
        except Exception as e:
            print("nav err:", e, flush=True)

        try:
            await page.wait_for_load_state("networkidle", timeout=20_000)
        except Exception:
            pass

        for _ in range(8):
            await page.mouse.wheel(0, 4000)
            await page.wait_for_timeout(800)

        await page.screenshot(path=str(OUT / "grabfood-listing.png"), full_page=True)
        Path(OUT / "grabfood-content.html").write_text(await page.content())

        # Save first 3 JSON-ish responses
        json_responses = [r for r in captured if "json" in (r["ct"] or "")]
        for i, r in enumerate(json_responses[:5]):
            (OUT / f"resp-{i:02d}.json").write_text(
                json.dumps(r, indent=2, ensure_ascii=False)
            )

        print(f"\n=== captured {len(captured)} matching responses ===", flush=True)
        for r in captured[:25]:
            print(f"  [{r['status']}] {r['ct'][:30]:30}  len={r['len']:>7}  {r['url'][:120]}",
                  flush=True)

        (OUT / "all-responses.json").write_text(
            json.dumps(captured, indent=2, ensure_ascii=False)
        )

        await browser.close()
    print(f"\nartifacts -> {OUT}")


if __name__ == "__main__":
    asyncio.run(main())
