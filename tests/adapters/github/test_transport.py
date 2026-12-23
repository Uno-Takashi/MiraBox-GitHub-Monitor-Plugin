"""The HTTPS transport against the local fake GitHub: headers, where the token goes, ETags, errors, budgets."""

import threading
import time

import pytest

from github_monitor.adapters.github import transport as transport_mod
from github_monitor.adapters.github.transport import Transport, base_url
from github_monitor.domain.errors import NoAccess, NotConfigured, Offline, RateLimited, RequestRefused, TokenRejected
from tests.fakes.github_server import FakeGitHub, Reply

TOKEN = "github_pat_TESTCANARY000"


@pytest.fixture
def fake():
    with FakeGitHub() as f:
        yield f


def make(fake, token=TOKEN, **kw):
    return Transport(lambda: token, api_url=fake.url, status_url=fake.url, **kw)


def test_api_headers_and_the_token(fake):
    fake.route(
        "GET",
        "/user",
        Reply({"login": "me"}, headers={"github-authentication-token-expiration": "2027-01-05 12:00:00 UTC"}),
    )
    t = make(fake)
    assert t.get_json("/user") == {"login": "me"}
    rec = fake.seen()[0]
    assert rec.headers["authorization"] == f"Bearer {TOKEN}"
    assert rec.headers["x-github-api-version"] == "2022-11-28"
    assert rec.headers["accept"] == "application/vnd.github+json"
    assert rec.headers["user-agent"].startswith("GitHubMonitor-StreamDock/")
    assert t.account_state().expires_at == 1799150400.0


def test_the_status_page_never_gets_the_token(fake):
    fake.route("GET", "/api/v2/status.json", Reply({"status": {"indicator": "none"}}))
    t = make(fake)
    assert t.get_status("/api/v2/status.json")["status"]["indicator"] == "none"
    assert "authorization" not in fake.seen()[0].headers


def test_no_token_sends_nothing(fake):
    t = make(fake, token=None)
    with pytest.raises(NotConfigured):
        t.get_json("/user")
    assert fake.seen() == []


def test_a_token_override_for_verification(fake):
    fake.route("GET", "/user", Reply({"login": "me"}))
    t = make(fake, token=None)
    t.get_json("/user", token="candidate")
    assert fake.seen()[0].headers["authorization"] == "Bearer candidate"


def test_query_parameters(fake):
    fake.route("GET", "/repos/me/x/actions/runs", Reply({"workflow_runs": []}))
    make(fake).get_json("/repos/me/x/actions/runs", {"branch": "main", "per_page": 20})
    assert fake.seen()[0].query == {"branch": ["main"], "per_page": ["20"]}


def test_etags_are_reused_and_304_returns_the_cached_body(fake):
    fake.route("GET", "/user/repos", Reply([{"full_name": "me/x"}], headers={"x-ratelimit-remaining": "4999"}))
    t = make(fake)
    first = t.get_json("/user/repos", {"page": 1})
    second = t.get_json("/user/repos", {"page": 1})
    assert first == second == [{"full_name": "me/x"}]
    assert "if-none-match" not in fake.seen()[0].headers and fake.seen()[1].headers["if-none-match"]


@pytest.mark.parametrize(
    ("reply", "error"),
    [
        (Reply({"message": "Bad credentials"}, 401), TokenRejected),
        (Reply({"message": "Not Found"}, 404), NoAccess),
        (Reply({"message": "Resource not accessible"}, 403), NoAccess),
        (Reply({"message": "x"}, 422), NoAccess),
        (Reply({"message": "boom"}, 502), Offline),
        (
            Reply({"message": "limit"}, 403, {"x-ratelimit-remaining": "0", "x-ratelimit-reset": "1900000000"}),
            RateLimited,
        ),
        (Reply({"message": "slow down"}, 429, {"retry-after": "120"}), RateLimited),
    ],
)
def test_error_mapping(fake, reply, error):
    fake.route("GET", "/repos/me/secret/actions/runs", reply)
    with pytest.raises(error) as info:
        make(fake).get_json("/repos/me/secret/actions/runs")
    assert "secret" not in str(info.value) and TOKEN not in str(info.value)


def test_rate_limit_reset_times(fake):
    fake.route("GET", "/user", Reply({}, 403, {"x-ratelimit-remaining": "0", "x-ratelimit-reset": "1900000000"}))
    with pytest.raises(RateLimited) as info:
        make(fake).get_json("/user")
    assert info.value.reset_at == 1900000000.0
    fake.route("GET", "/user", Reply({}, 429, {"retry-after": "120"}))
    before = time.time()
    with pytest.raises(RateLimited) as info:
        make(fake).get_json("/user")
    assert before + 119 <= info.value.reset_at <= time.time() + 121


def test_budgets_from_headers(fake):
    fake.route(
        "GET",
        "/user",
        Reply(
            {},
            headers={
                "x-ratelimit-limit": "5000",
                "x-ratelimit-remaining": "900",
                "x-ratelimit-reset": "1900000000",
                "x-ratelimit-resource": "core",
            },
        ),
    )
    t = make(fake)
    t.get_json("/user")
    (b,) = t.account_state().budgets
    assert (b.resource, b.limit, b.remaining, b.reset_at) == ("core", 5000, 900, 1900000000.0)
    assert t.budget_factor() == 3
    t.record_budgets([])  # nothing new keeps what is known
    assert t.account_state().budgets == (b,)


def test_bad_json_is_offline(fake):
    def bad(rec):
        return Reply(None, 200)

    fake.route("GET", "/user", bad)
    with pytest.raises(Offline):
        make(fake).get_json("/user")


def test_unreachable_is_offline():
    t = Transport(lambda: TOKEN, api_url="http://127.0.0.1:9", status_url="http://127.0.0.1:9", timeout=0.5)
    with pytest.raises(Offline):
        t.get_json("/user")


def test_the_gate_refuses_before_any_io(fake):
    t = make(fake)
    with pytest.raises(RequestRefused):
        t.get_json("/notifications")
    with pytest.raises(RequestRefused):
        t.graphql("mutation { x }")
    with pytest.raises(RequestRefused):
        t.get_status("/user")
    assert fake.seen() == []


def test_graphql(fake):
    fake.route("POST", "/graphql", Reply({"data": {"viewer": {"login": "me"}}}))
    data, errors = make(fake).graphql("query { viewer { login } }", {"a": 1})
    assert data == {"viewer": {"login": "me"}} and errors == []
    rec = fake.seen()[0]
    assert rec.method == "POST" and rec.body == {"query": "query { viewer { login } }", "variables": {"a": 1}}
    assert rec.headers["authorization"] == f"Bearer {TOKEN}"


@pytest.mark.parametrize(
    ("errors", "error"),
    [
        ([{"type": "RATE_LIMITED", "message": "x"}], RateLimited),
        ([{"type": "FORBIDDEN", "message": "x"}], NoAccess),
        ([{"type": "NOT_FOUND", "message": "x"}], NoAccess),
        ([{"message": "something"}], Offline),
    ],
)
def test_graphql_errors_without_data(fake, errors, error):
    fake.route("POST", "/graphql", Reply({"data": None, "errors": errors}))
    with pytest.raises(error):
        make(fake).graphql("query { viewer { login } }")


def test_graphql_partial_data_is_returned_with_its_errors(fake):
    fake.route("POST", "/graphql", Reply({"data": {"a": 1}, "errors": [{"type": "FORBIDDEN", "path": ["a"]}]}))
    data, errors = make(fake).graphql("{ a }")
    assert data == {"a": 1} and errors[0]["type"] == "FORBIDDEN"


def test_requests_are_sent_one_at_a_time(fake):
    active = []
    peak = []
    lock = threading.Lock()

    def slow(rec):
        with lock:
            active.append(1)
            peak.append(len(active))
        time.sleep(0.05)
        with lock:
            active.pop()
        return Reply({})

    fake.route("GET", "/user", slow)
    t = make(fake)
    threads = [threading.Thread(target=t.get_json, args=("/user",)) for _ in range(4)]
    for th in threads:
        th.start()
    for th in threads:
        th.join()
    assert max(peak) == 1


@pytest.mark.parametrize(
    ("value", "ok"),
    [
        ("https://api.github.com", True),
        ("https://example.test/", True),
        ("http://127.0.0.1:8080", True),
        ("http://localhost:1", True),
        ("http://example.com", False),
        ("ftp://127.0.0.1", False),
        ("", True),
    ],
)
def test_base_urls_must_be_https_except_on_this_computer(value, ok):
    if ok:
        assert base_url(value, "https://api.github.com").startswith(("https://", "http://"))
    else:
        with pytest.raises(ValueError):
            base_url(value, "https://api.github.com")


def test_default_bases(monkeypatch):
    monkeypatch.delenv(transport_mod.API_URL_ENV, raising=False)
    monkeypatch.delenv(transport_mod.STATUS_URL_ENV, raising=False)
    t = Transport(lambda: None)
    assert t.api_url == "https://api.github.com" and t.status_url == "https://www.githubstatus.com"
    monkeypatch.setenv(transport_mod.API_URL_ENV, "http://127.0.0.1:5/")
    assert Transport(lambda: None).api_url == "http://127.0.0.1:5"
