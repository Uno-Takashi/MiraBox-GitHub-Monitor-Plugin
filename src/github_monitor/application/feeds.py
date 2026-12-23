"""The data keys (specs/001-github-monitor/plan.md, "Integration details"): what each poller reads and how often.

Every fetch that needs GitHub raises `NotConfigured` without a token, so nothing is sent; the platform status needs
no token. The repository list (with "uses GitHub Actions") is cached for REPO_CACHE_TTL seconds and shared by the
automatic set, the default branches and the property inspector's lists.
"""

from __future__ import annotations

import threading
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field

from ..domain import ci, counts
from ..domain.budget import Budget
from ..domain.ci import CiSummary
from ..domain.errors import NotConfigured
from ..domain.repos import Repo, automatic_set
from .monitor import Callback, PollerRegistry, Subscription
from .ports import AccountState, Clock, GitHub, StatusPage

INTERVAL = {
    "runs": 30.0,
    "runs-active": 10.0,
    "overview": 300.0,
    "overview-active": 60.0,
    "repo-counts": 300.0,
    "counts": 120.0,
    "queue": 120.0,
    "contributions": 900.0,
    "alerts": 1800.0,
    "releases": 1800.0,
    "status": 120.0,
    "budget": 60.0,
}
REPO_CACHE_TTL = 1800.0
QUEUE_MODES = {"review": "review", "mine": "mine"}


@dataclass(frozen=True)
class Overview:
    repos: tuple[Repo, ...] = ()  # the automatic set (before the action's own exclusions), newest push first
    ci: Mapping[str, CiSummary] = field(default_factory=dict)


@dataclass(frozen=True)
class BudgetView:
    budgets: tuple[Budget, ...] = ()
    expires_at: float | None = None


class Feeds:
    def __init__(
        self,
        github: GitHub,
        status_page: StatusPage,
        registry: PollerRegistry,
        clock: Clock,
        has_token: Callable[[], bool],
    ):
        self.github = github
        self._status_page = status_page
        self.registry = registry
        self._clock = clock
        self._has_token = has_token
        self._lock = threading.Lock()
        self._refresh_lock = threading.Lock()  # one repository-list read at a time: concurrent readers wait for it
        self._repos: tuple[float, list[Repo]] | None = None
        self._login: str | None = None
        self._generation = 0  # bumped by invalidate(): a read that began with the old token is not kept

    # --- shared reads ---
    def _token(self) -> None:
        if not self._has_token():
            raise NotConfigured()

    def invalidate(self) -> None:
        """Forget what depends on the token (a token was connected or removed), including what the transport learnt
        about the old one (its expiry, budgets and rate-limit blocks)."""
        with self._lock:
            self._generation += 1
            self._repos = None
            self._login = None
        self.github.reset_account()

    def repositories(self) -> list[Repo]:
        """The token's repositories with `uses_actions` filled in (archived ones are not asked about)."""
        self._token()
        cached = self._fresh_repositories()
        if cached is not None:
            return cached
        with self._refresh_lock:
            cached = self._fresh_repositories()  # read meanwhile by the reader this one waited for
            if cached is not None:
                return cached
            return self._read_repositories()

    def _fresh_repositories(self) -> list[Repo] | None:
        with self._lock:
            if self._repos and self._clock.monotonic() - self._repos[0] < REPO_CACHE_TTL:
                return self._repos[1]
        return None

    def _read_repositories(self) -> list[Repo]:
        now = self._clock.monotonic()
        with self._lock:
            generation = self._generation
        repos = [
            r
            if r.archived
            else Repo(
                r.full_name,
                r.private,
                r.archived,
                r.default_branch,
                r.pushed_at,
                r.html_url,
                self.github.uses_actions(r.full_name),
            )  # fmt: skip
            for r in self.github.repositories()
        ]
        with self._lock:
            if generation == self._generation:
                self._repos = (now, repos)
        return repos

    def login(self) -> str:
        self._token()
        with self._lock:
            if self._login:
                return self._login
            generation = self._generation
        login = self.github.viewer().login
        with self._lock:
            if generation == self._generation:
                self._login = login
        return login

    def cached_repositories(self) -> list[Repo] | None:
        """The repository list if it was read, without reading it (for pictures and gestures)."""
        with self._lock:
            return self._repos[1] if self._repos else None

    def cached_login(self) -> str | None:
        with self._lock:
            return self._login

    def remember_login(self, login: str) -> None:
        with self._lock:
            self._login = login or None

    def default_branch(self, repo: str) -> str:
        return next((r.default_branch for r in self.repositories() if r.full_name == repo), "")

    def account_state(self) -> AccountState:
        return self.github.account_state()

    # --- the feeds ---
    def runs(self, repo: str, branch: str, callback: Callback) -> Subscription:
        def fetch():
            self._token()
            return self.github.runs(repo, branch or self.default_branch(repo))

        def adapt(runs, base):
            counted = any(r.status in ci.ACTIVE and ci.belongs(r, repo) for r in runs or ())
            return INTERVAL["runs-active"] if counted else base

        return self.registry.subscribe(f"runs:{repo}:{branch}", fetch, INTERVAL["runs"], callback, adapt)

    def overview(self, callback: Callback) -> Subscription:
        def fetch():
            chosen = automatic_set(self.repositories())
            summaries = {
                r.full_name: ci.summarise(self.github.runs(r.full_name, r.default_branch), repo=r.full_name)
                for r in chosen
            }
            return Overview(tuple(chosen), summaries)

        def adapt(value, base):
            running = any(s.state == ci.RUNNING for s in value.ci.values()) if value else False
            return min(base, INTERVAL["overview-active"]) if running else base

        return self.registry.subscribe("overview", fetch, INTERVAL["overview"], callback, adapt)

    def repo_counts(self, callback: Callback) -> Subscription:
        def fetch():
            self._token()
            return self.github.repository_counts()

        return self.registry.subscribe("repo-counts", fetch, INTERVAL["repo-counts"], callback)

    def counts(self, mode: str, repo: str, callback: Callback) -> Subscription:
        def fetch():
            self._token()
            login = self.login() if counts.needs_login(mode) else ""
            return self.github.search_counts({"c": counts.query(mode, login, repo)})["c"]

        return self.registry.subscribe(f"counts:{mode}:{repo}", fetch, INTERVAL["counts"], callback)

    def queue(self, mode: str, callback: Callback) -> Subscription:
        mode = QUEUE_MODES.get(mode, "review")

        def fetch():
            self._token()
            return self.github.pull_requests(counts.query(mode, ""))

        return self.registry.subscribe(f"queue:{mode}", fetch, INTERVAL["queue"], callback)

    def contributions(self, callback: Callback) -> Subscription:
        def fetch():
            self._token()
            return self.github.contributions()

        return self.registry.subscribe("contributions", fetch, INTERVAL["contributions"], callback)

    def alerts(self, repo: str, callback: Callback) -> Subscription:
        def fetch():
            names = [repo] if repo else [r.full_name for r in automatic_set(self.repositories())]
            self._token()
            return self.github.alerts(names)

        return self.registry.subscribe(f"alerts:{repo or '*'}", fetch, INTERVAL["alerts"], callback)

    def releases(self, repo: str, latest: bool, callback: Callback) -> Subscription:
        def fetch():
            self._token()
            return self.github.release(repo, latest)

        key = f"releases:{repo}:{'latest' if latest else 'all'}"
        return self.registry.subscribe(key, fetch, INTERVAL["releases"], callback)

    def status(self, callback: Callback) -> Subscription:
        return self.registry.subscribe("status", self._status_page.status, INTERVAL["status"], callback)

    def budget(self, callback: Callback) -> Subscription:
        def fetch():
            self._token()
            self.github.rate_limit()
            state = self.github.account_state()
            return BudgetView(state.budgets, state.expires_at)

        return self.registry.subscribe("budget", fetch, INTERVAL["budget"], callback)
