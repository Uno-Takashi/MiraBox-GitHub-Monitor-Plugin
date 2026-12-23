from github_monitor.application import feeds as feeds_mod
from github_monitor.application import monitor
from github_monitor.application.feeds import Feeds
from github_monitor.application.monitor import PollerRegistry
from github_monitor.domain import ci

from .fakes import FakeClock, RecordingLog, run_now
from .github_fake import FakeGitHubPort, run


def make(token=True, **kw):
    gh = FakeGitHubPort(**kw)
    clock = FakeClock()
    registry = PollerRegistry(clock, run_now, RecordingLog())
    has = {"token": token}
    return Feeds(gh, gh, registry, clock, lambda: has["token"]), gh, registry, clock, has


def test_without_a_token_nothing_is_sent_but_the_status():
    f, gh, registry, clock, _ = make(token=False)
    subs = [
        f.runs("me/a", "", lambda x: None),
        f.overview(lambda x: None),
        f.counts("review", "", lambda x: None),
        f.queue("review", lambda x: None),
        f.contributions(lambda x: None),
        f.alerts("", lambda x: None),
        f.releases("me/a", True, lambda x: None),
        f.budget(lambda x: None),
        f.repo_counts(lambda x: None),
    ]
    st = f.status(lambda x: None)
    registry.tick()
    assert all(s.feed().status == monitor.SETUP for s in subs)
    assert st.feed().status == monitor.OK and gh.calls == [("status",)]


def test_runs_use_the_default_branch_and_poll_faster_while_running():
    f, gh, registry, clock, _ = make(run_table={"me/a": [run(status="in_progress", conclusion=None)]})
    sub = f.runs("me/a", "", lambda x: None)
    registry.tick()
    assert ("runs", "me/a", "main") in gh.calls
    assert registry.poller_for("runs:me/a:")._due - clock.monotonic() == feeds_mod.INTERVAL["runs-active"]
    f.runs("me/a", "dev", lambda x: None)
    registry.tick()
    assert ("runs", "me/a", "dev") in gh.calls
    assert sub.feed().value[0].status == "in_progress"


def test_the_repository_list_is_cached():
    f, gh, registry, clock, _ = make()
    f.repositories()
    f.repositories()
    assert [c for c in gh.calls if c[0] == "repositories"] == [("repositories",)]
    assert ("uses_actions", "me/c") not in gh.calls  # archived: not asked
    clock.advance(feeds_mod.REPO_CACHE_TTL)
    f.repositories()
    assert len([c for c in gh.calls if c[0] == "repositories"]) == 2
    f.invalidate()
    f.repositories()
    assert len([c for c in gh.calls if c[0] == "repositories"]) == 3
    assert f.default_branch("me/zzz") == ""


def test_overview_is_the_automatic_set_with_ci():
    f, gh, registry, clock, _ = make(run_table={"me/a": [run(conclusion="failure")], "me/b": [run()]})
    sub = f.overview(lambda x: None)
    registry.tick()
    value = sub.feed().value
    assert [r.full_name for r in value.repos] == ["me/a", "me/b"]
    assert value.ci["me/a"].state == ci.FAIL and value.ci["me/b"].state == ci.PASS


def test_overview_polls_faster_while_something_runs():
    f, gh, registry, clock, _ = make(run_table={"me/a": [run(status="queued", conclusion=None)]})
    f.overview(lambda x: None)
    registry.tick()
    assert registry.poller_for("overview")._due - clock.monotonic() == feeds_mod.INTERVAL["overview-active"]


def test_counts_with_and_without_the_login():
    f, gh, registry, clock, _ = make()
    a = f.counts("review", "", lambda x: None)
    b = f.counts("open", "", lambda x: None)
    c = f.counts("repo-issues", "me/a", lambda x: None)
    registry.tick()
    assert a.feed().value == 3 and b.feed().value == 3 and c.feed().value == 3
    queries = [c[1]["c"] for c in gh.calls if c[0] == "search_counts"]
    assert "is:open is:pr user:me archived:false" in queries and "is:open is:issue repo:me/a" in queries
    assert len([c for c in gh.calls if c[0] == "viewer"]) == 1


def test_queue_alerts_releases_contributions_budget():
    f, gh, registry, clock, _ = make(alert_table={"me/a": "summary"}, release_info="info", weeks=[[]])
    q = f.queue("mine", lambda x: None)
    q2 = f.queue("nonsense", lambda x: None)
    al = f.alerts("", lambda x: None)
    one = f.alerts("me/b", lambda x: None)
    rel = f.releases("me/a", False, lambda x: None)
    con = f.contributions(lambda x: None)
    bud = f.budget(lambda x: None)
    rc = f.repo_counts(lambda x: None)
    registry.tick()
    assert ("pull_requests", "is:open is:pr author:@me archived:false") in gh.calls
    assert q2.key == "queue:review" and q.feed().value == []
    assert al.feed().value == {"me/a": "summary", "me/b": None} and one.feed().value == {"me/b": None}
    assert rel.feed().value == "info" and con.feed().value == [[]]
    assert bud.feed().value.budgets == gh.budgets and ("rate_limit",) in gh.calls
    assert rc.feed().value["me/a"].open_prs == 3
    assert f.account_state().budgets == gh.budgets


def test_the_repository_list_is_read_once_by_concurrent_first_readers():
    """Review #7: four pollers asking at once make one list read, not four."""
    import threading
    import time

    f, gh, registry, clock, _ = make()
    original = gh.repositories

    def slow():
        time.sleep(0.05)
        return original()

    gh.repositories = slow
    threads = [threading.Thread(target=f.repositories) for _ in range(4)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert len([c for c in gh.calls if c[0] == "repositories"]) == 1
    assert len([c for c in gh.calls if c[0] == "uses_actions"]) == 3


def test_invalidate_forgets_the_account_state_of_the_old_token():
    f, gh, registry, clock, _ = make()
    f.invalidate()
    assert ("reset_account",) in gh.calls


def test_overview_ignores_fork_pull_request_runs():
    from github_monitor.domain.ci import Run

    fork = Run(9, "f", "completed", "action_required", "u9", ".github/workflows/t.yml", "x", "y", "pull_request", "s/a")
    f, gh, registry, clock, _ = make(run_table={"me/a": [fork, run()], "me/b": [run()]})
    sub = f.overview(lambda x: None)
    registry.tick()
    assert sub.feed().value.ci["me/a"].state == ci.PASS


def test_a_list_read_with_the_old_token_is_not_kept():
    """Re-review #3: a repository list that was on its way when the token changed is dropped."""
    f, gh, registry, clock, _ = make()
    original = gh.repositories

    def changed_meanwhile():
        found = original()
        f.invalidate()  # the user connected another token during the read
        return found

    gh.repositories = changed_meanwhile
    f.repositories()
    gh.repositories = original
    assert f.cached_repositories() is None
    f.repositories()
    assert f.cached_repositories() is not None


def test_a_login_read_with_the_old_token_is_not_kept():
    f, gh, registry, clock, _ = make()
    original = gh.viewer

    def changed_meanwhile(token=None):
        v = original(token)
        f.invalidate()
        return v

    gh.viewer = changed_meanwhile
    f.login()
    assert f.cached_login() is None


def test_fork_runs_do_not_speed_polling_up():
    """Re-review #4: only runs that count make the CI key poll every 10 s."""
    from github_monitor.domain.ci import Run

    fork = Run(9, "f", "in_progress", None, "u9", ".github/workflows/t.yml", "x", "y", "pull_request", "s/a")
    f, gh, registry, clock, _ = make(run_table={"me/a": [fork, run()]})
    f.runs("me/a", "", lambda x: None)
    registry.tick()
    assert registry.poller_for("runs:me/a:")._due - clock.monotonic() == feeds_mod.INTERVAL["runs"]
