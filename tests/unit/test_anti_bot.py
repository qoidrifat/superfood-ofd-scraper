import asyncio
import time

from superfood.core.anti_bot import ProxyPool, UserAgentPool, jittered_delay


def test_user_agent_pool_returns_a_known_string(tmp_path):
    f = tmp_path / "uas.txt"
    f.write_text("UA1\nUA2\nUA3\n")
    pool = UserAgentPool(f)
    for _ in range(20):
        assert pool.random() in {"UA1", "UA2", "UA3"}


def test_proxy_pool_round_robins():
    from superfood.core.anti_bot import ProxyEndpoint

    pool = ProxyPool([ProxyEndpoint("a"), ProxyEndpoint("b")])
    assert pool.next().url == "a"
    assert pool.next().url == "b"
    assert pool.next().url == "a"


def test_jittered_delay_within_bounds(monkeypatch):
    """jittered_delay() should sleep for a value drawn from
    [min_delay_ms, max_delay_ms]."""
    # Patch the symbol that anti_bot.py imported at module load time, not
    # the one in the config module.
    from superfood.core import anti_bot
    from superfood.utils import config

    s = config.Settings(min_delay_ms=10, max_delay_ms=20)
    monkeypatch.setattr(anti_bot, "get_settings", lambda: s)

    start = time.perf_counter()
    asyncio.run(jittered_delay())
    elapsed_ms = (time.perf_counter() - start) * 1000
    # Generous upper bound to keep this stable on slow CI runners.
    assert 9 <= elapsed_ms <= 500
