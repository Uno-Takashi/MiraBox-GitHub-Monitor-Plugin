"""The ports: what the application needs from the outside, as `typing.Protocol`s. Adapters implement them; tests use
in-memory fakes."""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from typing import Protocol

from ..domain.alerts import AlertSummary
from ..domain.budget import Budget
from ..domain.ci import Run
from ..domain.contributions import Day
from ..domain.pulls import PullRequest
from ..domain.releases import ReleaseInfo
from ..domain.repos import Repo, RepoCounts
from ..domain.status import PlatformStatus

TaskRunner = Callable[[Callable[[], None]], None]


@dataclass(frozen=True)
class Viewer:
    login: str
    expires_at: float | None = None  # the token's expiry (seconds since the epoch), if it has one


@dataclass(frozen=True)
class AccountState:
    """What the responses told about the token: its expiry and the budgets left."""

    expires_at: float | None = None
    budgets: tuple[Budget, ...] = field(default_factory=tuple)


class GitHub(Protocol):
    """Read-only access to the user's GitHub account. Every method raises `GitHubError` kinds on failure."""

    def viewer(self, token: str | None = None) -> Viewer: ...
    def repositories(self) -> list[Repo]: ...
    def uses_actions(self, full_name: str) -> bool: ...
    def runs(self, full_name: str, branch: str) -> list[Run]: ...
    def search_counts(self, queries: Mapping[str, str]) -> dict[str, int]: ...
    def pull_requests(self, query: str, first: int = 20) -> list[PullRequest]: ...
    def repository_counts(self) -> dict[str, RepoCounts]: ...
    def alerts(self, names: Sequence[str]) -> dict[str, AlertSummary | None]: ...
    def contributions(self) -> list[list[Day]]: ...
    def release(self, full_name: str, latest: bool) -> ReleaseInfo | None: ...
    def rate_limit(self) -> list[Budget]: ...
    def account_state(self) -> AccountState: ...
    def reset_account(self) -> None: ...  # the token changed: forget what was learnt about the old one


class StatusPage(Protocol):
    def status(self) -> PlatformStatus: ...


class TokenStore(Protocol):
    """Where the token lives. `load` returns (token or None, source: "environment", "keyring", "file" or "")."""

    def load(self) -> tuple[str | None, str]: ...
    def save(self, token: str) -> None: ...
    def clear(self) -> None: ...


class Browser(Protocol):
    def open(self, url: str) -> None: ...


class Clock(Protocol):
    def time(self) -> float: ...  # seconds since the epoch
    def monotonic(self) -> float: ...


class Scheduler(Protocol):
    def set_interval(self, key: str, delay_ms: float, callback: Callable[[], None]) -> None: ...
    def clear_interval(self, key: str) -> None: ...


class Log(Protocol):
    def info(self, message: str) -> None: ...
    def warning(self, message: str) -> None: ...
    def error(self, message: str) -> None: ...


class NullLog:
    def info(self, message: str) -> None: ...
    def warning(self, message: str) -> None: ...
    def error(self, message: str) -> None: ...
