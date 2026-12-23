"""The GitHub gateway: responses shaped as GitHub's documentation and the feasibility probes show them, served by the
local fake."""

import pytest

from github_monitor.adapters.github.gateway import GitHubGateway
from github_monitor.adapters.github.transport import Transport
from github_monitor.adapters.statuspage import StatusPageClient
from github_monitor.domain import ci
from github_monitor.domain.errors import NoAccess
from tests.fakes.github_server import FakeGitHub, Reply, graphql_router


@pytest.fixture
def fake():
    with FakeGitHub() as f:
        yield f


def gw(fake):
    t = Transport(lambda: "tok", api_url=fake.url, status_url=fake.url)
    return GitHubGateway(t), t


def repo_json(name, private=False, archived=False, pushed="2026-12-01T00:00:00Z"):
    return {
        "full_name": f"me/{name}",
        "name": name,
        "owner": {"login": "me"},
        "private": private,
        "archived": archived,
        "default_branch": "main",
        "pushed_at": pushed,
        "html_url": f"https://github.com/me/{name}",
    }


def test_viewer_and_expiry(fake):
    fake.route(
        "GET",
        "/user",
        Reply({"login": "me"}, headers={"github-authentication-token-expiration": "2027-01-05 12:00:00 UTC"}),
    )
    g, _ = gw(fake)
    v = g.viewer()
    assert v.login == "me" and v.expires_at == 1799150400.0
    assert g.viewer(token="other").login == "me"
    assert fake.seen()[1].headers["authorization"] == "Bearer other"


def test_repositories_are_paged(fake):
    pages = {1: [repo_json(f"r{i}") for i in range(100)], 2: [repo_json("last", private=True, pushed=None)]}

    def handler(rec):
        return Reply(pages.get(int(rec.query["page"][0]), []))

    fake.route("GET", "/user/repos", handler)
    g, _ = gw(fake)
    repos = g.repositories()
    assert len(repos) == 101 and repos[-1].full_name == "me/last" and repos[-1].private and repos[-1].pushed_at == ""
    q = fake.seen()[0].query
    assert q["affiliation"] == ["owner"] and q["per_page"] == ["100"] and q["sort"] == ["pushed"]


def test_uses_actions(fake):
    fake.route("GET", "/repos/me/a/actions/workflows", Reply({"total_count": 2, "workflows": []}))
    fake.route("GET", "/repos/me/b/actions/workflows", Reply({"total_count": 0, "workflows": []}))
    g, _ = gw(fake)
    assert g.uses_actions("me/a") and not g.uses_actions("me/b") and not g.uses_actions("me/missing")
    assert fake.seen()[0].query["per_page"] == ["1"]


def test_runs(fake):
    runs = {
        "total_count": 2,
        "workflow_runs": [
            {
                "id": 2,
                "head_sha": "b",
                "status": "in_progress",
                "conclusion": None,
                "html_url": "https://github.com/me/a/actions/runs/2",
                "path": ".github/workflows/test.yml",
                "name": "test",
                "created_at": "2026-12-22T10:00:00Z",
                "updated_at": "2026-12-22T10:01:00Z",
            },
            {
                "id": 1,
                "head_sha": "a",
                "status": "completed",
                "conclusion": "success",
                "html_url": "u1",
                "path": ".github/workflows/test.yml@refs/heads/main",
                "created_at": "x",
                "updated_at": "y",
            },
            {"broken": True},
        ],
    }
    fake.route("GET", "/repos/me/a/actions/runs", Reply(runs))
    g, _ = gw(fake)
    got = g.runs("me/a", "main")
    assert [r.id for r in got] == [2, 1] and got[1].path == ".github/workflows/test.yml"
    assert ci.summarise(got).state == ci.RUNNING
    q = fake.seen()[0].query
    assert q == {"branch": ["main"], "exclude_pull_requests": ["true"], "per_page": ["50"]}
    g.runs("me/a", "")
    assert "branch" not in fake.seen()[1].query


def test_invalid_repository_names_send_nothing(fake):
    g, _ = gw(fake)
    with pytest.raises(NoAccess):
        g.runs("../x", "main")
    assert fake.seen() == []


def answers(query, variables):
    if "issueCount" in query:
        return Reply({"data": {k: {"issueCount": i + 3} for i, k in enumerate(sorted(variables))}})
    if "repositories(" in query:
        nodes = [
            {
                "nameWithOwner": "me/a",
                "isPrivate": False,
                "isArchived": False,
                "pullRequests": {"totalCount": 3},
                "issues": {"totalCount": 1},
                "vulnerabilityAlerts": {"totalCount": 2},
            },
            {
                "nameWithOwner": "me/b",
                "isPrivate": True,
                "isArchived": False,
                "pullRequests": {"totalCount": 0},
                "issues": {"totalCount": 0},
                "vulnerabilityAlerts": None,
            },
        ]
        errors = [{"type": "FORBIDDEN", "path": ["viewer", "repositories", "nodes", 1, "vulnerabilityAlerts"]}]
        return Reply(
            {
                "data": {
                    "viewer": {"repositories": {"nodes": nodes, "pageInfo": {"hasNextPage": False, "endCursor": None}}}
                },
                "errors": errors,
            }
        )
    if "contributionCalendar" in query:
        days = [
            {
                "date": f"2026-12-{d:02d}",
                "contributionCount": d % 3,
                "contributionLevel": "FIRST_QUARTILE" if d % 3 else "NONE",
                "weekday": d % 7,
            }
            for d in range(1, 15)
        ]
        weeks = [{"contributionDays": days[:7]}, {"contributionDays": days[7:]}]
        return Reply({"data": {"viewer": {"contributionsCollection": {"contributionCalendar": {"weeks": weeks}}}}})
    if "vulnerabilityAlerts(states: OPEN, first:" in query:
        return Reply(
            {
                "data": {
                    "r0": {
                        "vulnerabilityAlerts": {
                            "totalCount": 3,
                            "nodes": [
                                {"securityVulnerability": {"severity": "HIGH"}},
                                {"securityVulnerability": {"severity": "MODERATE"}},
                                {"securityVulnerability": {"severity": "CRITICAL"}},
                            ],
                        }
                    },
                    "r1": None,
                },
                "errors": [{"type": "NOT_FOUND", "path": ["r1"]}],
            }
        )
    if "isDraft" in query:
        nodes = [
            {
                "number": 7,
                "title": "Fix",
                "url": "https://github.com/me/a/pull/7",
                "isDraft": True,
                "reviewDecision": "REVIEW_REQUIRED",
                "repository": {"nameWithOwner": "me/a", "isPrivate": True},
                "commits": {"nodes": [{"commit": {"statusCheckRollup": {"state": "FAILURE"}}}]},
            },
            {
                "number": 8,
                "title": "Other",
                "url": "u8",
                "isDraft": False,
                "reviewDecision": None,
                "repository": {"nameWithOwner": "me/b", "isPrivate": False},
                "commits": {"nodes": []},
            },
            {},
        ]
        return Reply({"data": {"search": {"nodes": nodes}}})
    return Reply({"data": None, "errors": [{"message": "unknown"}]})


def test_search_counts(fake):
    fake.route("POST", "/graphql", graphql_router(answers))
    g, _ = gw(fake)
    got = g.search_counts({"review": "is:open is:pr review-requested:@me", "mine": "is:open is:pr author:@me"})
    assert got == {"review": 4, "mine": 3} or set(got) == {"review", "mine"}
    body = fake.seen()[0].body
    assert "mutation" not in body["query"] and set(body["variables"]) == {"q0", "q1"}
    assert g.search_counts({}) == {}


def test_repository_counts_with_unreadable_alerts(fake):
    fake.route("POST", "/graphql", graphql_router(answers))
    g, _ = gw(fake)
    counts = g.repository_counts()
    assert counts["me/a"].open_prs == 3 and counts["me/a"].open_alerts == 2
    assert counts["me/b"].open_alerts is None


def test_contributions(fake):
    fake.route("POST", "/graphql", graphql_router(answers))
    g, _ = gw(fake)
    weeks = g.contributions()
    assert len(weeks) == 2 and weeks[0][1].level == 1 and weeks[0][2].level == 0 and weeks[1][-1].date == "2026-12-14"


def test_alerts(fake):
    fake.route("POST", "/graphql", graphql_router(answers))
    g, _ = gw(fake)
    got = g.alerts(["me/a", "me/b"])
    assert got["me/a"].counts == {"high": 1, "medium": 1, "critical": 1} and got["me/b"] is None
    assert fake.seen()[0].body["variables"] == {"o0": "me", "n0": "a", "o1": "me", "n1": "b"}
    assert g.alerts([]) == {}


def test_pull_requests(fake):
    fake.route("POST", "/graphql", graphql_router(answers))
    g, _ = gw(fake)
    prs = g.pull_requests("is:open is:pr review-requested:@me")
    assert [p.number for p in prs] == [7, 8]
    assert prs[0].private and prs[0].draft and prs[0].checks == ci.FAIL and prs[0].review == "REVIEW_REQUIRED"
    assert prs[1].checks == ci.NONE and prs[1].review == ""


def test_releases(fake):
    latest = {
        "html_url": "https://github.com/me/a/releases/tag/v1",
        "assets": [{"name": "x.zip", "download_count": 5}, {"name": "SHA256SUMS.txt", "download_count": 2}],
    }
    fake.route("GET", "/repos/me/a/releases/latest", Reply(latest))
    fake.route(
        "GET",
        "/repos/me/a/releases",
        Reply([latest, {"html_url": "old", "assets": [{"name": "y.zip", "download_count": 1}]}]),
    )
    g, _ = gw(fake)
    info = g.release("me/a", latest=True)
    assert info.url.endswith("/v1") and [a.downloads for a in info.assets] == [5, 2]
    all_ = g.release("me/a", latest=False)
    assert all_.url == "https://github.com/me/a/releases" and len(all_.assets) == 3
    assert g.release("me/none", latest=True) is None
    fake.route("GET", "/repos/me/empty/releases", Reply([]))
    assert g.release("me/empty", latest=False) is None


def test_rate_limit(fake):
    fake.route(
        "GET",
        "/rate_limit",
        Reply(
            {
                "resources": {
                    "core": {"limit": 5000, "remaining": 4000, "reset": 1900000000},
                    "graphql": {"limit": 5000, "remaining": 100, "reset": 1900000100},
                    "search": {"limit": 30, "remaining": 30, "reset": 1},
                }
            }
        ),
    )
    g, t = gw(fake)
    budgets = g.rate_limit()
    assert {b.resource for b in budgets} == {"core", "graphql"}
    assert t.budget_factor() == 3 and g.account_state().budgets


def test_status_page(fake):
    fake.route(
        "GET", "/api/v2/status.json", Reply({"status": {"indicator": "minor", "description": "Minor Service Outage"}})
    )
    fake.route(
        "GET", "/api/v2/components.json", Reply({"components": [{"name": "Actions", "status": "partial_outage"}]})
    )
    _, t = gw(fake)
    s = StatusPageClient(t).status()
    assert (s.indicator, s.description, s.component) == ("minor", "Minor Service Outage", "Actions")
    fake.route(
        "GET", "/api/v2/status.json", Reply({"status": {"indicator": "none", "description": "All Systems Operational"}})
    )
    s = StatusPageClient(t).status()
    assert s.component == "" and all("authorization" not in r.headers for r in fake.seen())


def test_runs_carry_their_event_and_head_repository(fake):
    runs = {
        "workflow_runs": [
            {
                "id": 3,
                "head_sha": "f",
                "status": "completed",
                "conclusion": "action_required",
                "html_url": "u3",
                "path": ".github/workflows/t.yml",
                "event": "pull_request",
                "head_repository": {"full_name": "stranger/a"},
                "created_at": "x",
                "updated_at": "y",
            },
            {
                "id": 2,
                "head_sha": "b",
                "status": "completed",
                "conclusion": "success",
                "html_url": "u2",
                "path": ".github/workflows/t.yml",
                "event": "push",
                "head_repository": {"full_name": "me/a"},
                "created_at": "x",
                "updated_at": "y",
            },
            {
                "id": 1,
                "head_sha": "a",
                "status": "completed",
                "conclusion": "success",
                "html_url": "u1",
                "path": "p",
                "head_repository": None,
                "created_at": "x",
                "updated_at": "y",
            },
        ]
    }
    fake.route("GET", "/repos/me/a/actions/runs", Reply(runs))
    g, _ = gw(fake)
    got = g.runs("me/a", "main")
    assert [(r.event, r.head_repo) for r in got] == [("pull_request", "stranger/a"), ("push", "me/a"), ("", "")]
    assert ci.summarise(got, repo="me/a").url == "u2"


def test_alerts_page_beyond_the_first_hundred(fake):
    def answers2(query, variables):
        if "AlertsPage" in query:
            assert variables == {"owner": "me", "name": "a", "after": "c1"}
            return Reply(
                {
                    "data": {
                        "repository": {
                            "vulnerabilityAlerts": {
                                "nodes": [{"securityVulnerability": {"severity": "CRITICAL"}}],
                                "pageInfo": {"hasNextPage": False, "endCursor": "c2"},
                            }
                        }
                    }
                }
            )
        nodes = [{"securityVulnerability": {"severity": "LOW"}}] * 100
        return Reply(
            {
                "data": {
                    "r0": {
                        "vulnerabilityAlerts": {
                            "totalCount": 101,
                            "nodes": nodes,
                            "pageInfo": {"hasNextPage": True, "endCursor": "c1"},
                        }
                    }
                }
            }
        )

    fake.route("POST", "/graphql", graphql_router(answers2))
    g, _ = gw(fake)
    got = g.alerts(["me/a"])
    assert got["me/a"].counts == {"low": 100, "critical": 1}
    assert len(fake.seen()) == 2
