from github_monitor.adapters.streamdock.settings import Settings


def test_defaults():
    s = Settings.parse(None)
    assert s == Settings() and s.theme == "mono" and s.latest and s.mode == "review" and s.min_severity == "high"


def test_validation():
    s = Settings.parse({
        "theme": "neon", "repo": "me/x", "branch": "release/1.0", "workflow": ".github/workflows/test.yml",
        "alias": "a" * 40, "showPrivate": "true", "exclude": ["me/a", "bad", 3], "aliases": "me/a = A",
        "mode": "assigned", "showTitles": True, "minSeverity": "MODERATE", "showCounts": "on", "which": "all",
        "pattern": "*.zip",
    })  # fmt: skip
    assert (s.theme, s.repo, s.branch, s.workflow) == ("neon", "me/x", "release/1.0", "test.yml")
    assert len(s.alias) == 24 and s.show_private and s.exclude == {"me/a"} and s.aliases == {"me/a": "A"}
    assert (s.mode, s.show_titles, s.min_severity, s.show_counts, s.latest, s.pattern) == (
        "assigned",
        True,
        "medium",
        True,
        False,
        "*.zip",
    )
    bad = Settings.parse({"theme": "pink", "repo": "../x", "branch": "a..b", "workflow": "x y", "mode": "?",
                          "minSeverity": "?", "showPrivate": 1})  # fmt: skip
    assert (bad.theme, bad.repo, bad.branch, bad.workflow, bad.mode, bad.min_severity, bad.show_private) == (
        "mono",
        "",
        "",
        "",
        "review",
        "high",
        False,
    )
