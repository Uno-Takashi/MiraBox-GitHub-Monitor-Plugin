"""In-memory fakes for the application ports."""

from __future__ import annotations

from dataclasses import dataclass, field


class FakeClock:
    def __init__(self, wall: float = 1_800_000_000.0):
        self.wall = wall
        self.mono = 1000.0

    def time(self) -> float:
        return self.wall

    def monotonic(self) -> float:
        return self.mono

    def advance(self, seconds: float) -> None:
        self.wall += seconds
        self.mono += seconds


def run_now(job):
    job()


class Deferred:
    """A task runner that keeps jobs until `run_all()` (to test reads still running)."""

    def __init__(self):
        self.jobs = []

    def __call__(self, job):
        self.jobs.append(job)

    def run_all(self):
        jobs, self.jobs = self.jobs, []
        for job in jobs:
            job()


@dataclass
class RecordingLog:
    lines: list[tuple[str, str]] = field(default_factory=list)

    def info(self, message: str) -> None:
        self.lines.append(("info", message))

    def warning(self, message: str) -> None:
        self.lines.append(("warning", message))

    def error(self, message: str) -> None:
        self.lines.append(("error", message))


class MemoryStore:
    def __init__(self, token: str | None = None, source: str = "keyring"):
        self.token = token
        self.source = source if token else ""
        self.saved: list[str] = []

    def load(self):
        return self.token, (self.source if self.token else "")

    def save(self, token: str) -> None:
        self.saved.append(token)
        self.token, self.source = token, "keyring"

    def clear(self) -> None:
        self.token, self.source = None, ""


class FakeScheduler:
    def __init__(self):
        self.intervals = {}

    def set_interval(self, key, delay_ms, callback):
        self.intervals[key] = (delay_ms, callback)

    def clear_interval(self, key):
        self.intervals.pop(key, None)

    def fire(self):
        for _, callback in list(self.intervals.values()):
            callback()
