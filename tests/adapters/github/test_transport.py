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
        make(fake, clock=lambda: 1900000000.0 - 600).get_json("/user")  # the reset is ten minutes away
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
        ("https://api.github.com/", True),
        ("https://example.test/", False),  # review #4: the token goes to api.github.com only
        ("https://api.github.com.evil.test", False),
        ("http://api.github.com", False),
        ("http://127.0.0.1:8080", True),
        ("http://localhost:1", True),
        ("http://example.com", False),
        ("ftp://127.0.0.1", False),
        ("", True),
    ],
)
def test_base_urls_are_the_real_service_or_this_computer(value, ok):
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


# --- review #2: a known rate limit blocks every request of that resource until its reset ---------------------------
class Clock:
    def __init__(self, now=1_900_000_000.0):
        self.now = now

    def __call__(self):
        return self.now


def test_a_rate_limited_resource_sends_nothing_until_its_reset(fake):
    clock = Clock()
    reset = clock.now + 600
    fake.route(
        "GET",
        "/user",
        Reply(
            {},
            403,
            {"x-ratelimit-remaining": "0", "x-ratelimit-reset": str(int(reset)), "x-ratelimit-resource": "core"},
        ),
    )
    fake.route("GET", "/rate_limit", Reply({}))
    fake.route("POST", "/graphql", Reply({"data": {"a": 1}}))
    t = make(fake, clock=clock)
    with pytest.raises(RateLimited):
        t.get_json("/user")
    with pytest.raises(RateLimited) as info:
        t.get_json("/rate_limit")  # another poller: refused before sending
    assert info.value.reset_at == reset and [r.path for r in fake.seen()] == ["/user"]
    t.graphql("{ a }")  # GraphQL is another budget
    clock.now = reset + 1
    t.get_json("/rate_limit")
    assert [r.path for r in fake.seen()] == ["/user", "/graphql", "/rate_limit"]


def test_retry_after_and_a_spent_budget_block_too(fake):
    clock = Clock()
    fake.route("GET", "/user", Reply({}, 429, {"retry-after": "30"}))
    t = make(fake, clock=clock)
    with pytest.raises(RateLimited):
        t.get_json("/user")
    with pytest.raises(RateLimited) as info:
        t.get_json("/user")
    assert info.value.reset_at == clock.now + 60 and len(fake.seen()) == 1  # retry-after 30: at least a minute
    clock.now += 61
    fake.route(
        "GET",
        "/user",
        Reply(
            {},
            headers={
                "x-ratelimit-limit": "5000",
                "x-ratelimit-remaining": "0",
                "x-ratelimit-reset": str(int(clock.now + 100)),
                "x-ratelimit-resource": "core",
            },
        ),
    )
    t.get_json("/user")  # answered, but nothing is left
    with pytest.raises(RateLimited) as info:
        t.get_json("/user")
    assert info.value.reset_at == clock.now + 100 and len(fake.seen()) == 2


def test_the_graphql_rate_limit_error_uses_the_learned_reset(fake):
    clock = Clock()
    reset = int(clock.now + 900)
    fake.route(
        "POST",
        "/graphql",
        Reply(
            {"data": None, "errors": [{"type": "RATE_LIMITED", "message": "x"}]},
            headers={
                "x-ratelimit-limit": "5000",
                "x-ratelimit-remaining": "0",
                "x-ratelimit-reset": str(reset),
                "x-ratelimit-resource": "graphql",
            },
        ),
    )
    t = make(fake, clock=clock)
    with pytest.raises(RateLimited) as info:
        t.graphql("{ a }")
    assert info.value.reset_at == reset
    with pytest.raises(RateLimited):
        t.graphql("{ a }")
    assert len(fake.seen()) == 1


def test_the_graphql_rate_limit_error_without_headers_waits_a_minute(fake):
    clock = Clock()
    fake.route("POST", "/graphql", Reply({"data": None, "errors": [{"type": "RATE_LIMITED", "message": "x"}]}))
    t = make(fake, clock=clock)
    with pytest.raises(RateLimited) as info:
        t.graphql("{ a }")
    assert info.value.reset_at == clock.now + 60


# --- review #3: the expiry belongs to the token that answered --------------------------------------------------------
def test_an_answer_without_the_expiry_header_clears_it(fake):
    fake.route(
        "GET",
        "/user",
        Reply({"login": "me"}, headers={"github-authentication-token-expiration": "2027-01-05 12:00:00 UTC"}),
    )
    t = make(fake)
    t.get_json("/user")
    assert t.account_state().expires_at == 1799150400.0
    fake.route("GET", "/user", Reply({"login": "me2"}))  # a token without an expiry now
    t.get_json("/user")
    assert t.account_state().expires_at is None


def test_verifying_a_candidate_changes_no_shared_state(fake):
    fake.route(
        "GET",
        "/user",
        Reply(
            {"login": "me"},
            headers={
                "github-authentication-token-expiration": "2027-01-05 12:00:00 UTC",
                "x-ratelimit-limit": "5000",
                "x-ratelimit-remaining": "10",
                "x-ratelimit-reset": "1",
                "x-ratelimit-resource": "core",
            },
        ),
    )
    t = make(fake, token=None)
    data, headers = t.get_json_with_headers("/user", token="candidate")
    assert data == {"login": "me"} and headers["github-authentication-token-expiration"].startswith("2027")
    assert t.account_state().expires_at is None and t.account_state().budgets == ()


def test_reset_account_forgets_expiry_budgets_and_blocks(fake):
    clock = Clock()
    fake.route(
        "GET",
        "/user",
        Reply(
            {},
            403,
            {
                "x-ratelimit-remaining": "0",
                "x-ratelimit-limit": "5000",
                "x-ratelimit-reset": str(int(clock.now + 600)),
                "github-authentication-token-expiration": "2027-01-05 12:00:00 UTC",
            },
        ),
    )
    t = make(fake, clock=clock)
    with pytest.raises(RateLimited):
        t.get_json("/user")
    t.reset_account()
    assert t.account_state().expires_at is None and t.account_state().budgets == ()
    with pytest.raises(RateLimited):
        t.get_json("/user")  # sent again: the block was for the old token
    assert len(fake.seen()) == 2


# --- review #5: redirects are not followed ---------------------------------------------------------------------------
def test_redirects_are_not_followed(fake):
    with FakeGitHub() as other:
        other.route("GET", "/user", Reply({"login": "elsewhere"}))
        fake.route("GET", "/user", Reply(None, 302, {"Location": other.url + "/user"}, etag=False))
        with pytest.raises(NoAccess):
            make(fake).get_json("/user")
        assert other.seen() == []


# --- review #6: characters that cannot go into a header are offline, without the token in the message ----------------
def test_a_token_that_cannot_be_sent_is_offline_without_its_text(fake):
    bad = "github_pat_\u3000bad"
    t = make(fake, token=bad)
    with pytest.raises(Offline) as info:
        t.get_json("/user")
    assert bad not in str(info.value) and "Bearer" not in str(info.value) and "Bearer" not in repr(info.value)


# --- review #7: the ETag is looked up inside the request lock ---------------------------------------------------------
def test_concurrent_identical_reads_reuse_the_etag(fake):
    def slow(rec):
        time.sleep(0.05)
        return Reply([{"full_name": "me/x"}])

    fake.route("GET", "/user/repos", slow)
    t = make(fake)
    threads = [threading.Thread(target=t.get_json, args=("/user/repos",)) for _ in range(3)]
    for th in threads:
        th.start()
    for th in threads:
        th.join()
    sent = fake.seen()
    assert len(sent) == 3 and "if-none-match" not in sent[0].headers
    assert all("if-none-match" in r.headers for r in sent[1:])


# --- re-review #1: requests already waiting for the lock see a block that was set meanwhile -------------------------
def test_requests_queued_on_the_lock_see_a_new_block(fake):
    clock = Clock()

    def limited(rec):
        time.sleep(0.2)  # the other pollers queue on the request lock meanwhile
        return Reply({}, 403, {"retry-after": "60", "x-ratelimit-resource": "core"})

    fake.route("GET", "/user", limited)
    t = make(fake, clock=clock)
    errors = []

    def poll():
        try:
            t.get_json("/user")
        except RateLimited as e:
            errors.append(e)

    threads = [threading.Thread(target=poll) for _ in range(6)]
    for th in threads:
        th.start()
        time.sleep(0.01)
    for th in threads:
        th.join()
    assert len(fake.seen()) == 1 and len(errors) == 6


# --- re-review #2: a reset time skewed by the local clock is clamped ----------------------------------------------
def test_a_reset_in_the_past_still_blocks_for_a_minute(fake):
    clock = Clock()
    past = int(clock.now - 500)  # this computer's clock runs ahead of GitHub's
    fake.route("GET", "/user", Reply({}, 403, {"x-ratelimit-remaining": "0", "x-ratelimit-reset": str(past)}))
    t = make(fake, clock=clock)
    with pytest.raises(RateLimited) as info:
        t.get_json("/user")
    assert info.value.reset_at == clock.now + 60
    with pytest.raises(RateLimited):
        t.get_json("/user")
    assert len(fake.seen()) == 1


def test_a_reset_hours_away_is_capped_at_an_hour(fake):
    clock = Clock()
    far = int(clock.now + 10 * 3600)  # this computer's clock runs behind
    fake.route("GET", "/user", Reply({}, 403, {"x-ratelimit-remaining": "0", "x-ratelimit-reset": str(far)}))
    t = make(fake, clock=clock)
    with pytest.raises(RateLimited) as info:
        t.get_json("/user")
    assert info.value.reset_at == clock.now + 3600
    clock.now += 3601
    fake.route("GET", "/user", Reply({}))
    t.get_json("/user")


def test_a_spent_budget_with_a_past_reset_blocks_for_a_minute(fake):
    clock = Clock()
    fake.route(
        "GET",
        "/user",
        Reply(
            {},
            headers={
                "x-ratelimit-limit": "5000",
                "x-ratelimit-remaining": "0",
                "x-ratelimit-reset": str(int(clock.now - 30)),
            },
        ),
    )
    t = make(fake, clock=clock)
    t.get_json("/user")
    with pytest.raises(RateLimited) as info:
        t.get_json("/user")
    assert info.value.reset_at == clock.now + 60 and len(fake.seen()) == 1


# --- re-review #3: an answer to a request sent with the old token does not bring its state back ----------------------
def test_an_answer_that_arrives_after_reset_account_is_not_learnt(fake):
    clock = Clock()
    holder = {}

    def answer_after_the_token_changed(rec):
        holder["t"].reset_account()  # the user connected another token while this request was on its way
        return Reply(
            {},
            403,
            {
                "x-ratelimit-remaining": "0",
                "x-ratelimit-limit": "5000",
                "x-ratelimit-reset": str(int(clock.now + 600)),
                "github-authentication-token-expiration": "2027-01-05 12:00:00 UTC",
            },
        )

    fake.route("GET", "/user", answer_after_the_token_changed)
    t = make(fake, clock=clock)
    holder["t"] = t
    with pytest.raises(RateLimited):
        t.get_json("/user")
    assert t.account_state().expires_at is None and t.account_state().budgets == ()
    fake.route("GET", "/user", Reply({"login": "new"}))
    assert t.get_json("/user") == {"login": "new"}  # not blocked by the old token's limit


# --- re-review #7: only the endpoint the expiry was read from clears it ---------------------------------------------
def test_answers_of_other_endpoints_do_not_clear_the_expiry(fake):
    fake.route(
        "GET",
        "/user",
        Reply({"login": "me"}, headers={"github-authentication-token-expiration": "2027-01-05 12:00:00 UTC"}),
    )
    fake.route("GET", "/rate_limit", Reply({"resources": {}}))
    fake.route("POST", "/graphql", Reply({"data": {"a": 1}}))
    t = make(fake)
    t.get_json("/user")
    t.get_json("/rate_limit")
    t.graphql("{ a }")
    assert t.account_state().expires_at == 1799150400.0


# --- third review #2: retry-after is relative (no clock skew) and is obeyed as given -------------------------------
def test_retry_after_is_obeyed_without_a_cap(fake):
    clock = Clock()
    fake.route("GET", "/user", Reply({}, 429, {"retry-after": "7200"}))
    t = make(fake, clock=clock)
    with pytest.raises(RateLimited) as info:
        t.get_json("/user")
    assert info.value.reset_at == clock.now + 7200
    clock.now += 3601
    with pytest.raises(RateLimited):
        t.get_json("/user")  # still blocked after an hour
    assert len(fake.seen()) == 1


def test_a_short_retry_after_waits_at_least_a_minute(fake):
    clock = Clock()
    fake.route("GET", "/user", Reply({}, 403, {"retry-after": "5"}))
    with pytest.raises(RateLimited) as info:
        make(fake, clock=clock).get_json("/user")
    assert info.value.reset_at == clock.now + 60


# --- third review #3: the generation is read before the token and carried to what is learnt afterwards -------------
def test_a_rate_limit_answer_after_reset_account_is_not_recorded(fake):
    from github_monitor.adapters.github.gateway import GitHubGateway

    clock = Clock()
    holder = {}

    def spent(rec):
        holder["t"].reset_account()  # the token changed while /rate_limit was on its way
        return Reply({"resources": {"core": {"limit": 5000, "remaining": 0, "reset": int(clock.now + 600)}}})

    fake.route("GET", "/rate_limit", spent)
    fake.route("GET", "/user", Reply({"login": "new"}))
    t = make(fake, clock=clock)
    holder["t"] = t
    GitHubGateway(t).rate_limit()
    assert t.account_state().budgets == ()
    assert t.get_json("/user") == {"login": "new"}  # the old token's spent budget does not block the new one


def test_a_graphql_rate_limit_after_reset_account_does_not_block(fake):
    clock = Clock()
    holder = {}

    def limited(rec):
        holder["t"].reset_account()
        return Reply({"data": None, "errors": [{"type": "RATE_LIMITED"}]})

    fake.route("POST", "/graphql", limited)
    t = make(fake, clock=clock)
    holder["t"] = t
    with pytest.raises(RateLimited):
        t.graphql("{ a }")
    fake.route("POST", "/graphql", Reply({"data": {"a": 1}}))
    assert t.graphql("{ a }")[0] == {"a": 1}
