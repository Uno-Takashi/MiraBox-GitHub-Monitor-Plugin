import pytest

from github_monitor.application import account
from github_monitor.application.ports import Viewer
from github_monitor.domain.errors import NotConfigured, Offline, TokenRejected

from .fakes import MemoryStore


class Verifier:
    def __init__(self, result):
        self.result = result
        self.tokens = []

    def __call__(self, token):
        self.tokens.append(token)
        if isinstance(self.result, Exception):
            raise self.result
        return self.result


def test_connect_verifies_before_saving():
    store = MemoryStore()
    verify = Verifier(Viewer("me", 1_900_000_000.0))
    viewer = account.connect("  github_pat_abc  ", store, verify)
    assert viewer.login == "me" and verify.tokens == ["github_pat_abc"] and store.saved == ["github_pat_abc"]


@pytest.mark.parametrize("error", [TokenRejected("401"), Offline("down")])
def test_a_token_that_does_not_work_is_not_saved(error):
    store = MemoryStore()
    with pytest.raises(type(error)):
        account.connect("bad", store, Verifier(error))
    assert store.saved == []


def test_an_empty_token_is_refused():
    with pytest.raises(NotConfigured):
        account.connect("   ", MemoryStore(), Verifier(Viewer("me")))


def test_disconnect_and_status():
    store = MemoryStore("t", "keyring")
    assert account.has_token(store)
    account.disconnect(store)
    assert not account.has_token(store) and store.load() == (None, "")


def test_a_token_with_characters_a_token_cannot_have_is_refused_before_any_request():
    """Review #6: a full-width or zero-width character (pasted by mistake) never reaches HTTP."""
    for bad in ("github_pat_\u3000x", "github_pat_\u200bx", "github pat", "tok\nen", "ｇｈｐ_x"):
        verify = Verifier(Viewer("me"))
        store = MemoryStore()
        with pytest.raises(account.InvalidToken):
            account.connect(bad, store, verify)
        assert verify.tokens == [] and store.saved == []
    assert account.connect("github_pat_11ABC_def-9.x", MemoryStore(), Verifier(Viewer("me"))).login == "me"
