"""Session factory + dependency for FastAPI / Celery."""
from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager

from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from superfood.utils.config import get_settings

_engine = create_engine(get_settings().database_url, pool_pre_ping=True, pool_size=10)
SessionLocal = sessionmaker(_engine, expire_on_commit=False)

# Re-exported for health-check and other engine-level operations.
# For normal usage, prefer the db_session() context manager.
__all__ = ["_engine", "SessionLocal", "db_session"]


@contextmanager
def db_session() -> Iterator[Session]:
    s = SessionLocal()
    try:
        yield s
        s.commit()
    except Exception:
        s.rollback()
        raise
    finally:
        s.close()
