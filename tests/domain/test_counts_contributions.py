import pytest

from github_monitor.domain import contributions, counts
from github_monitor.domain.contributions import Day


def test_count_modes():
    assert counts.query("review", "me") == "is:open is:pr review-requested:@me archived:false"
    assert counts.query("dependabot", "me") == "is:open is:pr author:app/dependabot user:me archived:false"
    assert counts.query("open", "me") == "is:open is:pr user:me archived:false"
    assert counts.query("assigned", "me") == "is:open is:issue assignee:@me archived:false"
    assert counts.query("repo-issues", "me", "me/x") == "is:open is:issue repo:me/x"
    assert counts.query("nonsense", "me") == counts.query("review", "me")
    assert counts.MODES["review"].kind == "pullrequests" and counts.MODES["assigned"].kind == "issues"
    assert counts.MODES["review"].caption == "to review"
    assert counts.needs_login("open") and not counts.needs_login("review")
    with pytest.raises(ValueError):
        counts.query("repo-issues", "me", "")


def weeks(counts_by_day):
    days = [Day(f"2026-12-{i + 1:02d}", c, min(c, 4), i % 7) for i, c in enumerate(counts_by_day)]
    return [days[i : i + 7] for i in range(0, len(days), 7)]


def test_streak_counts_today_when_there_is_a_contribution():
    w = weeks([0, 1, 2, 3])
    assert contributions.streak(w) == 3 and contributions.today(w) == 3


def test_streak_without_a_contribution_today_counts_to_yesterday():
    w = weeks([1, 1, 0, 1, 2, 0])
    assert contributions.streak(w) == 2 and contributions.today(w) == 0


def test_empty_calendar():
    assert contributions.streak([]) == 0 and contributions.today([]) == 0 and contributions.max_offset([]) == 0


def test_the_heatmap_window():
    w = weeks(list(range(7 * 20)))
    assert contributions.max_offset(w) == 4
    grid = contributions.window(w, offset=0)
    assert len(grid) == 16 and all(len(col) == 7 for col in grid)
    assert grid[-1][-1] == 4 and grid[0][0] == 4
    older = contributions.window(w, offset=4)
    assert older[0][0] == 0
    assert contributions.window(w, offset=99) == older
    partial = weeks([1, 2, 3])
    grid = contributions.window(partial, offset=0)
    assert grid[-1][:3] == [1, 2, 3] and grid[-1][3] is None and grid[0] == [None] * 7
    assert contributions.clamp_offset(w, -3) == 0 and contributions.clamp_offset(w, 9) == 4
