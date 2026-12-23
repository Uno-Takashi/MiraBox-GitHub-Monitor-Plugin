"""An in-memory GitHub port for application and action tests (no HTTP at all)."""

from __future__ import annotations

from dataclasses import dataclass, field

from github_monitor.application.ports import AccountState, Viewer
from github_monitor.domain.budget import Budget
from github_monitor.domain.ci import Run
from github_monitor.domain.errors import GitHubError
from github_monitor.domain.repos import Repo, RepoCounts
from github_monitor.domain.status import PlatformStatus


def run(sha="a", status="completed", conclusion="success", n=1, repo="me/a"):
    return Run(n, sha, status, conclusion, f"https://github.com/{repo}/actions/runs/{n}", ".github/workflows/test.yml",
               "2026-12-22T09:00:00Z", "2026-12-22T09:55:00Z")  # fmt: skip


def repo(name, private=False, archived=False, pushed="2026-12-20T00:00:00Z", branch="main"):
    return Repo(f"me/{name}", private, archived, branch, pushed, f"https://github.com/me/{name}")


@dataclass
class FakeGitHubPort:
    repos: list = field(default_factory=lambda: [repo("a", pushed="2026-12-21T00:00:00Z"), repo("b", private=True),
                                                  repo("c", archived=True), repo("d")])  # fmt: skip
    actions: dict = field(default_factory=lambda: {"me/a": True, "me/b": True, "me/d": False})
    run_table: dict = field(default_factory=dict)
    counts_value: int = 3
    prs: list = field(default_factory=list)
    repo_counts: dict = field(default_factory=lambda: {"me/a": RepoCounts(3, 1, 2), "me/b": RepoCounts(0, 0, None)})
    alert_table: dict = field(default_factory=dict)
    weeks: list = field(default_factory=list)
    release_info: object = None
    platform: PlatformStatus = PlatformStatus("none", "All Systems Operational")
    expires_at: float | None = None
    budgets: tuple = (Budget("core", 5000, 4000, 0.0),)
    fail: GitHubError | None = None
    calls: list = field(default_factory=list)

    def _call(self, name, *args):
        self.calls.append((name, *args))
        if self.fail is not None:
            raise self.fail

    def account_state(self):
        return AccountState(self.expires_at, self.budgets)

    def reset_account(self):
        self.calls.append(("reset_account",))

    def viewer(self, token=None):
        self._call("viewer", token)
        return Viewer("me", self.expires_at)

    def repositories(self):
        self._call("repositories")
        return list(self.repos)

    def uses_actions(self, full_name):
        self._call("uses_actions", full_name)
        return self.actions.get(full_name, False)

    def runs(self, full_name, branch):
        self._call("runs", full_name, branch)
        return list(self.run_table.get(full_name, []))

    def search_counts(self, queries):
        self._call("search_counts", dict(queries))
        return {k: self.counts_value for k in queries}

    def pull_requests(self, query, first=20):
        self._call("pull_requests", query)
        return list(self.prs)

    def repository_counts(self):
        self._call("repository_counts")
        return dict(self.repo_counts)

    def alerts(self, names):
        self._call("alerts", list(names))
        return {n: self.alert_table.get(n) for n in names}

    def contributions(self):
        self._call("contributions")
        return self.weeks

    def release(self, full_name, latest):
        self._call("release", full_name, latest)
        return self.release_info

    def rate_limit(self):
        self._call("rate_limit")
        return list(self.budgets)

    def status(self):
        self._call("status")
        return self.platform
