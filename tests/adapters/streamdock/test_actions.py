"""The actions, against the spec's acceptance scenarios (specs/001-github-monitor/spec.md), with an in-memory GitHub."""

from github_monitor.adapters.render import HeatmapBar, KeyFace, QueueBar, RepoBar
from github_monitor.adapters.streamdock import presenter
from github_monitor.domain import alerts as alerts_domain
from github_monitor.domain import ci
from github_monitor.domain.contributions import Day
from github_monitor.domain.errors import NoAccess, Offline, RateLimited, TokenRejected
from github_monitor.domain.pulls import PullRequest
from github_monitor.domain.releases import Asset, ReleaseInfo
from github_monitor.domain.status import PlatformStatus
from tests.application.github_fake import run

from .harness import World

CI = {"repo": "me/a"}


# --- US1 CI status key ---------------------------------------------------------------------------------------------
def test_us1_no_token_sets_up_sends_nothing_and_opens_the_help():
    w = World(token=None)
    a = w.place("ci", CI)
    w.tick()
    face = a.picture()
    assert isinstance(face, KeyFace) and (face.tag, face.glyph) == ("SET UP", "key")
    assert w.github.calls == []
    a.on_key_up({})
    assert w.browser.opened == [presenter.TOKEN_HELP]
    assert w.plugin.events("setTitle")[0]["payload"]["title"] == ""


def test_us1_pass_ignores_skipped_runs():
    w = World(run_table={"me/a": [run(conclusion="skipped", n=2), run(n=1)]})
    a = w.place("ci", CI)
    w.tick()
    face = a.picture()
    assert (face.big, face.glyph, face.tone, face.caption) == ("PASS", "ci-pass", "pass", "a")


def test_us1_running_then_failing_and_the_press_opens_the_failing_run():
    w = World(run_table={"me/a": [run(status="in_progress", conclusion=None, n=5)]})
    a = w.place("ci", CI)
    w.tick()
    assert a.picture().big == "RUN"
    w.github.run_table["me/a"] = [run(conclusion="failure", n=5)]
    w.tick(10)  # 10 s while running
    assert a.picture().big == "FAIL"
    a.on_key_up({"settings": CI})
    assert w.browser.opened == ["https://github.com/me/a/actions/runs/5"]
    assert ("runs", "me/a", "main") in w.github.calls


def test_us1_private_names_are_hidden_unless_allowed_and_the_alias_wins():
    w = World(run_table={"me/b": [run(repo="me/b")]})
    a = w.place("ci", {"repo": "me/b"})
    w.tick()
    assert a.picture().caption == "private"
    a.on_did_receive_settings({"repo": "me/b", "showPrivate": True})
    assert a.picture().caption == "b"
    a.on_did_receive_settings({"repo": "me/b", "alias": "work"})
    assert a.picture().caption == "work"


def test_us1_unknown_visibility_counts_as_private():
    w = World(run_table={"me/a": [run()]})
    a = w.place("ci", CI)
    assert a.picture().caption == "private"  # loading: the repository list was not read yet
    w.tick()
    assert a.picture().caption == "a"


def test_us1_no_access_and_no_repository():
    w = World()
    w.github.fail = NoAccess("HTTP 404")
    a = w.place("ci", CI)
    w.tick()
    assert a.picture().caption == "no access"
    empty = w.place("ci", {})
    assert empty.picture().caption == "choose a repository"
    empty.on_key_up({})
    assert w.plugin.events("showAlert")


def test_us1_identical_pictures_are_not_resent():
    w = World(run_table={"me/a": [run()]})
    a = w.place("ci", CI)
    w.tick()
    before = len(w.images(a))
    w.tick(30)
    assert len(w.images(a)) == before


def test_stale_states_keep_the_value():
    w = World(run_table={"me/a": [run()]})
    a = w.place("ci", CI)
    w.tick()
    w.github.fail = Offline("down")
    w.tick(30)
    face = a.picture()
    assert (face.big, face.tag, face.stale) == ("PASS", "OFF", True)
    w.github.fail = RateLimited("x", reset_at=w.clock.time() + 600)
    w.tick(60)
    face = a.picture()
    assert face.tag == "LIMIT" and face.caption.startswith("limit ")
    w.github.fail = TokenRejected("401")
    w.tick(600)
    assert a.picture().tag == "TOKEN"
    a.on_key_up({})
    assert w.browser.opened[-1] == presenter.TOKEN_HELP


def test_problems_before_any_value():
    w = World()
    w.github.fail = Offline("down")
    a = w.place("counts")
    w.tick()
    assert (a.picture().big, a.picture().tag) == ("--", "OFF")
    w2 = World()
    w2.github.fail = RateLimited("x")
    b = w2.place("counts")
    w2.tick()
    assert b.picture().tag == "LIMIT"


def test_expiry_marker():
    w = World(run_table={"me/a": [run()]})
    w.github.expires_at = w.clock.time() + 5 * 86400
    a = w.place("ci", CI)
    w.tick()
    assert a.picture().expiring


# --- US2 overview -------------------------------------------------------------------------------------------------
def test_us2_overview_counts_and_exclusions():
    w = World(
        run_table={"me/a": [run(conclusion="failure")], "me/b": [run(status="queued", conclusion=None, repo="me/b")]}
    )
    a = w.place("overview")
    w.tick()
    face = a.picture()
    assert (face.big, face.caption, face.tone) == ("1", "failing, 1 running", "fail")
    a.on_key_up({})
    assert w.browser.opened == ["https://github.com/me/a/actions/runs/1"]
    a.on_did_receive_settings({"exclude": ["me/a"]})
    assert (a.picture().big, a.picture().caption) == ("1", "running")
    a.on_did_receive_settings({"exclude": ["me/a", "me/b"]})
    assert a.picture().caption == "no CI repos"
    a.on_key_up({})
    assert w.plugin.events("showAlert")


def test_us2_all_passing_opens_the_repositories():
    w = World(run_table={"me/a": [run()], "me/b": [run(repo="me/b")]})
    a = w.place("overview")
    w.tick()
    assert (a.picture().big, a.picture().caption) == ("OK", "all passing")
    a.on_key_up({})
    assert w.browser.opened == ["https://github.com/me?tab=repositories"]


# --- US3 counts ---------------------------------------------------------------------------------------------------
def test_us3_counts():
    w = World(counts_value=1250)
    a = w.place("counts")
    w.tick()
    assert (a.picture().big, a.picture().caption) == ("999+", "to review")
    a.on_key_up({})
    assert w.browser.opened[-1].startswith("https://github.com/search?q=is%3Aopen%20is%3Apr%20review-requested")
    w.github.counts_value = 0
    a.on_did_receive_settings({"mode": "assigned"})
    w.tick()
    assert (a.picture().big, a.picture().tone, a.picture().caption) == ("0", "faded", "assigned")


def test_us3_login_modes_and_repository_issues():
    w = World()
    a = w.place("counts", {"mode": "open"})
    a.on_key_up({})
    assert w.browser.opened[-1] == "https://github.com/pulls"  # login not known yet
    w.tick()
    a.on_key_up({})
    assert "user%3Ame" in w.browser.opened[-1]
    b = w.place("counts", {"mode": "repo-issues"})
    assert b.picture().caption == "choose a repository"
    b.on_did_receive_settings({"mode": "repo-issues", "repo": "me/a"})
    w.tick()
    assert b.picture().caption == "private issues"
    b.on_key_up({})
    assert w.browser.opened[-1] == "https://github.com/me/a/issues"


# --- US4 repository browser -----------------------------------------------------------------------------------------
def test_us4_repository_browser():
    w = World(run_table={"me/a": [run(conclusion="failure")], "me/b": [run(repo="me/b")]})
    w.feeds.repositories()
    k = w.place("repos", controller="Knob")
    w.tick()
    bar = k.picture()
    assert isinstance(bar, RepoBar)
    assert (bar.label, bar.position, bar.value, bar.prs, bar.alerts) == ("a", "1/2", "failing", "3", "!")
    k.on_dial_rotate({"ticks": -3})
    assert k.position == 0
    k.on_dial_rotate({"ticks": 5})
    bar = k.picture()
    assert k.position == 1 and (bar.label, bar.alerts, bar.value) == ("private", "n/a", "passing")
    k.on_dial_up({})
    assert w.browser.opened[-1] == "https://github.com/me/b/actions"
    k.on_touch_tap({})
    assert w.browser.opened[-1] == "https://github.com/me/b"
    k.on_did_receive_settings({"aliases": "me/b = Work", "showPrivate": False})
    assert k.picture().label == "Work"
    k.on_dial_rotate({"ticks": 0})


def test_us4_states():
    w = World(token=None)
    k = w.place("repos", controller="Knob")
    w.tick()
    assert k.picture().value == "SET UP"
    k.on_dial_up({})
    assert w.browser.opened == [presenter.TOKEN_HELP]
    w2 = World(actions={})
    k2 = w2.place("repos", controller="Knob")
    w2.tick()
    assert k2.picture().note == "no repositories with CI"
    k2.on_dial_up({})
    assert w2.plugin.events("showAlert")
    w3 = World(run_table={"me/a": [run()]})
    k3 = w3.place("repos", controller="Knob")
    w3.tick()
    w3.github.fail = Offline("x")
    w3.tick(300)
    assert k3.picture().stale and k3.picture().note == "OFFLINE"
    w3.github.fail = TokenRejected("401")
    w3.tick(60)
    assert k3.picture().value == "TOKEN"


# --- US5 queue ----------------------------------------------------------------------------------------------------
def pr(n, private=False, checks=ci.PASS, draft=False, review="REVIEW_REQUIRED"):
    return PullRequest(
        n,
        "me/b" if private else "me/a",
        private,
        f"Title {n}",
        f"https://github.com/me/x/pull/{n}",
        draft,
        review,
        checks,
    )


def test_us5_queue():
    w = World(prs=[pr(128), pr(42, private=True, checks=ci.FAIL, draft=True)])
    k = w.place("queue", controller="Knob")
    w.tick()
    bar = k.picture()
    assert isinstance(bar, QueueBar)
    assert (bar.number, bar.line2, bar.checks, bar.review, bar.position) == (
        "#128",
        "a",
        "checks passing",
        "review required",
        "1/2",
    )
    k.on_dial_rotate({"ticks": 1})
    bar = k.picture()
    assert (bar.number, bar.line2, bar.draft, bar.tone) == ("#42", "private", True, "fail")
    k.on_dial_up({})
    assert w.browser.opened[-1] == "https://github.com/me/x/pull/42"
    k.on_did_receive_settings({"showTitles": True})
    assert k.picture().line2 == "private"  # a private repository's title needs both settings
    k.on_did_receive_settings({"showTitles": True, "showPrivate": True})
    assert k.picture().line2 == "Title 42"


def test_us5_empty_and_states():
    w = World(prs=[])
    k = w.place("queue", {"mode": "mine"}, controller="Knob")
    assert k.picture().checks == "--"
    w.tick()
    assert (k.picture().checks, k.picture().line2) == ("queue empty", "my open pull requests")
    k.on_dial_up({})
    assert w.plugin.events("showAlert")
    w2 = World(token=None)
    k2 = w2.place("queue", controller="Knob")
    w2.tick()
    assert k2.picture().checks == "SET UP"


# --- US6 contributions ----------------------------------------------------------------------------------------------
def weeks(n=20):
    out = []
    for w in range(n):
        out.append(
            [Day(f"2026-{1 + w // 5:02d}-{1 + (w % 5) * 6 + d % 6:02d}", (w + d) % 3, (w + d) % 3, d) for d in range(7)]
        )
    return out


def test_us6_contributions_key_and_knob():
    w = World(weeks=weeks())
    key = w.place("contributions")
    knob = w.place("contributions", controller="Knob")
    w.tick()
    face = key.picture()
    assert face.big.endswith("d") and face.caption.startswith("today ")
    bar = knob.picture()
    assert isinstance(bar, HeatmapBar) and len(bar.levels) == 16 and bar.streak.startswith("streak ")
    knob.on_dial_rotate({"ticks": -2})  # turning left: older weeks
    assert knob.position == 2 and knob.picture().today == "-2w"
    knob.on_dial_rotate({"ticks": -99})
    assert knob.position == 4
    knob.on_dial_rotate({"ticks": 99})
    assert knob.position == 0
    knob.on_dial_up({})
    assert w.browser.opened[-1] == "https://github.com"
    w.feeds.login()
    key.on_key_up({})
    assert w.browser.opened[-1] == "https://github.com/me"


def test_us6_states():
    w = World(token=None)
    knob = w.place("contributions", controller="Knob")
    w.tick()
    assert knob.picture().value == "SET UP"
    w2 = World(weeks=weeks())
    k2 = w2.place("contributions", controller="Knob")
    assert k2.picture().value == "--"
    w2.tick()
    w2.github.fail = RateLimited("x")
    w2.tick(900)
    assert k2.picture().stale and k2.picture().today.startswith("LIMIT")
    w2.github.fail = TokenRejected("401")
    w2.tick(60)
    assert k2.picture().value == "TOKEN"


# --- US7 alerts -----------------------------------------------------------------------------------------------------
def test_us7_alerts_hidden_count_and_severity():
    table = {"me/a": alerts_domain.summary(["HIGH", "CRITICAL", "LOW"]), "me/b": None}
    w = World(alert_table=table)
    a = w.place("alerts")
    w.tick()
    face = a.picture()
    assert (face.big, face.caption, face.tone) == ("CRITICAL", "alerts", "fail")
    a.on_did_receive_settings({"showCounts": True, "minSeverity": "low"})
    assert (a.picture().big, a.picture().caption) == ("3", "low+ alerts")
    a.on_key_up({})
    assert w.browser.opened[-1] == "https://github.com/me/a/security/dependabot"
    a.on_did_receive_settings({"exclude": ["me/a"]})
    assert a.picture().big == "n/a"
    a.on_key_up({})
    assert w.plugin.events("showAlert")
    a.on_did_receive_settings({"repo": "me/b"})
    w.tick()
    a.on_key_up({})
    assert w.browser.opened[-1] == "https://github.com/me/b/security/dependabot"


def test_us7_no_alerts():
    w = World(alert_table={"me/a": alerts_domain.summary([]), "me/b": alerts_domain.summary(["LOW"])})
    a = w.place("alerts")
    w.tick()
    assert (a.picture().big, a.picture().tone) == ("NONE", "faded")


# --- US8 releases ---------------------------------------------------------------------------------------------------
def test_us8_releases():
    info = ReleaseInfo("https://github.com/me/a/releases/tag/v1", (Asset("x.zip", 1200), Asset("SHA256SUMS.txt", 3)))
    w = World(release_info=info)
    a = w.place("releases", {"repo": "me/a", "pattern": "*.zip"})
    w.tick()
    assert (a.picture().big, a.picture().caption) == ("1.2k", "downloads")
    a.on_key_up({})
    assert w.browser.opened[-1] == info.url
    a.on_did_receive_settings({"repo": "me/a", "which": "all"})
    w.tick()
    assert ("release", "me/a", False) in w.github.calls
    w.github.release_info = None
    a.on_did_receive_settings({"repo": "me/c"})
    w.tick()
    assert a.picture().caption == "no release"
    a.on_key_up({})
    assert w.browser.opened[-1] == "https://github.com/me/c/releases"
    none = w.place("releases", {})
    none.on_key_up({})
    assert w.plugin.events("showAlert")


# --- US10 status, US11 budget ---------------------------------------------------------------------------------------
def test_us10_status_without_a_token():
    w = World(token=None, platform=PlatformStatus("major", "Major Outage", "Actions"))
    a = w.place("status")
    w.tick()
    face = a.picture()
    assert (face.big, face.caption, face.tone) == ("MAJOR", "Actions", "fail")
    a.on_key_up({})
    assert w.browser.opened == [presenter.STATUS_PAGE]
    w.github.platform = PlatformStatus("none", "ok")
    w.tick(120)
    assert (a.picture().big, a.picture().caption, a.picture().tone) == ("OK", "GitHub", "pass")


def test_us11_budget():
    from github_monitor.domain.budget import Budget

    w = World(budgets=(Budget("core", 5000, 600, 0.0), Budget("graphql", 5000, 4000, 0.0)))
    w.github.expires_at = w.clock.time() + 9.5 * 86400
    a = w.place("budget")
    w.tick()
    face = a.picture()
    assert (face.big, face.tag, face.caption, face.tone) == ("12%", "9d", "token 9 days", "warn")
    a.on_key_up({})
    assert w.browser.opened == [presenter.TOKEN_SETTINGS]
    w.github.expires_at = None
    w.github.budgets = (Budget("core", 5000, 0, 0.0),)
    w.tick(60)
    assert (a.picture().caption, a.picture().tone) == ("no expiry", "fail")


# --- lifecycle --------------------------------------------------------------------------------------------------------
def test_leaving_stops_polling():
    w = World(run_table={"me/a": [run()]})
    a = w.place("ci", CI)
    w.tick()
    a.on_will_disappear()
    assert w.registry.poller_for("runs:me/a:") is None
    b = w.place("ci", CI)
    b.on_delete_action({})
    assert b.subs == {}


def test_settings_changes_follow_new_data_only_when_needed():
    w = World(run_table={"me/a": [run()]})
    a = w.place("ci", CI)
    w.tick()
    subs = dict(a.subs)
    a.on_did_receive_settings({"repo": "me/a", "theme": "neon"})
    assert a.subs == subs and a.picture().theme == "neon"
    a.on_did_receive_settings({"repo": "me/a", "branch": "dev"})
    assert a.subs != subs


def test_key_press_on_a_knob_only_action_opens_its_page():
    w = World(prs=[pr(1)])
    k = w.place("queue", controller="Keypad")
    w.tick()
    face = k.picture()
    assert isinstance(face, KeyFace) and (face.big, face.caption) == ("1", "to review")
    k.on_dial_up({})  # a key gets the key behaviour: the first pull request
    assert w.browser.opened == ["https://github.com/me/x/pull/1"]
    r = w.place("repos", controller="Keypad")
    w.tick()
    assert r.picture().caption in ("all passing", "no CI repos", "failing", "running")


def test_unknown_uuids_are_not_created():
    w = World()
    assert w.create("com.other.plugin.ci", "c", {}, w.plugin) is None
    assert w.create("com.unotakashi.githubmonitor.nope", "c", {}, w.plugin) is None


def test_us4_fast_turns_draw_the_final_position_once():
    from tests.application.fakes import Deferred

    w = World(run_table={"me/a": [run()], "me/b": [run(repo="me/b")]})
    w.feeds.repositories()
    k = w.place("repos", controller="Knob")
    w.tick()
    w.services.run_in_background = runner = Deferred()
    before = len(w.images(k))
    for _ in range(5):
        k.on_dial_rotate({"ticks": 1})
    assert len(runner.jobs) == 1 and k.position == 1
    runner.run_all()
    assert len(w.images(k)) == before + 1 and k.picture().position == "2/2"


def test_us1_a_fork_pull_request_run_on_a_branch_called_main_is_ignored():
    """Review #1: a first-time contributor's fork PR from its own `main` waits for approval (action_required)."""
    from github_monitor.domain.ci import Run

    fork = Run(
        9,
        "f",
        "completed",
        "action_required",
        "https://github.com/me/a/actions/runs/9",
        ".github/workflows/t.yml",
        "2026-12-22T10:00:00Z",
        "2026-12-22T10:00:00Z",
        "pull_request",
        "stranger/a",
    )
    w = World(run_table={"me/a": [fork, run(n=1)]})
    a = w.place("ci", CI)
    w.tick()
    assert a.picture().big == "PASS"
    a.on_key_up({})
    assert w.browser.opened == ["https://github.com/me/a/actions/runs/1"]
