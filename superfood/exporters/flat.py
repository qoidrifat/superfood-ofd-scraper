"""Streaming JSON / CSV exporters used by the API and CLI."""
from __future__ import annotations

import csv
import io
import json
from collections.abc import Iterator

from sqlalchemy import select
from sqlalchemy.orm import Session

from superfood.models import MenuItem, Promotion, Restaurant


def _row_to_dict(row, model_class=None) -> dict:  # type: ignore[no-untyped-def]
    if model_class is None:
        model_class = type(row)
    return {
        c.name: (
            v.isoformat()
            if hasattr(v := getattr(row, c.name), "isoformat")
            else (str(v) if v is not None else None)
        )
        for c in model_class.__table__.columns
    }


_TABLES = {
    "restaurants": Restaurant,
    "menus": MenuItem,
    "promotions": Promotion,
}


def iter_json(db: Session, entity: str) -> Iterator[bytes]:
    model = _TABLES[entity]
    yield b"["
    first = True
    for row in db.execute(select(model)).scalars().yield_per(500):
        prefix = b"" if first else b","
        yield prefix + json.dumps(_row_to_dict(row, model), default=str).encode()
        first = False
    yield b"]"


def iter_csv(db: Session, entity: str) -> Iterator[bytes]:
    model = _TABLES[entity]
    cols = [c.name for c in model.__table__.columns]
    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=cols)
    writer.writeheader()
    yield buf.getvalue().encode()
    for row in db.execute(select(model)).scalars().yield_per(500):
        buf.seek(0)
        buf.truncate()
        writer.writerow(_row_to_dict(row, model))
        yield buf.getvalue().encode()
