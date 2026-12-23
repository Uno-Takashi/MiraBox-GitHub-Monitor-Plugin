"""Where the token comes from (constitution, principle II): the environment, the OS credential store, a file the
user created. Saved only to the credential store. Never logged."""

import pytest

from github_monitor.adapters.credentials import stores
from github_monitor.adapters.credentials.stores import (
    ChainStore,
    EnvironmentStore,
    FileStore,
    KeyringStore,
    MemoryStore,
    default_credentials_file,
)

TOKEN = "github_pat_CANARY123"


class FakeKeyringError(Exception):
    pass


class FakeKeyring:
    """keyring's module functions, in memory."""

    class errors:
        KeyringError = FakeKeyringError
        PasswordDeleteError = FakeKeyringError

    def __init__(self, fail=False):
        self.data = {}
        self.fail = fail

    def get_password(self, service, user):
        if self.fail:
            raise FakeKeyringError("no backend")
        return self.data.get((service, user))

    def set_password(self, service, user, value):
        if self.fail:
            raise FakeKeyringError("no backend")
        self.data[(service, user)] = value

    def delete_password(self, service, user):
        if (service, user) not in self.data:
            raise FakeKeyringError("missing")
        del self.data[(service, user)]


def test_environment():
    assert EnvironmentStore({"GITHUB_MONITOR_TOKEN": f"  {TOKEN} "}).load() == (TOKEN, "environment")
    assert EnvironmentStore({"GITHUB_TOKEN": "x"}).load() == (None, "")  # never the generic developer token
    with pytest.raises(stores.StoreError):
        EnvironmentStore({}).save("x")


def test_keyring_round_trip():
    kr = FakeKeyring()
    store = KeyringStore(kr)
    assert store.load() == (None, "")
    store.save(TOKEN)
    assert kr.data == {("com.unotakashi.githubmonitor", "github.com"): TOKEN}
    assert store.load() == (TOKEN, "keyring")
    store.clear()
    store.clear()  # nothing left: fine
    assert store.load() == (None, "")


def test_keyring_without_a_backend():
    store = KeyringStore(FakeKeyring(fail=True))
    assert store.load() == (None, "")
    with pytest.raises(stores.StoreError) as info:
        store.save(TOKEN)
    assert TOKEN not in str(info.value)


def test_file(tmp_path):
    f = tmp_path / "credentials.env"
    assert FileStore(f).load() == (None, "")
    f.write_text("# comment\nOTHER=1\nGITHUB_MONITOR_TOKEN = 'github_pat_CANARY123'\n", encoding="utf-8")
    assert FileStore(f).load() == (TOKEN, "file")
    f.write_text("GITHUB_MONITOR_TOKEN=\n", encoding="utf-8")
    assert FileStore(f).load() == (None, "")
    with pytest.raises(stores.StoreError):
        FileStore(f).save("x")
    FileStore(f).clear()  # the user's file is never changed
    assert f.read_text(encoding="utf-8") == "GITHUB_MONITOR_TOKEN=\n"


def test_unreadable_file(tmp_path):
    assert FileStore(tmp_path).load() == (None, "")  # a folder, not a file


def test_chain_order_and_saving(tmp_path):
    kr = FakeKeyring()
    f = tmp_path / "credentials.env"
    f.write_text("GITHUB_MONITOR_TOKEN=from-file\n", encoding="utf-8")
    keyring_store = KeyringStore(kr)
    chain = ChainStore(EnvironmentStore({}), keyring_store, FileStore(f))
    assert chain.load() == ("from-file", "file")
    chain.save(TOKEN)
    assert chain.load() == (TOKEN, "keyring")
    env_chain = ChainStore(EnvironmentStore({"GITHUB_MONITOR_TOKEN": "env"}), keyring_store, FileStore(f))
    assert env_chain.load() == ("env", "environment")
    chain.clear()
    assert chain.load() == ("from-file", "file")


def test_memory_store():
    m = MemoryStore()
    assert m.load() == (None, "")
    m.save("t")
    assert m.load() == ("t", "memory")
    m.clear()
    assert m.load() == (None, "")


def test_the_default_file_is_next_to_the_program(monkeypatch, tmp_path):
    monkeypatch.setenv(stores.FILE_ENV, str(tmp_path / "x.env"))
    assert default_credentials_file() == tmp_path / "x.env"
    monkeypatch.delenv(stores.FILE_ENV)
    assert default_credentials_file().name == "credentials.env"
    monkeypatch.setattr(stores.sys, "frozen", True, raising=False)
    monkeypatch.setattr(stores.sys, "executable", str(tmp_path / "GitHubMonitor.exe"))
    assert default_credentials_file() == tmp_path / "credentials.env"
