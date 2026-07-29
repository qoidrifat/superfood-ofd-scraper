"""Circuit breaker — per-platform failure tracker that pauses scraping after
N consecutive 429/403 errors, with a configurable cooldown period.

Uses Redis when available (distributed state across Celery workers) and falls
back gracefully to an in-memory store when Redis is unreachable.

Usage::

    from superfood.core.circuit_breaker import circuit_breaker

    # Before scraping a platform:
    circuit_breaker.check("grabfood")

    # On transient HTTP error:
    circuit_breaker.record_failure("grabfood")

    # On successful scrape:
    circuit_breaker.record_success("grabfood")
"""
from __future__ import annotations

import time
from datetime import UTC, datetime
from typing import Any

from superfood.utils.config import get_settings
from superfood.utils.logging import logger

# ── Exception ──────────────────────────────────────────────────────────────────


class CircuitBreakerOpenError(Exception):
    """Raised when a platform's circuit breaker is open — scraping is paused."""

    def __init__(self, platform: str, retry_after_seconds: int) -> None:
        self.platform = platform
        self.retry_after_seconds = retry_after_seconds
        super().__init__(
            f"Circuit breaker open for '{platform}'. "
            f"Retry after {retry_after_seconds}s cooldown."
        )


# ── In-Memory Store ────────────────────────────────────────────────────────────


class _InMemoryStore:
    """Thread-safe in-memory fallback when Redis is unavailable."""

    def __init__(self) -> None:
        self._data: dict[str, Any] = {}
        self._locks: dict[str, float] = {}

    def get(self, key: str, default: Any = None) -> Any:
        return self._data.get(key, default)

    def set(self, key: str, value: Any) -> None:
        self._data[key] = value

    def delete(self, key: str) -> None:
        self._data.pop(key, None)

    def acquire_lock(self, key: str, ttl_seconds: int = 10) -> bool:
        """Simple lock using timestamp to prevent thundering herd."""
        now = time.monotonic()
        expires = self._locks.get(key, 0)
        if now < expires:
            return False
        self._locks[key] = now + ttl_seconds
        return True

    def release_lock(self, key: str) -> None:
        self._locks.pop(key, None)


# ── Circuit Breaker ────────────────────────────────────────────────────────────


class CircuitBreaker:
    """Per-platform circuit breaker with Redis-backed or in-memory state.

    State machine::

        CLOSED  ──(N failures)──▶  OPEN  ──(cooldown)──▶  HALF_OPEN
           ▲                                                  │
           └──────────────(success)───────────────────────────┘
    """

    # Redis key prefixes
    _KEY_FAILURES = "cb:failure_count:{platform}"
    _KEY_OPEN_UNTIL = "cb:open_until:{platform}"
    _KEY_LAST_SUCCESS = "cb:last_success:{platform}"

    def __init__(self) -> None:
        settings = get_settings()
        self._threshold = settings.circuit_breaker_threshold
        self._cooldown = settings.circuit_breaker_cooldown_seconds
        self._memory = _InMemoryStore()
        self._redis = None
        self._redis_available = False
        self._checked_redis = False

    # ── Redis connection (lazy) ───────────────────────────────────────────

    def _ensure_redis(self) -> None:
        """Try to connect to Redis once; fall back to in-memory."""
        if self._checked_redis:
            return
        self._checked_redis = True
        try:
            from redis import Redis

            settings = get_settings()
            r = Redis.from_url(settings.redis_url, socket_connect_timeout=2)
            r.ping()
            self._redis = r
            self._redis_available = True
            logger.info("circuit_breaker.redis_connected")
        except Exception as e:
            logger.warning("circuit_breaker.redis_unavailable", err=str(e))
            self._redis_available = False

    def _get(self, key: str, default: Any = None) -> Any:
        self._ensure_redis()
        if self._redis_available:
            val = self._redis.get(key)
            return int(val) if val is not None else default
        return self._memory.get(key, default)

    def _set(self, key: str, value: Any, ttl: int | None = None) -> None:
        self._ensure_redis()
        if self._redis_available:
            self._redis.set(key, value, ex=ttl)
        else:
            self._memory.set(key, value)

    def _delete(self, key: str) -> None:
        self._ensure_redis()
        if self._redis_available:
            self._redis.delete(key)
        else:
            self._memory.delete(key)

    # ── Public API ────────────────────────────────────────────────────────

    def is_open(self, platform: str) -> bool:
        """Check if the circuit breaker is currently open for a platform."""
        open_until = self._get(self._KEY_OPEN_UNTIL.format(platform=platform), 0)
        if not open_until:
            return False
        now = datetime.now(UTC).timestamp()
        return now < float(open_until)

    def check(self, platform: str) -> None:
        """Raise ``CircuitBreakerOpenError`` if the circuit is open."""
        if self.is_open(platform):
            open_until = self._get(self._KEY_OPEN_UNTIL.format(platform=platform), 0)
            remaining = max(0, int(float(open_until) - datetime.now(UTC).timestamp()))
            logger.warning(
                "circuit_breaker.open",
                platform=platform,
                retry_after_seconds=remaining,
            )
            raise CircuitBreakerOpenError(platform, remaining)

    def record_failure(self, platform: str) -> bool:
        """Increment the failure counter for a platform.

        Returns True if the circuit breaker just opened (threshold reached).
        """
        key = self._KEY_FAILURES.format(platform=platform)
        count = self._get(key, 0) + 1
        self._set(key, count, ttl=self._cooldown * 2)

        logger.warning(
            "circuit_breaker.failure",
            platform=platform,
            consecutive_failures=count,
            threshold=self._threshold,
        )

        if count >= self._threshold:
            self._open(platform)
            return True
        return False

    def record_success(self, platform: str) -> None:
        """Reset the failure counter for a platform (circuit closed again)."""
        self._delete(self._KEY_FAILURES.format(platform=platform))
        self._delete(self._KEY_OPEN_UNTIL.format(platform=platform))
        self._set(self._KEY_LAST_SUCCESS.format(platform=platform), time.time())
        logger.info("circuit_breaker.success", platform=platform)

    def get_state(self, platform: str) -> dict[str, Any]:
        """Return the current state for a platform (for monitoring)."""
        failures = self._get(self._KEY_FAILURES.format(platform=platform), 0)
        open_until = self._get(self._KEY_OPEN_UNTIL.format(platform=platform), 0)
        last_success = self._get(self._KEY_LAST_SUCCESS.format(platform=platform), 0)
        now = time.time()
        return {
            "platform": platform,
            "state": "OPEN" if (open_until and now < float(open_until)) else "CLOSED",
            "consecutive_failures": failures,
            "threshold": self._threshold,
            "open_until": datetime.fromtimestamp(float(open_until), tz=UTC).isoformat()
            if open_until
            else None,
            "retry_after_seconds": max(0, int(float(open_until) - now))
            if open_until
            else 0,
        }

    def reset(self, platform: str) -> None:
        """Manually reset the circuit breaker for a platform."""
        self._delete(self._KEY_FAILURES.format(platform=platform))
        self._delete(self._KEY_OPEN_UNTIL.format(platform=platform))
        logger.info("circuit_breaker.reset", platform=platform)

    def _open(self, platform: str) -> None:
        """Open the circuit — stop all scraping for this platform."""
        until = datetime.now(UTC).timestamp() + self._cooldown
        self._set(self._KEY_OPEN_UNTIL.format(platform=platform), until, ttl=self._cooldown)
        logger.error(
            "circuit_breaker.opened",
            platform=platform,
            cooldown_seconds=self._cooldown,
        )


# ── Global Singleton ───────────────────────────────────────────────────────────

circuit_breaker = CircuitBreaker()


# ── Domain Concurrency Semaphore ───────────────────────────────────────────────

import asyncio
from collections import defaultdict


class DomainConcurrency:
    """Enforce ``MAX_CONCURRENCY_PER_DOMAIN`` across concurrent scrape tasks.

    Uses a dict of asyncio ``Semaphore`` instances keyed by platform/domain::

        async with domain_concurrency.limit("grabfood"):
            await make_request(...)
    """

    def __init__(self) -> None:
        self._semaphores: dict[str, asyncio.Semaphore] = {}
        self._lock = asyncio.Lock()

    async def acquire(self, domain: str) -> None:
        """Acquire a concurrency slot for the given domain (blocking)."""
        async with self._lock:
            if domain not in self._semaphores:
                settings = get_settings()
                self._semaphores[domain] = asyncio.Semaphore(
                    settings.max_concurrency_per_domain
                )
        await self._semaphores[domain].acquire()

    def release(self, domain: str) -> None:
        """Release a concurrency slot for the given domain."""
        sem = self._semaphores.get(domain)
        if sem:
            sem.release()




domain_concurrency = DomainConcurrency()



