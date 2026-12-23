"""The contribution calendar (spec story 6). Days follow GitHub's days for the account: the last day of the calendar
is "today"; a day without a contribution yet does not break the streak until it is over."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

WINDOW = 16  # weeks on the knob's heatmap


@dataclass(frozen=True)
class Day:
    date: str  # "YYYY-MM-DD"
    count: int
    level: int  # 0 to 4 (GitHub's quartiles)
    weekday: int  # 0 = Sunday


Weeks = Sequence[Sequence[Day]]


def _days(weeks: Weeks) -> list[Day]:
    return [d for week in weeks for d in week]


def today(weeks: Weeks) -> int:
    days = _days(weeks)
    return days[-1].count if days else 0


def streak(weeks: Weeks) -> int:
    days = _days(weeks)
    i = len(days) - 1
    if i >= 0 and days[i].count == 0:
        i -= 1  # today is not over
    n = 0
    while i >= 0 and days[i].count > 0:
        n += 1
        i -= 1
    return n


def max_offset(weeks: Weeks) -> int:
    return max(0, len(weeks) - WINDOW)


def clamp_offset(weeks: Weeks, offset: int) -> int:
    return min(max(0, offset), max_offset(weeks))


def window(weeks: Weeks, offset: int) -> list[list[int | None]]:
    """WINDOW columns (weeks, oldest first) of 7 levels (Sunday first; None where there is no day), ending `offset`
    weeks before the newest week."""
    offset = clamp_offset(weeks, offset)
    end = len(weeks) - offset
    shown = list(weeks[max(0, end - WINDOW) : end])
    grid: list[list[int | None]] = [[None] * 7 for _ in range(WINDOW - len(shown))]
    for week in shown:
        column: list[int | None] = [None] * 7
        for d in week:
            column[d.weekday % 7] = max(0, min(4, d.level))
        grid.append(column)
    return grid
