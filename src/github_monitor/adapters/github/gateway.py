"""The GitHub port over the transport: REST and GraphQL reads, parsed into domain readings.

Field names follow GitHub's REST reference (2022-11-28) and GraphQL schema, as probed on 2026-12-22 (research.md).
Malformed entries are skipped rather than failing a whole read. A GraphQL field the token may not read (Dependabot
alerts) comes back as an error with partial data: the readable part is used, the rest is None ("n/a").
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

from ...application.ports import AccountState, Viewer
from ...domain import alerts as alerts_domain
from ...domain import pulls
from ...domain.alerts import AlertSummary
from ...domain.budget import Budget, parse_expiration
from ...domain.ci import Run
from ...domain.contributions import Day
from ...domain.errors import NoAccess
from ...domain.pulls import PullRequest
from ...domain.releases import Asset, ReleaseInfo
from ...domain.repos import Repo, RepoCounts, valid_name
from . import queries
from .transport import Transport

MAX_PAGES = 10
RUNS_PER_PAGE = 50  # room for the branch's own runs when pull request runs of the same branch name are listed too
ALERT_CHUNK = 20
_LEVELS = {"NONE": 0, "FIRST_QUARTILE": 1, "SECOND_QUARTILE": 2, "THIRD_QUARTILE": 3, "FOURTH_QUARTILE": 4}


def _path(full_name: str, rest: str) -> str:
    if not valid_name(full_name):
        raise NoAccess("not a repository name")
    return f"/repos/{full_name}{rest}"


def _str(value: Any) -> str:
    return value if isinstance(value, str) else ""


def _int(value: Any) -> int:
    return value if isinstance(value, int) and not isinstance(value, bool) else 0


def _severities(node: dict) -> list[str]:
    return [
        _str((a.get("securityVulnerability") or {}).get("severity"))
        for a in node.get("nodes") or []
        if isinstance(a, dict)
    ]


class GitHubGateway:
    def __init__(self, transport: Transport):
        self._t = transport

    def account_state(self) -> AccountState:
        return self._t.account_state()

    def reset_account(self) -> None:
        self._t.reset_account()

    def viewer(self, token: str | None = None) -> Viewer:
        if token is not None:  # a candidate: its own expiry, without touching the stored token's state
            data, headers = self._t.get_json_with_headers("/user", token=token)
            lowered = {k.lower(): v for k, v in headers.items()}
            expires = parse_expiration(lowered.get("github-authentication-token-expiration"))
            return Viewer(_str((data or {}).get("login")), expires)
        data = self._t.get_json("/user")
        return Viewer(_str((data or {}).get("login")), self._t.account_state().expires_at)

    def repositories(self) -> list[Repo]:
        repos: list[Repo] = []
        for page in range(1, MAX_PAGES + 1):
            params = {"affiliation": "owner", "per_page": 100, "sort": "pushed", "page": page}
            batch = self._t.get_json("/user/repos", params) or []
            for r in batch if isinstance(batch, list) else []:
                name = _str(r.get("full_name")) if isinstance(r, dict) else ""
                if valid_name(name):
                    repos.append(
                        Repo(name, bool(r.get("private")), bool(r.get("archived")), _str(r.get("default_branch")),
                             _str(r.get("pushed_at")), _str(r.get("html_url")))
                    )  # fmt: skip
            if not isinstance(batch, list) or len(batch) < 100:
                break
        return repos

    def uses_actions(self, full_name: str) -> bool:
        try:
            data = self._t.get_json(_path(full_name, "/actions/workflows"), {"per_page": 1})
        except NoAccess:
            return False
        return _int((data or {}).get("total_count")) > 0

    def runs(self, full_name: str, branch: str) -> list[Run]:
        params: dict[str, Any] = {"branch": branch} if branch else {}
        params.update({"exclude_pull_requests": "true", "per_page": RUNS_PER_PAGE})
        data = self._t.get_json(_path(full_name, "/actions/runs"), params) or {}
        runs = []
        for r in data.get("workflow_runs") or []:
            if not isinstance(r, dict) or "id" not in r:
                continue
            path = _str(r.get("path")).split("@", 1)[0]
            conclusion = r.get("conclusion") if isinstance(r.get("conclusion"), str) else None
            head = r.get("head_repository") if isinstance(r.get("head_repository"), dict) else {}
            runs.append(
                Run(_int(r.get("id")), _str(r.get("head_sha")), _str(r.get("status")), conclusion,
                    _str(r.get("html_url")), path, _str(r.get("created_at")), _str(r.get("updated_at")),
                    _str(r.get("event")), _str(head.get("full_name")))
            )  # fmt: skip
        return runs

    def search_counts(self, searches: Mapping[str, str]) -> dict[str, int]:
        if not searches:
            return {}
        names = list(searches)
        variables = {f"q{i}": searches[n] for i, n in enumerate(names)}
        data, _ = self._t.graphql(queries.search_counts(len(names)), variables)
        return {n: _int((data.get(f"q{i}") or {}).get("issueCount")) for i, n in enumerate(names)}

    def pull_requests(self, query: str, first: int = 20) -> list[PullRequest]:
        data, _ = self._t.graphql(queries.PULL_REQUEST_QUEUE, {"q": query, "first": first})
        found = []
        for n in ((data.get("search") or {}).get("nodes")) or []:
            if not isinstance(n, dict) or "number" not in n:
                continue
            repo = n.get("repository") or {}
            commits = ((n.get("commits") or {}).get("nodes")) or []
            rollup = None
            if commits and isinstance(commits[0], dict):
                rollup = ((commits[0].get("commit") or {}).get("statusCheckRollup") or {}).get("state")
            found.append(PullRequest(_int(n.get("number")), _str(repo.get("nameWithOwner")),
                                     bool(repo.get("isPrivate")), _str(n.get("title")), _str(n.get("url")),
                                     bool(n.get("isDraft")),
                                     _str(n.get("reviewDecision")), pulls.checks_state(rollup)))  # fmt: skip
        return found

    def repository_counts(self) -> dict[str, RepoCounts]:
        counts: dict[str, RepoCounts] = {}
        after = None
        for _ in range(MAX_PAGES):
            data, _errors = self._t.graphql(queries.REPOSITORY_COUNTS, {"after": after})
            conn = ((data.get("viewer") or {}).get("repositories")) or {}
            for n in conn.get("nodes") or []:
                if not isinstance(n, dict) or not n.get("nameWithOwner"):
                    continue
                alerts = n.get("vulnerabilityAlerts")
                counts[n["nameWithOwner"]] = RepoCounts(
                    _int((n.get("pullRequests") or {}).get("totalCount")),
                    _int((n.get("issues") or {}).get("totalCount")),
                    _int(alerts.get("totalCount")) if isinstance(alerts, dict) else None,
                )
            page = conn.get("pageInfo") or {}
            if not page.get("hasNextPage"):
                break
            after = page.get("endCursor")
        return counts

    def alerts(self, names: Sequence[str]) -> dict[str, AlertSummary | None]:
        found: dict[str, AlertSummary | None] = {}
        valid = [n for n in names if valid_name(n)]
        for start in range(0, len(valid), ALERT_CHUNK):
            chunk = valid[start : start + ALERT_CHUNK]
            variables: dict[str, str] = {}
            for i, name in enumerate(chunk):
                owner, _, repo = name.partition("/")
                variables[f"o{i}"], variables[f"n{i}"] = owner, repo
            data, _ = self._t.graphql(queries.alerts(len(chunk)), variables)
            for i, name in enumerate(chunk):
                node = (data.get(f"r{i}") or {}).get("vulnerabilityAlerts")
                if not isinstance(node, dict):
                    found[name] = None
                    continue
                severities = _severities(node)
                page = node.get("pageInfo") or {}
                for _ in range(MAX_PAGES):  # more than 100 open alerts: the rest, page by page
                    if not page.get("hasNextPage"):
                        break
                    owner, _, repo = name.partition("/")
                    more, _ = self._t.graphql(
                        queries.ALERTS_PAGE, {"owner": owner, "name": repo, "after": page.get("endCursor")}
                    )
                    more_node = ((more.get("repository") or {}).get("vulnerabilityAlerts")) or {}
                    severities += _severities(more_node)
                    page = more_node.get("pageInfo") or {}
                found[name] = alerts_domain.summary(severities)
        return found

    def contributions(self) -> list[list[Day]]:
        data, _ = self._t.graphql(queries.CONTRIBUTIONS)
        calendar = (((data.get("viewer") or {}).get("contributionsCollection") or {}).get("contributionCalendar")) or {}
        weeks = []
        for w in calendar.get("weeks") or []:
            days = [
                Day(
                    _str(d.get("date")),
                    _int(d.get("contributionCount")),
                    _LEVELS.get(_str(d.get("contributionLevel")), 0),
                    _int(d.get("weekday")),
                )  # fmt: skip
                for d in (w.get("contributionDays") or [])
                if isinstance(d, dict)
            ]
            weeks.append(days)
        return weeks

    def release(self, full_name: str, latest: bool) -> ReleaseInfo | None:
        def assets(rel: dict) -> list[Asset]:
            return [Asset(_str(a.get("name")), _int(a.get("download_count"))) for a in rel.get("assets") or []
                    if isinstance(a, dict)]  # fmt: skip

        if latest:
            try:
                rel = self._t.get_json(_path(full_name, "/releases/latest")) or {}
            except NoAccess:
                return None
            return ReleaseInfo(_str(rel.get("html_url")), tuple(assets(rel)))
        rels = self._t.get_json(_path(full_name, "/releases"), {"per_page": 100}) or []
        if not rels:
            return None
        every = [a for rel in rels if isinstance(rel, dict) for a in assets(rel)]
        return ReleaseInfo(f"https://github.com/{full_name}/releases", tuple(every))

    def rate_limit(self) -> list[Budget]:
        data, generation = self._t.get_json_tracked("/rate_limit")
        data = data or {}
        budgets = []
        for resource in ("core", "graphql"):
            r = (data.get("resources") or {}).get(resource)
            if isinstance(r, dict):
                budgets.append(
                    Budget(resource, _int(r.get("limit")), _int(r.get("remaining")), float(_int(r.get("reset"))))
                )
        self._t.record_budgets(budgets, generation)
        return budgets
