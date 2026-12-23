from github_monitor.domain import repos
from github_monitor.domain.repos import Repo


def repo(name, archived=False, actions=True, pushed="2026-12-01T00:00:00Z", private=False):
    return Repo(f"me/{name}", private, archived, "main", pushed, f"https://github.com/me/{name}", actions)


def test_automatic_set():
    rs = [
        repo("old", pushed="2026-01-01T00:00:00Z"),
        repo("new", pushed="2026-12-20T00:00:00Z"),
        repo("archived", archived=True),
        repo("no-ci", actions=False),
        repo("unknown", actions=None),
        repo("excluded"),
    ]
    chosen = repos.automatic_set(rs, exclude=["me/excluded", "me/gone"])
    assert [r.full_name for r in chosen] == ["me/new", "me/old"]


def test_names_and_validation():
    r = repo("x")
    assert (r.owner, r.name) == ("me", "x")
    assert repos.valid_name("me/x.y_z-1") and not repos.valid_name("me") and not repos.valid_name("me/../x")
    assert not repos.valid_name("a/b/c") and not repos.valid_name("")
    assert repos.exclusions(["me/a", 3, "", "bad"]) == {"me/a"}
    assert repos.exclusions(None) == set()
    assert repos.exclusions("me/a") == set()
