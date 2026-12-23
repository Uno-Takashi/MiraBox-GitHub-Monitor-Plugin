"""The shared pollers (constitution, principle VI): one `Poller` per data key, whatever the number of keys and knobs
showing it.

A poller reads while at least one control follows it, at the fastest interval any of them asked for (multiplied by
the budget factor when an hourly budget runs low), and hands every new `Feed` to its subscribers. It stops when the
last one leaves; a read that was running then is dropped. Failures keep the last value:

- offline (network, timeout, 5xx, anything unexpected): retry after 30 s, doubling to MAX_BACKOFF;
- rate-limited: no read before the reset GitHub announced (a minute when it did not or when it is already past by
  this computer's clock; at most an hour);
- no token: look again every SETUP_RETRY seconds (no network: the fetch stops before any request), so a token that
  appears later (a credentials.env written while Stream Dock runs) is found;
- token rejected or a refused request: no read until `token_changed()`;
- no access: retry every NO_ACCESS_RETRY seconds.

The registry's `tick()` (every second, from the plugin's timer) starts the reads that are due on the task runner;
reads never run on the WebSocket thread. A wall-clock jump of more than a minute between ticks means the computer
slept: every poller reads at once (spec FR-015). Logs name a poller by its kind and a number, never by repository
(constitution, principle III).
"""

from __future__ import annotations

import math
import threading
from collections.abc import Callable
from dataclasses import dataclass, replace
from typing import Any

from ..domain.errors import GitHubError, NoAccess, NotConfigured, RateLimited, RequestRefused, TokenRejected
from .ports import Clock, Log, NullLog, Scheduler, TaskRunner

LOADING = "loading"
OK = "ok"
SETUP = NotConfigured.kind
TOKEN = TokenRejected.kind
RATE_LIMITED = RateLimited.kind
OFFLINE = "offline"
NO_ACCESS = NoAccess.kind
REFUSED = RequestRefused.kind

FIRST_BACKOFF = 30.0
MAX_BACKOFF = 900.0
NO_ACCESS_RETRY = 600.0
RATE_LIMIT_WAIT = 60.0
MAX_RATE_LIMIT_WAIT = 3600.0
SETUP_RETRY = 60.0
SLEEP_JUMP = 60.0  # seconds the wall clock may run ahead of the ticks before it counts as a wake from sleep
TICK_KEY = "github-monitor:tick"


@dataclass(frozen=True)
class Feed:
    status: str = LOADING
    value: Any = None  # the last good value
    error: str = ""
    reset_at: float | None = None  # rate-limited: when the budget resets (seconds since the epoch)
    updated_at: float | None = None  # when the last good value was read (seconds since the epoch)


Callback = Callable[[Feed], None]
Adapt = Callable[[Any, float], float]  # (value, base interval) -> the interval until the next read


def start_thread(job: Callable[[], None]) -> None:
    """The default task runner: a daemon thread per read."""
    threading.Thread(target=job, daemon=True).start()


class Poller:
    def __init__(self, name: str, fetch: Callable[[], Any], registry: PollerRegistry, adapt: Adapt | None = None):
        self.name = name
        self._fetch = fetch
        self._registry = registry
        self._adapt = adapt
        self._lock = threading.Lock()
        self._subscribers: dict[int, tuple[Callback, float]] = {}
        self._feed = Feed()
        self._due: float = 0.0  # monotonic time of the next read (math.inf: wait for token_changed)
        self._busy = False
        self._generation = 0
        self._failures = 0
        self._last_read: float | None = None
        self._last_logged = ""

    @property
    def interval(self) -> float | None:
        with self._lock:
            return min((i for _, i in self._subscribers.values()), default=None)

    def feed(self) -> Feed:
        with self._lock:
            return self._feed

    def add(self, sub_id: int, callback: Callback, interval: float) -> None:
        with self._lock:
            if not self._subscribers:
                self._generation += 1
                self._feed = Feed()
                self._due = self._registry.clock.monotonic()
                self._last_read = None
                self._failures = 0
            elif self._last_read is not None and self._feed.status == OK:
                self._due = min(self._due, self._last_read + interval)  # a faster follower moves the next read up
            self._subscribers[sub_id] = (callback, interval)

    def remove(self, sub_id: int) -> bool:
        """Forget a subscriber; True when none is left."""
        with self._lock:
            self._subscribers.pop(sub_id, None)
            if not self._subscribers:
                self._generation += 1
                self._busy = False
            return not self._subscribers

    def refresh(self) -> None:
        """Read again at the next tick; a read still running (for example with the old token) is dropped."""
        with self._lock:
            self._generation += 1
            self._busy = False
            self._due = self._registry.clock.monotonic()
            self._failures = 0

    def tick(self) -> None:
        with self._lock:
            if not self._subscribers or self._busy or self._registry.clock.monotonic() < self._due:
                return
            self._busy = True
            generation = self._generation
        self._registry.run(lambda: self._read(generation))

    def _read(self, generation: int) -> None:
        clock = self._registry.clock
        try:
            value = self._fetch()
        except Exception as e:  # noqa: BLE001 - every failure keeps the last value
            update, delay = self._failed(e)
        else:
            update, delay = (lambda old: Feed(OK, value, updated_at=clock.time())), None
            self._failures = 0
        with self._lock:
            if generation != self._generation:
                return  # nobody follows this period any more
            self._busy = False
            self._feed = update(self._feed)
            base = min((i for _, i in self._subscribers.values()), default=60.0)
            if delay is None:
                delay = self._adapt(value, base) if self._adapt else base
                delay *= self._registry.budget_factor()
            self._last_read = clock.monotonic()
            self._due = self._last_read + delay
            feed = self._feed
            callbacks = [cb for cb, _ in self._subscribers.values()]
        for cb in callbacks:
            try:
                cb(feed)
            except Exception as e:  # noqa: BLE001 - one bad subscriber must not stop the others
                self._registry.log.error(f"{self.name}: a subscriber failed: {e!r}")

    def _failed(self, e: Exception) -> tuple[Callable[[Feed], Feed], float]:
        clock = self._registry.clock
        # Only our own errors carry a message (written without paths or tokens); anything unexpected is named by
        # its type, since its text may hold a header value.
        message = (str(e) or e.caption) if isinstance(e, GitHubError) else type(e).__name__
        kind = e.kind if isinstance(e, GitHubError) else OFFLINE
        if kind not in (SETUP, TOKEN, RATE_LIMITED, NO_ACCESS, REFUSED):
            kind = OFFLINE
        reset_at = e.reset_at if isinstance(e, RateLimited) else None
        if kind in (TOKEN, REFUSED):
            delay = math.inf
        elif kind == SETUP:
            delay = SETUP_RETRY
        elif kind == RATE_LIMITED:
            wait = (reset_at - clock.time()) if reset_at else 0.0
            delay = min(wait, MAX_RATE_LIMIT_WAIT) if wait > 0 else RATE_LIMIT_WAIT
        elif kind == NO_ACCESS:
            delay = NO_ACCESS_RETRY
        else:
            self._failures += 1
            delay = min(FIRST_BACKOFF * 2 ** (self._failures - 1), MAX_BACKOFF)
        if message != self._last_logged and kind != SETUP:
            log = self._registry.log.error if kind == REFUSED else self._registry.log.warning
            log(f"{self.name}: {kind}: {message}")
            self._last_logged = message
        return (lambda old: replace(old, status=kind, error=message, reset_at=reset_at)), delay


class Subscription:
    def __init__(self, registry: PollerRegistry, key: str, sub_id: int):
        self._registry = registry
        self.key = key
        self._id = sub_id
        self._closed = False

    def feed(self) -> Feed:
        poller = self._registry.poller_for(self.key)
        return poller.feed() if poller is not None and not self._closed else Feed()

    def close(self) -> None:
        if not self._closed:
            self._closed = True
            self._registry._leave(self.key, self._id)


class PollerRegistry:
    def __init__(
        self,
        clock: Clock,
        run_in_background: TaskRunner = start_thread,
        log: Log | None = None,
        budget_factor: Callable[[], float] = lambda: 1.0,
    ):
        self.clock = clock
        self._runner = run_in_background
        self.log = log or NullLog()
        self.budget_factor = budget_factor
        self._lock = threading.Lock()
        self._pollers: dict[str, Poller] = {}
        self._numbers: dict[str, int] = {}
        self._next_id = 0
        self._last_wall: float | None = None

    def run(self, job: Callable[[], None]) -> None:
        self._runner(job)

    def _name(self, key: str) -> str:
        kind = key.partition(":")[0]
        self._numbers[kind] = self._numbers.get(kind, 0) + 1
        return f"{kind}#{self._numbers[kind]}"

    def subscribe(
        self, key: str, fetch: Callable[[], Any], interval: float, callback: Callback, adapt: Adapt | None = None
    ) -> Subscription:
        """Follow the data `key`, read by `fetch` at least every `interval` seconds; `callback` gets every new feed
        (on a reader's thread)."""
        with self._lock:
            poller = self._pollers.get(key)
            if poller is None:
                poller = self._pollers[key] = Poller(self._name(key), fetch, self, adapt)
            self._next_id += 1
            sub_id = self._next_id
        poller.add(sub_id, callback, interval)
        return Subscription(self, key, sub_id)

    def _leave(self, key: str, sub_id: int) -> None:
        with self._lock:
            poller = self._pollers.get(key)
            if poller is not None and poller.remove(sub_id):
                del self._pollers[key]

    def poller_for(self, key: str) -> Poller | None:
        with self._lock:
            return self._pollers.get(key)

    def _all(self) -> list[Poller]:
        with self._lock:
            return list(self._pollers.values())

    def tick(self) -> None:
        wall = self.clock.time()
        if self._last_wall is not None and wall - self._last_wall > SLEEP_JUMP:
            self.refresh_all()  # woke from sleep
        self._last_wall = wall
        for poller in self._all():
            poller.tick()

    def refresh_all(self) -> None:
        for poller in self._all():
            poller.refresh()

    def token_changed(self) -> None:
        """A token was connected or removed: read everything again (stopped pollers included)."""
        self.refresh_all()

    def start(self, scheduler: Scheduler) -> None:
        scheduler.set_interval(TICK_KEY, 1000, self.tick)

    def stop(self, scheduler: Scheduler) -> None:
        scheduler.clear_interval(TICK_KEY)
