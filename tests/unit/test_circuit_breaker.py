"""Tests for the circuit breaker and domain concurrency limiter."""
from __future__ import annotations

import time
from unittest.mock import MagicMock, patch

import pytest

from superfood.core.circuit_breaker import (
    CircuitBreaker,
    CircuitBreakerOpenError,
    DomainConcurrency,
    _InMemoryStore,
)


# ── InMemoryStore ──────────────────────────────────────────────────────────────

class TestInMemoryStore:
    def test_get_set(self) -> None:
        store = _InMemoryStore()
        store.set("key1", 42)
        assert store.get("key1") == 42
        assert store.get("nonexistent", "default") == "default"

    def test_delete(self) -> None:
        store = _InMemoryStore()
        store.set("key1", 42)
        store.delete("key1")
        assert store.get("key1") is None

    def test_lock(self) -> None:
        store = _InMemoryStore()
        assert store.acquire_lock("lock1") is True
        assert store.acquire_lock("lock1") is False  # already locked
        store.release_lock("lock1")
        assert store.acquire_lock("lock1") is True  # can lock again


# ── CircuitBreaker ────────────────────────────────────────────────────────────

class TestCircuitBreaker:
    @patch("superfood.core.circuit_breaker.get_settings")
    def test_starts_closed(self, mock_settings: MagicMock) -> None:
        """Circuit breaker should start closed for any platform."""
        settings = MagicMock()
        settings.circuit_breaker_threshold = 3
        settings.circuit_breaker_cooldown_seconds = 60
        settings.redis_url = ""
        mock_settings.return_value = settings

        cb = CircuitBreaker()
        assert cb.is_open("grabfood") is False
        # check() should not raise
        cb.check("grabfood")

    @patch("superfood.core.circuit_breaker.get_settings")
    def test_opens_after_n_failures(self, mock_settings: MagicMock) -> None:
        """After N consecutive failures, the circuit should open."""
        settings = MagicMock()
        settings.circuit_breaker_threshold = 3
        settings.circuit_breaker_cooldown_seconds = 60
        settings.redis_url = ""
        mock_settings.return_value = settings

        cb = CircuitBreaker()

        # First two failures — should stay closed
        assert cb.record_failure("grabfood") is False
        assert cb.is_open("grabfood") is False
        assert cb.record_failure("grabfood") is False
        assert cb.is_open("grabfood") is False

        # Third failure — should open
        assert cb.record_failure("grabfood") is True
        assert cb.is_open("grabfood") is True

    @patch("superfood.core.circuit_breaker.get_settings")
    def test_check_raises_when_open(self, mock_settings: MagicMock) -> None:
        """check() should raise CircuitBreakerOpenError when circuit is open."""
        settings = MagicMock()
        settings.circuit_breaker_threshold = 1
        settings.circuit_breaker_cooldown_seconds = 60
        settings.redis_url = ""
        mock_settings.return_value = settings

        cb = CircuitBreaker()
        cb.record_failure("grabfood")

        with pytest.raises(CircuitBreakerOpenError):
            cb.check("grabfood")

    @patch("superfood.core.circuit_breaker.get_settings")
    def test_success_resets_counter(self, mock_settings: MagicMock) -> None:
        """A successful scrape should reset the failure counter."""
        settings = MagicMock()
        settings.circuit_breaker_threshold = 3
        settings.circuit_breaker_cooldown_seconds = 60
        settings.redis_url = ""
        mock_settings.return_value = settings

        cb = CircuitBreaker()
        cb.record_failure("grabfood")
        cb.record_failure("grabfood")

        # Success resets counter
        cb.record_success("grabfood")
        assert cb.is_open("grabfood") is False

        # Now we should need 3 more failures to open
        assert cb.record_failure("grabfood") is False
        assert cb.record_failure("grabfood") is False
        assert cb.record_failure("grabfood") is True

    @patch("superfood.core.circuit_breaker.get_settings")
    def test_per_platform_isolation(self, mock_settings: MagicMock) -> None:
        """Failures on one platform should not affect another."""
        settings = MagicMock()
        settings.circuit_breaker_threshold = 2
        settings.circuit_breaker_cooldown_seconds = 60
        settings.redis_url = ""
        mock_settings.return_value = settings

        cb = CircuitBreaker()
        cb.record_failure("grabfood")
        cb.record_failure("grabfood")  # opens grabfood

        assert cb.is_open("grabfood") is True
        assert cb.is_open("gofood") is False  # unaffected

    @patch("superfood.core.circuit_breaker.get_settings")
    def test_reset_manually(self, mock_settings: MagicMock) -> None:
        """Manual reset should close the circuit."""
        settings = MagicMock()
        settings.circuit_breaker_threshold = 1
        settings.circuit_breaker_cooldown_seconds = 60
        settings.redis_url = ""
        mock_settings.return_value = settings

        cb = CircuitBreaker()
        cb.record_failure("grabfood")
        assert cb.is_open("grabfood") is True

        cb.reset("grabfood")
        assert cb.is_open("grabfood") is False

    @patch("superfood.core.circuit_breaker.get_settings")
    def test_get_state(self, mock_settings: MagicMock) -> None:
        """get_state should return a dict with the current state."""
        settings = MagicMock()
        settings.circuit_breaker_threshold = 3
        settings.circuit_breaker_cooldown_seconds = 300
        settings.redis_url = ""
        mock_settings.return_value = settings

        cb = CircuitBreaker()
        state = cb.get_state("grabfood")
        assert state["platform"] == "grabfood"
        assert state["state"] == "CLOSED"
        assert state["consecutive_failures"] == 0
        assert state["threshold"] == 3

        cb.record_failure("grabfood")
        state = cb.get_state("grabfood")
        assert state["consecutive_failures"] == 1

    @patch("superfood.core.circuit_breaker.get_settings")
    def test_open_state_details(self, mock_settings: MagicMock) -> None:
        """get_state should show OPEN state with retry_after."""
        settings = MagicMock()
        settings.circuit_breaker_threshold = 1
        settings.circuit_breaker_cooldown_seconds = 300
        settings.redis_url = ""
        mock_settings.return_value = settings

        cb = CircuitBreaker()
        cb.record_failure("grabfood")
        state = cb.get_state("grabfood")
        assert state["state"] == "OPEN"
        assert 280 <= state["retry_after_seconds"] <= 300


# ── DomainConcurrency ──────────────────────────────────────────────────────────

class TestDomainConcurrency:
    @pytest.mark.asyncio
    @patch("superfood.core.circuit_breaker.get_settings")
    async def test_semaphore_created_per_domain(self, mock_settings: MagicMock) -> None:
        """Each domain should get its own semaphore."""
        settings = MagicMock()
        settings.max_concurrency_per_domain = 2
        mock_settings.return_value = settings

        dc = DomainConcurrency()
        await dc.acquire("grabfood")
        await dc.acquire("grabfood")  # Should succeed (max 2)

        # Try acquiring a third (should block, but we'll just check
        # that the semaphore exists for the right domain)
        assert "grabfood" in dc._semaphores
        assert dc._semaphores["grabfood"]._value == 0  # both slots used

        dc.release("grabfood")
        assert dc._semaphores["grabfood"]._value == 1

    @pytest.mark.asyncio
    @patch("superfood.core.circuit_breaker.get_settings")
    async def test_separate_semaphores_per_domain(self, mock_settings: MagicMock) -> None:
        """Different domains should have independent concurrency limits."""
        settings = MagicMock()
        settings.max_concurrency_per_domain = 1
        mock_settings.return_value = settings

        dc = DomainConcurrency()
        await dc.acquire("grabfood")
        await dc.acquire("gofood")  # different domain, should work

        assert "grabfood" in dc._semaphores
        assert "gofood" in dc._semaphores
        # Each should have its own limit
        assert dc._semaphores["grabfood"]._value == 0
        assert dc._semaphores["gofood"]._value == 0

        dc.release("grabfood")
        dc.release("gofood")


# ── CircuitBreakerOpenError ────────────────────────────────────────────────────

class TestCircuitBreakerOpenError:
    def test_error_message(self) -> None:
        err = CircuitBreakerOpenError("grabfood", 300)
        assert "grabfood" in str(err)
        assert "300" in str(err)
        assert err.platform == "grabfood"
        assert err.retry_after_seconds == 300
