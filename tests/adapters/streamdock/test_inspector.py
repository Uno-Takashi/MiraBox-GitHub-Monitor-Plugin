"""Property inspector answers: the token goes in once and never comes back out."""

from github_monitor.adapters.credentials.stores import StoreError
from github_monitor.domain.errors import Offline, TokenRejected

from .harness import World

TOKEN = "github_pat_CANARYINSPECTOR"


def test_account_without_a_token():
    w = World(token=None)
    a = w.place("ci")
    a.on_send_to_plugin({"request": "account"})
    assert w.replies(a)[-1] == {"account": {"connected": False, "login": "", "source": "", "expires": ""}}


def test_connect_verifies_saves_and_refreshes():
    w = World(token=None)
    w.github.expires_at = 1799150400.0
    a = w.place("ci", {"repo": "me/a"})
    w.tick()
    assert a.picture().tag == "SET UP"
    a.on_send_to_plugin({"request": "connect", "token": TOKEN})
    reply = w.replies(a)[-1]
    assert reply == {"account": {"connected": True, "login": "me", "source": "keyring", "expires": "2027-01-05"}}
    assert w.store.saved == [TOKEN] and ("viewer", TOKEN) in w.github.calls
    w.tick()
    assert a.picture().tag != "SET UP"
    assert all(TOKEN not in str(m) for m in w.plugin.ws.sent) and all(TOKEN not in m for _, m in w.log.lines)
    assert TOKEN not in str(a.settings)


def test_connect_failures_are_answered_and_nothing_is_saved():
    for error, text in (
        (TokenRejected("401"), "GitHub refused this token"),
        (Offline("x"), "GitHub could not be reached"),
    ):
        w = World(token=None)
        w.github.fail = error
        a = w.place("ci")
        a.on_send_to_plugin({"request": "connect", "token": TOKEN})
        assert w.replies(a)[-1]["error"] == text and w.store.saved == []
    w = World(token=None)
    a = w.place("ci")
    a.on_send_to_plugin({"request": "connect", "token": "   "})
    assert w.replies(a)[-1]["error"] == "no token given"
    a.on_send_to_plugin({"request": "connect", "token": 5})
    assert w.replies(a)[-1]["error"] == "no token given"


def test_a_store_that_refuses():
    w = World(token=None)

    def refuse(token):
        raise StoreError("the credential store refused: NoKeyringError")

    w.store.save = refuse
    a = w.place("ci")
    a.on_send_to_plugin({"request": "connect", "token": TOKEN})
    assert w.replies(a)[-1]["error"].startswith("the credential store refused")


def test_disconnect():
    w = World(token="tok")
    a = w.place("ci")
    a.on_send_to_plugin({"request": "disconnect"})
    assert w.replies(a)[-1]["account"]["connected"] is False and w.store.load() == (None, "")


def test_repos_list_and_errors():
    w = World()
    a = w.place("ci")
    a.on_send_to_plugin({"request": "repos"})
    listed = w.replies(a)[-1]["repos"]
    assert {"id": "me/a", "private": False, "archived": False, "actions": True} in listed
    assert {"id": "me/c", "private": False, "archived": True, "actions": False} in listed
    w2 = World(token=None)
    b = w2.place("ci")
    b.on_send_to_plugin({"request": "repos"})
    assert w2.replies(b)[-1] == {"repos": [], "error": "no token given"}
    b.on_send_to_plugin({"request": "nonsense"})
    b.on_send_to_plugin("not a dict")
    assert len(w2.replies(b)) == 1


def test_an_unexpected_failure_is_answered_and_never_logged():
    """Review #6: the job never dies silently and the exception's text (which may hold the token) stays out of the
    log and the answer."""
    w = World(token=None)

    def boom(token=None):
        raise UnicodeEncodeError("latin-1", f"Bearer {TOKEN}", 7, 8, "x")

    w.github.viewer = boom
    a = w.place("ci")
    a.on_send_to_plugin({"request": "connect", "token": TOKEN})
    reply = w.replies(a)[-1]
    assert reply["error"] == "something went wrong" and reply["account"]["connected"] is False
    assert all(TOKEN not in m and "Bearer" not in m for _, m in w.log.lines)

    def broken():
        raise RuntimeError(f"Bearer {TOKEN}")

    w.feeds.repositories = broken
    a.on_send_to_plugin({"request": "repos"})
    assert w.replies(a)[-1] == {"repos": [], "error": "something went wrong"}


def test_invalid_characters_get_a_clear_answer():
    w = World(token=None)
    a = w.place("ci")
    a.on_send_to_plugin({"request": "connect", "token": "github_pat_\u3000x"})
    assert "does not look like a GitHub token" in w.replies(a)[-1]["error"]
    assert ("viewer", "github_pat_\u3000x") not in w.github.calls


def test_credential_store_calls_run_off_the_websocket_thread():
    """Review #6: account and disconnect touch the credential store: they run on the task runner."""
    from tests.application.fakes import Deferred

    w = World(token="tok")
    w.services.run_in_background = runner = Deferred()
    a = w.place("ci")
    a.on_send_to_plugin({"request": "account"})
    a.on_send_to_plugin({"request": "disconnect"})
    assert w.replies(a) == [] and len(runner.jobs) == 2
    runner.run_all()
    assert len(w.replies(a)) == 2 and w.store.load() == (None, "")


def test_connect_answers_with_the_new_tokens_expiry():
    w = World(token=None)
    w.github.expires_at = None
    from github_monitor.application.ports import Viewer

    w.github.viewer = lambda token=None: Viewer("me", 1799150400.0)
    a = w.place("ci")
    a.on_send_to_plugin({"request": "connect", "token": TOKEN})
    assert w.replies(a)[-1]["account"]["expires"] == "2027-01-05"
