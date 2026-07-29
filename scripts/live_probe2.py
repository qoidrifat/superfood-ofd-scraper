"""Round-2 live probe with smarter targets:

  - GoFood: try the homepage and a real outlet permalink (less aggressively gated).
  - GrabFood: trigger a real location pick + search to fire `/foodweb/v2/search`.
  - ShopeeFood: shopeefood.co.id (ID) is dead-DNS — use shopeefood.vn (same backend)
    AND probe food.shopee.co.id (the new Indonesian integration) for completeness.
"""
from __future__ import annotations

import asyncio
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from superfood.core.browser import StealthBrowser  # noqa: E402

OUT = Path("/tmp/superfood-probe2")
OUT.mkdir(exist_ok=True)


TARGETS = [
    {
        "platform": "gofood-home",
        "url": "https://gofood.co.id/",
        "api_pattern": re.compile(r"/api/.*?(restaurant|merchant|search|outlet|nearby)", re.I),
        "scroll": 6,
        "wait_idle": True,
    },
    {
        "platform": "gofood-outlet",
        # well-known Jakarta chain outlet — public permalink
        "url": "https://gofood.co.id/jakarta/restaurant/mcdonalds-sarinah-thamrin",
        "api_pattern": re.compile(r"/api/.*?(restaurant|menu|outlet)", re.I),
        "scroll": 4,
        "wait_idle": True,
    },
    {
        "platform": "grabfood-home",
        "url": "https://food.grab.com/id/en/",
        "api_pattern": re.compile(r"/foodweb/v\d+|search", re.I),
        "scroll": 4,
        "wait_idle": True,
    },
    {
        "platform": "shopeefood-vn",
        # ID domain shopeefood.co.id no longer resolves — VN runs the same backend.
        "url": "https://shopeefood.vn/ho-chi-minh/danh-sach-dia-diem-an-uong",
        "api_pattern": re.compile(r"/api/v\d+/(delivery|menu|search)", re.I),
        "scroll": 8,
        "wait_idle": False,
    },
    {
        "platform": "food-shopee-id",
        "url": "https://food.shopee.co.id/",
        "api_pattern": re.compile(r"/api/", re.I),
        "scroll": 4,
        "wait_idle": True,
    },
]


async def probe(target: dict) -> dict:
    platform = target["platform"]
    url = target["url"]
    api_pat: re.Pattern = target["api_pattern"]
    report: dict = {
        "platform": platform,
        "url": url,
        "doc_status": None,
        "final_url": None,
        "challenge": None,
        "blocked_by": None,
        "title": None,
        "api_responses": [],
        "screenshot": None,
        "err": None,
    }

    browser = StealthBrowser(headless=True)
    try:
        async with browser.page(locale="id-ID") as page:
            api_seen: list[dict] = []

            async def on_response(resp):  # noqa: ANN001
                try:
                    if api_pat.search(resp.url):
                        sample: str | None = None
                        try:
                            body = await resp.text()
                            sample = body[:600]
                        except Exception:
                            pass
                        api_seen.append(
                            {
                                "url": resp.url,
                                "status": resp.status,
                                "ct": resp.headers.get("content-type"),
                                "sample": sample,
                            }
                        )
                except Exception:
                    pass

            page.on("response", on_response)

            try:
                resp = await page.goto(
                    url,
                    wait_until="domcontentloaded",
                    timeout=45_000,
                )
                report["doc_status"] = resp.status if resp else None
            except Exception as e:
                report["err"] = f"goto: {type(e).__name__}: {e}"

            # Let SPA settle / WAF redirect.
            try:
                await page.wait_for_load_state(
                    "networkidle" if target.get("wait_idle") else "load", timeout=15_000
                )
            except Exception:
                pass

            try:
                report["title"] = await page.title()
                report["final_url"] = page.url
            except Exception:
                pass

            try:
                html = (await page.content()).lower()
            except Exception:
                html = ""

            for needle, label in [
                ("just a moment", "cloudflare"),
                ("attention required", "cloudflare"),
                ("access denied", "akamai"),
                ("captcha", "captcha"),
                ("tencent cloud waf", "tencent_waf"),
                ("your request has been interrupted", "tencent_waf"),
                ("pardon our interruption", "distil"),
            ]:
                if needle in html:
                    report["blocked_by"] = label
                    break

            for _ in range(int(target.get("scroll", 4))):
                try:
                    await page.mouse.wheel(0, 4000)
                    await page.wait_for_timeout(900)
                except Exception:
                    break

            shot = OUT / f"{platform}.png"
            try:
                await page.screenshot(path=str(shot))
                report["screenshot"] = str(shot)
            except Exception as e:
                report["err"] = (report["err"] or "") + f" | screenshot: {e}"

            report["api_responses"] = api_seen[:25]
    except Exception as e:
        report["err"] = f"browser: {type(e).__name__}: {e}"

    return report


async def main() -> None:
    reports = []
    for t in TARGETS:
        print(f"\n=== probing {t['platform']} ===", flush=True)
        r = await probe(t)
        reports.append(r)
        compact = {k: v for k, v in r.items() if k != "api_responses"}
        compact["api_responses_count"] = len(r["api_responses"])
        print(json.dumps(compact, indent=2, ensure_ascii=False), flush=True)
        if r["api_responses"]:
            print("First API hit:", flush=True)
            print(json.dumps(r["api_responses"][0], indent=2, ensure_ascii=False)[:1200])

    (OUT / "report.json").write_text(json.dumps(reports, indent=2, ensure_ascii=False))
    print(f"\nfull report -> {OUT / 'report.json'}")


if __name__ == "__main__":
    asyncio.run(main())
