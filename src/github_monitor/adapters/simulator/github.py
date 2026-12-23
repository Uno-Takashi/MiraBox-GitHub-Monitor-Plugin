"""A simulated GitHub with invented data (no real account): for the fake Stream Dock runs, the frozen binary's smoke
test, the README screenshots and the development container. GITHUB_MONITOR_SIMULATOR picks the scenario:

- "1" or "normal": a working token and repositories in every CI state;
- "setup": no token (every control asks to set one up);
- "offline", "ratelimit", "token": every read fails that way.
"""

from __future__ import annotations

import time
from collections.abc import Callable, Mapping, Sequence
from datetime import UTC, datetime, timedelta

from ...application.ports import AccountState, Viewer
from ...domain import alerts as alerts_domain
from ...domain import ci
from ...domain.budget import Budget
from ...domain.ci import Run
from ...domain.contributions import Day
from ...domain.errors import NoAccess, Offline, RateLimited, TokenRejected
from ...domain.pulls import PullRequest
from ...domain.releases import Asset, ReleaseInfo
from ...domain.repos import Repo, RepoCounts
from ...domain.status import PlatformStatus

SCENARIOS = ("normal", "setup", "offline", "ratelimit", "token")
LOGIN = "octo-dev"


def scenario(value: str | None) -> str | None:
    """The scenario named by GITHUB_MONITOR_SIMULATOR, or None (the real GitHub)."""
    v = (value or "").strip().lower()
    if v in ("", "0", "off", "false", "no"):
        return None
    if v in ("1", "on", "true", "yes"):
        return "normal"
    if v not in SCENARIOS:
        raise ValueError(f"GITHUB_MONITOR_SIMULATOR: unknown scenario {value!r} (use {', '.join(SCENARIOS)})")
    return v


def _repo(name, private=False, archived=False, actions=True, pushed="2026-12-20T09:00:00Z"):
    return Repo(f"{LOGIN}/{name}", private, archived, "main", pushed, f"https://github.com/{LOGIN}/{name}", actions)


REPOS = [
    _repo("my-plugin", pushed="2026-12-22T09:00:00Z"),
    _repo("web-app", private=True, pushed="2026-12-21T09:00:00Z"),
    _repo("cli-tool", pushed="2026-12-20T09:00:00Z"),
    _repo("dotfiles", pushed="2026-12-19T09:00:00Z"),
    _repo("notes", actions=False, pushed="2026-12-18T09:00:00Z"),
    _repo("old-site", archived=True, pushed="2025-01-01T09:00:00Z"),
]
CI = {"my-plugin": ("success", "completed"), "web-app": ("failure", "completed"), "cli-tool": (None, "in_progress"),
      "dotfiles": ("success", "completed")}  # fmt: skip


class SimulatedGitHub:
    def __init__(self, name: str = "normal", clock: Callable[[], float] = time.time):
        self.scenario = name
        self._clock = clock

    def _check(self) -> None:
        if self.scenario == "offline":
            raise Offline("simulated: offline")
        if self.scenario == "ratelimit":
            raise RateLimited("simulated: rate limited", self._clock() + 600)
        if self.scenario == "token":
            raise TokenRejected("simulated: token revoked")

    def account_state(self) -> AccountState:
        now = self._clock()
        return AccountState(
            now + 9.5 * 86400, (Budget("core", 5000, 3200, now + 1800), Budget("graphql", 5000, 4600, now + 1800))
        )

    def reset_account(self) -> None:
        pass

    def viewer(self, token: str | None = None) -> Viewer:
        self._check()
        return Viewer(LOGIN, self.account_state().expires_at)

    def repositories(self) -> list[Repo]:
        self._check()
        return [Repo(r.full_name, r.private, r.archived, r.default_branch, r.pushed_at, r.html_url) for r in REPOS]

    def uses_actions(self, full_name: str) -> bool:
        self._check()
        return any(r.full_name == full_name and r.uses_actions for r in REPOS)

    def runs(self, full_name: str, branch: str) -> list[Run]:
        self._check()
        name = full_name.partition("/")[2]
        if name not in CI:
            if not any(r.full_name == full_name for r in REPOS):
                raise NoAccess("simulated: no such repository")
            return []
        conclusion, status = CI[name]
        now = self._clock()
        stamp = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(now - 300))
        url = f"https://github.com/{full_name}/actions/runs/1001"
        helper = Run(1002, "abc123", "completed", "skipped", url.replace("1001", "1002"),
                     ".github/workflows/comment.yml", stamp, stamp)  # fmt: skip
        return [helper, Run(1001, "abc123", status, conclusion, url, ".github/workflows/test.yml", stamp, stamp)]

    def search_counts(self, queries: Mapping[str, str]) -> dict[str, int]:
        self._check()
        values = {"review-requested": 3, "author:@me": 5, "dependabot": 2, "user:": 9, "assignee": 1, "repo:": 4}
        return {k: next((v for word, v in values.items() if word in q), 0) for k, q in queries.items()}

    def pull_requests(self, query: str, first: int = 20) -> list[PullRequest]:
        self._check()
        prs = [
            PullRequest(128, f"{LOGIN}/my-plugin", False, "Coalesce fast knob turns", f"https://github.com/{LOGIN}/my-plugin/pull/128",
                        False, "REVIEW_REQUIRED", ci.PASS),
            PullRequest(42, f"{LOGIN}/web-app", True, "Private change", f"https://github.com/{LOGIN}/web-app/pull/42",
                        False, "CHANGES_REQUESTED", ci.FAIL),
            PullRequest(133, f"{LOGIN}/cli-tool", False, "Add a flag", f"https://github.com/{LOGIN}/cli-tool/pull/133",
                        True, "", ci.RUNNING),
        ]  # fmt: skip
        return prs[:first]

    def repository_counts(self) -> dict[str, RepoCounts]:
        self._check()
        return {
            f"{LOGIN}/my-plugin": RepoCounts(3, 1, 2),
            f"{LOGIN}/web-app": RepoCounts(1, 0, 0),
            f"{LOGIN}/cli-tool": RepoCounts(2, 4, None),
            f"{LOGIN}/dotfiles": RepoCounts(0, 0, 0),
        }

    def alerts(self, names: Sequence[str]) -> dict[str, alerts_domain.AlertSummary | None]:
        self._check()
        table = {f"{LOGIN}/my-plugin": ["HIGH", "CRITICAL", "MODERATE"], f"{LOGIN}/cli-tool": None}
        found: dict[str, alerts_domain.AlertSummary | None] = {}
        for n in names:
            found[n] = None if n in table and table[n] is None else alerts_domain.summary(table.get(n) or [])
        return found

    def contributions(self) -> list[list[Day]]:
        self._check()
        today = datetime.fromtimestamp(self._clock(), tz=UTC).date()
        sunday = today - timedelta(days=(today.weekday() + 1) % 7)  # the current week starts on Sunday
        weeks = []
        for w in range(53):
            start = sunday - timedelta(weeks=52 - w)
            days = []
            for d in range(7):
                date = start + timedelta(days=d)
                if date > today:
                    break
                n = (w * 7 + d) * 37 % 11
                count = 0 if n < 3 else n - 2
                days.append(Day(date.isoformat(), count, min(4, (count + 1) // 2), d))
            weeks.append(days)
        return weeks

    def release(self, full_name: str, latest: bool) -> ReleaseInfo | None:
        self._check()
        if not full_name.endswith("/my-plugin"):
            return None
        assets = (Asset("my-plugin.sdPlugin.zip", 1180), Asset("SHA256SUMS.txt", 240))
        if not latest:
            assets += (Asset("my-plugin-0.1.sdPlugin.zip", 64),)
        return ReleaseInfo(f"https://github.com/{full_name}/releases", assets)

    def rate_limit(self) -> list[Budget]:
        self._check()
        return list(self.account_state().budgets)

    def status(self) -> PlatformStatus:
        if self.scenario == "offline":
            raise Offline("simulated: offline")
        return PlatformStatus("minor", "Minor Service Outage", "Actions")
