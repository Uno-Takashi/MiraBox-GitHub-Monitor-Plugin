import pytest

from github_monitor.adapters.simulator.github import LOGIN, SimulatedGitHub, scenario
from github_monitor.domain import ci
from github_monitor.domain.errors import NoAccess, Offline, RateLimited, TokenRejected


def test_scenario_names():
    assert scenario(None) is None and scenario("0") is None and scenario("off") is None
    assert scenario("1") == "normal" and scenario("Token") == "token"
    with pytest.raises(ValueError):
        scenario("nope")


def test_the_normal_scenario_covers_every_reading():
    g = SimulatedGitHub(clock=lambda: 1_800_000_000.0)
    assert g.viewer().login == LOGIN and g.account_state().expires_at
    names = [r.full_name for r in g.repositories()]
    assert (
        f"{LOGIN}/my-plugin" in names and g.uses_actions(f"{LOGIN}/my-plugin") and not g.uses_actions(f"{LOGIN}/notes")
    )
    states = {n: ci.summarise(g.runs(f"{LOGIN}/{n}", "main")).state for n in ("my-plugin", "web-app", "cli-tool")}
    assert states == {"my-plugin": ci.PASS, "web-app": ci.FAIL, "cli-tool": ci.RUNNING}
    assert g.runs(f"{LOGIN}/notes", "main") == []
    with pytest.raises(NoAccess):
        g.runs("someone/else", "main")
    assert g.search_counts({"a": "review-requested:@me", "b": "nothing"}) == {"a": 3, "b": 0}
    assert len(g.pull_requests("x", first=2)) == 2
    assert g.repository_counts()[f"{LOGIN}/cli-tool"].open_alerts is None
    al = g.alerts([f"{LOGIN}/my-plugin", f"{LOGIN}/cli-tool", f"{LOGIN}/dotfiles"])
    assert al[f"{LOGIN}/cli-tool"] is None and al[f"{LOGIN}/my-plugin"].counts["critical"] == 1
    assert al[f"{LOGIN}/dotfiles"].counts == {}
    weeks = g.contributions()
    assert len(weeks) == 53 and weeks[-1][-1].date == "2027-01-15" and weeks[-1][0].weekday == 0
    assert g.release(f"{LOGIN}/my-plugin", True).assets and len(g.release(f"{LOGIN}/my-plugin", False).assets) == 3
    assert g.release(f"{LOGIN}/notes", True) is None
    assert {b.resource for b in g.rate_limit()} == {"core", "graphql"}
    assert g.status().component == "Actions"


@pytest.mark.parametrize(
    ("name", "error"), [("offline", Offline), ("ratelimit", RateLimited), ("token", TokenRejected)]
)
def test_failing_scenarios(name, error):
    g = SimulatedGitHub(name)
    with pytest.raises(error):
        g.repositories()
    if name == "offline":
        with pytest.raises(Offline):
            g.status()
    else:
        assert g.status().indicator == "minor"
