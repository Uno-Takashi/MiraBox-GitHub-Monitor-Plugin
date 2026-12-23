"""SC-004 / constitution principle III: with default settings no private repository name, pull request title or login
appears on any key or control bar; SC-003: a planted token appears in no picture text, message or log line."""

from dataclasses import asdict

from github_monitor.domain import alerts as alerts_domain
from github_monitor.domain import ci
from github_monitor.domain.pulls import PullRequest
from github_monitor.domain.releases import Asset, ReleaseInfo
from github_monitor.domain.repos import RepoCounts
from tests.adapters.streamdock.harness import World
from tests.application.github_fake import repo, run

SECRET = "secret-repo"
TITLE = "Confidential feature"
TOKEN = "github_pat_PRIVACYCANARY"


def world():
    w = World(
        token=TOKEN,
        repos=[repo(SECRET, private=True, pushed="2026-12-22T00:00:00Z"), repo("public")],
        actions={f"me/{SECRET}": True, "me/public": True},
        run_table={
            f"me/{SECRET}": [run(conclusion="failure", repo=f"me/{SECRET}")],
            "me/public": [run(repo="me/public")],
        },
        prs=[PullRequest(1, f"me/{SECRET}", True, TITLE, f"https://github.com/me/{SECRET}/pull/1", False, "", ci.FAIL)],
        repo_counts={f"me/{SECRET}": RepoCounts(1, 2, 3)},
        alert_table={f"me/{SECRET}": alerts_domain.summary(["CRITICAL"])},
        release_info=ReleaseInfo(f"https://github.com/me/{SECRET}/releases", (Asset("a.zip", 5),)),
    )
    return w


PLACED = [
    ("ci", {"repo": f"me/{SECRET}"}, "Keypad"),
    ("overview", {}, "Keypad"),
    ("counts", {"mode": "repo-issues", "repo": f"me/{SECRET}"}, "Keypad"),
    ("repos", {}, "Knob"),
    ("queue", {"showTitles": True}, "Knob"),  # titles on, private names still off: no title of a private repository
    ("contributions", {}, "Knob"),
    ("alerts", {"repo": f"me/{SECRET}"}, "Keypad"),
    ("releases", {"repo": f"me/{SECRET}"}, "Keypad"),
    ("status", {}, "Keypad"),
    ("budget", {}, "Keypad"),
]


def texts(picture) -> str:
    return " ".join(str(v) for v in asdict(picture).values())


def test_no_private_name_title_or_login_on_default_pictures():
    w = world()
    placed = [w.place(kind, settings, controller) for kind, settings, controller in PLACED]
    w.tick()
    w.feeds.login()
    for action in placed:
        for _ in range(2):
            shown = texts(action.picture())
            assert SECRET not in shown and TITLE not in shown and " me " not in f" {shown} ", (action.kind, shown)
            action.on_dial_rotate({"ticks": 1})


def test_alert_counts_are_hidden_by_default():
    w = world()
    a = w.place("alerts", {"repo": f"me/{SECRET}"})
    w.tick()
    assert a.picture().big == "CRITICAL"


def test_the_token_appears_nowhere():
    w = world()
    placed = [w.place(kind, settings, controller) for kind, settings, controller in PLACED]
    w.tick()
    for action in placed:
        action.on_send_to_plugin({"request": "account"})
        action.on_key_up({})
        assert TOKEN not in texts(action.picture()) and TOKEN not in str(action.settings)
    assert all(TOKEN not in str(m) for m in w.plugin.ws.sent)
    assert all(TOKEN not in m for _, m in w.log.lines)
    assert all(TOKEN not in u for u in w.browser.opened)
