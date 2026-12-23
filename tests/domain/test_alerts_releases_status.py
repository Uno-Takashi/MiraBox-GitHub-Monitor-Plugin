from github_monitor.domain import alerts, releases, status
from github_monitor.domain.releases import Asset


def test_alert_severities():
    s = alerts.summary(["HIGH", "MODERATE", "low", "critical", "high", "weird"])
    assert s.counts == {"low": 1, "medium": 1, "high": 2, "critical": 1}
    assert alerts.at_or_above(s, "high") == 3 and alerts.at_or_above(s, "low") == 5
    assert alerts.at_or_above(s, "nonsense") == 3
    assert alerts.worst(s, "high") == "critical"
    assert alerts.worst(alerts.summary(["low"]), "high") is None
    merged = alerts.merge([s, alerts.summary(["critical"])])
    assert merged.counts["critical"] == 2 and alerts.merge([]).counts == {}


def test_release_downloads():
    assets = [Asset("plugin.zip", 10), Asset("SHA256SUMS.txt", 9), Asset("Plugin-mac.ZIP", 1)]
    assert releases.downloads(assets, "") == 20
    assert releases.downloads(assets, "*.zip") == 11
    assert releases.downloads(assets, "*.zip, *.txt") == 20
    assert releases.downloads(assets, " , ") == 20
    assert releases.downloads([], "*.zip") == 0


def test_platform_status():
    assert status.level("none") == 0 and status.level("critical") == 3 and status.level("odd") == 1
    comps = [
        {"name": "Git Operations", "status": "operational"},
        {"name": "Actions", "status": "partial_outage"},
        {"name": "API Requests", "status": "degraded_performance"},
        {"name": "x"},
    ]
    assert status.worst_component(comps) == "Actions"
    assert status.worst_component([{"name": "a", "status": "operational"}]) == ""
    assert status.worst_component([]) == ""
    assert status.WORDS["major"] == "MAJOR"
