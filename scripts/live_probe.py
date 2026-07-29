"""Live probe of GoFood / GrabFood / ShopeeFood from this VM.

Goals:
  1. Use the StealthBrowser configured in superfood/core/browser.py.
  2. Open each platform's listing page and record:
       - final URL after redirects
       - HTTP status of the document and of every API/XHR response
       - whether we hit a Cloudflare/Akamai challenge
       - a sample of any captured JSON payload (first 500 chars per response)
       - a screenshot at /tmp/<platform>.png
  3. Print a structured report so we can match it against our parsers.

This is run as a sibling of `superfood/`; we import StealthBrowser to prove the
exact code we shipped works end-to-end, not a one-off.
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

OUT = Path("/tmp/superfood-probe")
OUT.mkdir(exist_ok=True)


TARGETS = [
    {
        "platform": "gofood",
        "url": "https://gofood.co.id/jakarta/restaurants",
        "api_pattern": re.compile(r"/api/.*?(restaurant|merchant|search|outlet|nearby)", re.I),
    },
    {
        "platform": "grabfood",
        "url": "https://food.grab.com/id/en",
        "api_pattern": re.compile(r"/foodweb/v2|/foodweb/v1|/search", re.I),
    },
    {
        "platform": "shopeefood",
        "url": "https://shopeefood.co.id/jakarta/danh-sach-dia-diem-an-uong",
        "api_pattern": re.compile(r"/api/v\d+/(delivery|menu|search)", re.I),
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
        "api_responses": [],
        "screenshot": None,
        "title": None,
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
                            sample = body[:500]
                        except Exception:
                            sample = None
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
                resp = await page.goto(url, wait_until="domcontentloaded", timeout=30_000)
                report["doc_status"] = resp.status if resp else None
                report["final_url"] = page.url
                report["title"] = await page.title()
            except Exception as e:
                report["err"] = f"goto: {type(e).__name__}: {e}"

            # Detect common challenges / blocks.
            html = ""
            try:
                html = (await page.content())[:8000]
            except Exception:
                pass
            for needle, label in [
                ("Just a moment", "cloudflare"),
                ("Attention Required", "cloudflare"),
                ("Access denied", "akamai/wax"),
                ("captcha", "captcha"),
                ("Pardon Our Interruption", "distil"),
            ]:
                if needle.lower() in html.lower():
                    report["challenge"] = label
                    break

            # Give the SPA a chance to fire XHRs.
            try:
                await page.wait_for_timeout(4000)
                await page.mouse.wheel(0, 4000)
                await page.wait_for_timeout(2500)
            except Exception:
                pass

            shot = OUT / f"{platform}.png"
            try:
                await page.screenshot(path=str(shot), full_page=False)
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
        print(json.dumps(
            {k: (v if k != "api_responses" else f"{len(v)} responses captured")
             for k, v in r.items()},
            indent=2, ensure_ascii=False,
        ), flush=True)

    (OUT / "report.json").write_text(json.dumps(reports, indent=2, ensure_ascii=False))
    print(f"\nfull report -> {OUT / 'report.json'}")


if __name__ == "__main__":
    asyncio.run(main())
