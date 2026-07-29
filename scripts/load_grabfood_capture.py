"""Parse the live GrabFood JSON we captured and persist via the SuperFood pipeline."""
from __future__ import annotations

import json
import sys
from glob import glob
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from superfood.parsers.clean import parse_idr, parse_rating, parse_review_count  # noqa: E402
from superfood.parsers.schemas import (  # noqa: E402
    Platform,
    PromotionDTO,
    PromoType,
    RestaurantDTO,
)
from superfood.pipelines.persist import (  # noqa: E402
    insert_promotions,
    upsert_restaurant,
)


def parse_merchant(m: dict, city: str) -> RestaurantDTO:
    brief = m.get("merchantBrief") or {}
    edt = m.get("estimatedDeliveryTime")
    if isinstance(edt, dict):
        edt = edt.get("value")
    return RestaurantDTO(
        platform=Platform.GRABFOOD,
        restaurant_id=m["id"],
        restaurant_name=m["address"]["name"],
        city=city,
        location_lat=m["latlng"]["latitude"],
        location_lng=m["latlng"]["longitude"],
        category=", ".join(brief.get("cuisine") or []) or None,
        rating=parse_rating(str(brief.get("rating"))) if brief.get("rating") else None,
        total_reviews=parse_review_count(str(brief.get("vote_count")))
        if brief.get("vote_count")
        else None,
        delivery_fee=parse_idr(
            (m.get("estimatedDeliveryFee") or {}).get("displayAmount")
        ),
        estimated_delivery_time=edt,
    )


def parse_promo(m: dict) -> PromotionDTO | None:
    """The listing payload exposes per-merchant promo flags + ad text."""
    brief = m.get("merchantBrief") or {}
    add_text = (brief.get("displayInfo") or {}).get("additionalText") or ""
    if not (brief.get("promo") or {}).get("hasPromo"):
        return None
    pct = None
    flat = parse_idr(add_text)  # "Diskon Rp15.000" → 15000
    ptype = PromoType.FLAT if flat else PromoType.PERCENTAGE
    if "%" in add_text:
        try:
            pct = float(add_text.split("%")[0].strip().split()[-1])
            ptype = PromoType.PERCENTAGE
        except ValueError:
            pct = None
    return PromotionDTO(
        platform=Platform.GRABFOOD,
        restaurant_id=m["id"],
        promo_title=add_text or "Promo",
        promo_type=ptype,
        promo_percentage=pct,
        promo_conditions=add_text or None,
    )


def main() -> None:
    files = sorted(glob("/tmp/grabfood-capture/*-search.json"))
    print(f"loading {len(files)} captured search payloads")
    seen: set[str] = set()
    n_rest = n_promo = 0

    for f in files:
        with open(f) as fp:
            data = json.load(fp)
        merchants = data.get("searchResult", {}).get("searchMerchants", []) or []
        print(f"  {Path(f).name}: {len(merchants)} merchants")
        for m in merchants:
            if m["id"] in seen:
                continue
            seen.add(m["id"])
            dto = parse_merchant(m, city="jakarta")
            pk = upsert_restaurant(dto)
            n_rest += 1
            promo = parse_promo(m)
            if promo:
                insert_promotions(pk, [promo])
                n_promo += 1

    print(f"\n→ inserted {n_rest} restaurants, {n_promo} promotions")


if __name__ == "__main__":
    main()
