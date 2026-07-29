"""Field-level cleaners used by every parser regardless of platform."""
from __future__ import annotations

import re
from decimal import Decimal

_PRICE_RE = re.compile(r"[^0-9]+")


def parse_idr(raw: str | None) -> Decimal | None:
    """Parse 'Rp 25.000', 'Rp25,000', '25k' → Decimal('25000')."""
    if not raw:
        return None
    raw = raw.lower().strip()
    if raw.endswith("k"):
        return Decimal(raw[:-1].replace(",", ".")) * 1000
    digits = _PRICE_RE.sub("", raw)
    return Decimal(digits) if digits else None


def parse_rating(raw: str | None) -> float | None:
    if not raw:
        return None
    m = re.search(r"\d+([.,]\d+)?", raw)
    return float(m.group(0).replace(",", ".")) if m else None


def parse_review_count(raw: str | None) -> int | None:
    """'1.2rb+' → 1200; '350 reviews' → 350."""
    if not raw:
        return None
    raw = raw.lower().replace("+", "").strip()
    if "rb" in raw or "k" in raw:
        n = float(re.sub(r"[^0-9.]", "", raw.replace(",", ".")))
        return int(n * 1000)
    digits = re.sub(r"[^0-9]", "", raw)
    return int(digits) if digits else None


def parse_delivery_minutes(raw: str | None) -> int | None:
    """'25-30 min' → 28 (midpoint)."""
    if not raw:
        return None
    nums = [int(x) for x in re.findall(r"\d+", raw)]
    if not nums:
        return None
    return sum(nums) // len(nums)
