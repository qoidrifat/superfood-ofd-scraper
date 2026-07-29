"""Load the captured merchant-detail JSON into Postgres via the regular pipeline.

Useful when the live IP is rate-limited and we want to demo the persistence
layer end-to-end without re-scraping. Pair this with `load_grabfood_capture.py`
which loads the listing payload first.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from superfood.parsers.schemas import RestaurantDTO  # noqa: E402
from superfood.pipelines.persist import (  # noqa: E402
    insert_menus,
    insert_promotions,
    restaurant_pk_for,
    upsert_restaurant,
)
from superfood.scrapers.grabfood import GrabFoodScraper  # noqa: E402

FIXTURES = ROOT / "tests" / "fixtures"


def main() -> None:
    payload = json.loads((FIXTURES / "grabfood_merchant.json").read_text())
    merchant = payload["merchant"]
    rid = merchant["ID"]

    pk = restaurant_pk_for("grabfood", rid)
    if pk is None:
        # Fall back: insert a stub so the menu has somewhere to land.
        dto = RestaurantDTO(
            platform="grabfood",  # type: ignore[arg-type]
            restaurant_id=rid,
            restaurant_name=merchant["name"],
            city="jakarta",
            location_lat=merchant["latlng"]["latitude"],
            location_lng=merchant["latlng"]["longitude"],
        )
        pk = upsert_restaurant(dto)
        print(f"[bootstrap] inserted stub restaurant pk={pk} for {rid}")

    items = GrabFoodScraper.parse_menu_payload(payload, restaurant_id=rid)
    promos = GrabFoodScraper.parse_promotions_payload(payload, restaurant_id=rid)
    inserted_menus = insert_menus(pk, items)
    inserted_promos = insert_promotions(pk, promos)
    print(
        f"merchant={merchant['name']} pk={pk} → "
        f"menus_parsed={len(items)} menus_inserted={inserted_menus} "
        f"promos_parsed={len(promos)} promos_inserted={inserted_promos}"
    )


if __name__ == "__main__":
    main()
