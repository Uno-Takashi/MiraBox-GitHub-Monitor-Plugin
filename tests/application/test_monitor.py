"""The shared pollers: one per data key, at the fastest interval asked for, stopped when nobody follows them."""

import pytest

from github_monitor.application import monitor
from github_monitor.application.monitor import Feed, PollerRegistry
from github_monitor.domain.errors import NoAccess, NotConfigured, Offline, RateLimited, RequestRefused, TokenRejected

from .fakes import Deferred, FakeClock, FakeScheduler, RecordingLog, run_now


class Source:
    def __init__(self, *results):
        self.results = list(results)
        self.calls = 0

    def __call__(self):
        self.calls += 1
        r = self.results.pop(0) if len(self.results) > 1 else self.results[0]
        if isinstance(r, Exception):
            raise r
        return r


def step(registry, clock, seconds):
    """Let `seconds` pass one tick (one second) at a time, as the plugin's timer does."""
    for _ in range(int(seconds)):
        clock.advance(1)
        registry.tick()


def make(clock=None, runner=run_now, factor=1.0, log=None):
    clock = clock or FakeClock()
    registry = PollerRegistry(clock, runner, log or RecordingLog(), budget_factor=lambda: factor)
    return registry, clock


def test_first_subscriber_reads_at_once_and_shares_the_poller():
    registry, clock = make()
    src = Source(1)
    seen_a, seen_b = [], []
    a = registry.subscribe("runs:me/x", src, 30, seen_a.append)
    registry.tick()
    b = registry.subscribe("runs:me/x", src, 10, seen_b.append)
    assert src.calls == 1 and a.feed().status == monitor.OK and a.feed().value == 1
    assert b.feed().value == 1  # the second subscriber gets the current feed at once
    assert registry.poller_for("runs:me/x").interval == 10
    step(registry, clock, 9)
    assert src.calls == 1
    step(registry, clock, 1)
    assert src.calls == 2 and len(seen_a) == 2 and len(seen_b) == 1  # b followed from the second read


def test_feed_starts_loading_and_has_the_wall_time():
    registry, clock = make(runner=Deferred())
    sub = registry.subscribe("k", Source(5), 30, lambda f: None)
    assert sub.feed() == Feed()
    registry.tick()
    registry._runner.run_all()
    assert sub.feed().updated_at == clock.time()


def test_unsubscribing_the_last_stops_polling_and_drops_late_results():
    runner = Deferred()
    registry, clock = make(runner=runner)
    src = Source(1)
    seen = []
    sub = registry.subscribe("k", src, 30, seen.append)
    registry.tick()
    sub.close()
    runner.run_all()  # the read that was running finishes after the close
    assert seen == []
    step(registry, clock, 100)
    assert src.calls == 1 and registry.poller_for("k") is None
    sub.close()  # twice is fine


def test_a_new_period_starts_fresh():
    registry, clock = make()
    sub = registry.subscribe("k", Source(1), 30, lambda f: None)
    registry.tick()
    sub.close()
    sub2 = registry.subscribe("k", Source(2), 30, lambda f: None)
    assert sub2.feed().status == monitor.LOADING
    registry.tick()
    assert sub2.feed().value == 2


@pytest.mark.parametrize(
    ("error", "status"),
    [
        (Offline("down"), monitor.OFFLINE),
        (TokenRejected("401"), monitor.TOKEN),
        (NotConfigured(), monitor.SETUP),
        (NoAccess("404"), monitor.NO_ACCESS),
        (RequestRefused("x"), monitor.REFUSED),
        (ValueError("bad json"), monitor.OFFLINE),
    ],
)
def test_errors_keep_the_last_value(error, status):
    registry, clock = make()
    src = Source(7, error)
    sub = registry.subscribe("k", src, 30, lambda f: None)
    registry.tick()
    step(registry, clock, 30)
    feed = sub.feed()
    assert feed.status == status and feed.value == 7 and feed.error


def test_offline_backs_off_and_recovers():
    registry, clock = make()
    src = Source(Offline("a"), Offline("b"), Offline("c"), 3)
    sub = registry.subscribe("k", src, 10, lambda f: None)
    registry.tick()
    assert src.calls == 1
    step(registry, clock, 29)
    assert src.calls == 1
    step(registry, clock, 1)
    assert src.calls == 2  # 30 s after the first failure
    step(registry, clock, 59)
    assert src.calls == 2
    step(registry, clock, 1)
    assert src.calls == 3  # 60 s after the second
    step(registry, clock, 120)
    assert src.calls == 4 and sub.feed().status == monitor.OK
    step(registry, clock, 10)
    assert src.calls == 5  # back to the normal interval


def test_back_off_is_capped():
    registry, clock = make()
    src = Source(Offline("x"))
    registry.subscribe("k", src, 10, lambda f: None)
    registry.tick()
    step(registry, clock, 30 + 60 + 120 + 240 + 480)
    assert src.calls == 6
    step(registry, clock, monitor.MAX_BACKOFF - 1)
    assert src.calls == 6
    step(registry, clock, 1)
    assert src.calls == 7  # capped at MAX_BACKOFF


def test_rate_limit_waits_for_the_reset():
    registry, clock = make()
    src = Source(RateLimited("403", reset_at=clock.time() + 600), 1)
    sub = registry.subscribe("k", src, 10, lambda f: None)
    registry.tick()
    assert sub.feed().status == monitor.RATE_LIMITED and sub.feed().reset_at == clock.time() + 600
    step(registry, clock, 599)
    assert src.calls == 1
    step(registry, clock, 1)
    assert src.calls == 2 and sub.feed().status == monitor.OK and sub.feed().reset_at is None


def test_rate_limit_without_a_reset_waits_a_minute():
    registry, clock = make()
    src = Source(RateLimited("429"), 1)
    registry.subscribe("k", src, 10, lambda f: None)
    registry.tick()
    step(registry, clock, 59)
    assert src.calls == 1
    step(registry, clock, 1)
    assert src.calls == 2


@pytest.mark.parametrize("error", [TokenRejected("401"), RequestRefused("x")])
def test_token_problems_stop_until_the_token_changes(error):
    registry, clock = make()
    src = Source(error, 1)
    sub = registry.subscribe("k", src, 10, lambda f: None)
    registry.tick()
    step(registry, clock, 10_000)
    assert src.calls == 1
    registry.token_changed()
    registry.tick()
    assert src.calls == 2 and sub.feed().status == monitor.OK


def test_no_access_retries_slowly():
    registry, clock = make()
    src = Source(NoAccess("404"))
    registry.subscribe("k", src, 10, lambda f: None)
    registry.tick()
    step(registry, clock, monitor.NO_ACCESS_RETRY - 1)
    assert src.calls == 1
    step(registry, clock, 1)
    assert src.calls == 2


def test_low_budget_slows_down():
    registry, clock = make(factor=3)
    src = Source(1)
    registry.subscribe("k", src, 10, lambda f: None)
    registry.tick()
    step(registry, clock, 29)
    assert src.calls == 1
    step(registry, clock, 1)
    assert src.calls == 2


def test_the_interval_can_follow_the_value():
    registry, clock = make()
    src = Source("running", "done")
    registry.subscribe("k", src, 30, lambda f: None, adapt=lambda value, base: 10 if value == "running" else base)
    registry.tick()
    step(registry, clock, 10)
    assert src.calls == 2
    step(registry, clock, 10)
    assert src.calls == 2


def test_waking_from_sleep_reads_at_once():
    registry, clock = make()
    src = Source(1)
    registry.subscribe("k", src, 1800, lambda f: None)
    registry.tick()
    step(registry, clock, 1)
    clock.wall += 3600  # the computer slept: the wall clock jumped, the tick thread did not run
    registry.tick()
    assert src.calls == 2


def test_refresh_all_and_an_unknown_key():
    registry, clock = make()
    src = Source(1)
    registry.subscribe("k", src, 600, lambda f: None)
    registry.tick()
    registry.refresh_all()
    registry.tick()
    assert src.calls == 2
    assert registry.poller_for("nope") is None


def test_a_raising_subscriber_is_logged_and_the_others_still_get_the_feed():
    log = RecordingLog()
    registry, clock = make(log=log)
    seen = []

    def bad(feed):
        raise RuntimeError("boom")

    registry.subscribe("k", Source(1), 30, bad)
    registry.subscribe("k", Source(1), 30, seen.append)
    registry.tick()
    assert len(seen) == 1 and any("boom" in m for _, m in log.lines)


def test_errors_are_logged_once_per_message_without_the_key():
    log = RecordingLog()
    registry, clock = make(log=log)
    registry.subscribe("runs:me/secret-repo:main", Source(Offline("down")), 10, lambda f: None)
    registry.tick()
    step(registry, clock, 30 + 60)
    messages = [m for _, m in log.lines]
    assert len([m for m in messages if "down" in m]) == 1
    assert not any("secret-repo" in m for m in messages)
    assert any(m.startswith("runs#") for m in messages)


def test_start_registers_the_tick_with_the_scheduler():
    registry, clock = make()
    scheduler = FakeScheduler()
    registry.start(scheduler)
    src = Source(1)
    registry.subscribe("k", src, 30, lambda f: None)
    scheduler.fire()
    assert src.calls == 1
    registry.stop(scheduler)
    assert scheduler.intervals == {}


def test_unexpected_errors_log_only_their_type():
    """Review #6: an unexpected exception's text may carry a header value; only its type is logged and shown."""
    log = RecordingLog()
    registry, clock = make(log=log)
    sub = registry.subscribe("k", Source(UnicodeEncodeError("latin-1", "Bearer github_pat_SECRET", 7, 8, "x")), 10,
                             lambda f: None)  # fmt: skip
    registry.tick()
    assert sub.feed().status == monitor.OFFLINE and sub.feed().error == "UnicodeEncodeError"
    assert all("SECRET" not in m and "Bearer" not in m for _, m in log.lines)


def test_a_reset_in_the_past_or_hours_away_is_clamped():
    """Re-review #2: a skewed clock never makes a poller retry every second or wait for hours."""
    registry, clock = make()
    src = Source(RateLimited("x", reset_at=clock.time() - 500), 1)
    registry.subscribe("k", src, 10, lambda f: None)
    registry.tick()
    step(registry, clock, monitor.RATE_LIMIT_WAIT - 1)
    assert src.calls == 1
    step(registry, clock, 1)
    assert src.calls == 2
    registry2, clock2 = make()
    src2 = Source(RateLimited("x", reset_at=clock2.time() + 10 * 3600), 1)
    registry2.subscribe("k", src2, 10, lambda f: None)
    registry2.tick()
    step(registry2, clock2, monitor.MAX_RATE_LIMIT_WAIT)
    assert src2.calls == 2


def test_set_up_pollers_look_for_a_token_every_minute():
    """Re-review #5: a token that appears later (credentials.env written while Stream Dock runs) is found."""
    registry, clock = make()
    src = Source(NotConfigured(), 1)
    sub = registry.subscribe("k", src, 10, lambda f: None)
    registry.tick()
    step(registry, clock, monitor.SETUP_RETRY - 1)
    assert src.calls == 1
    step(registry, clock, 1)
    assert src.calls == 2 and sub.feed().status == monitor.OK


def test_a_read_in_flight_when_the_token_changes_is_dropped():
    """Third review #1: the old token's 401 that arrives after token_changed() must not leave the key on TOKEN."""
    runner = Deferred()
    registry, clock = make(runner=runner)
    src = Source(TokenRejected("401"), 7)
    sub = registry.subscribe("k", src, 30, lambda f: None)
    registry.tick()  # the read with the old token starts...
    registry.token_changed()  # ...the user connects a new token...
    runner.run_all()  # ...and the old read's 401 arrives
    assert sub.feed().status == monitor.LOADING
    registry.tick()  # the next tick reads again, with the new token
    runner.run_all()
    assert sub.feed().status == monitor.OK and sub.feed().value == 7
