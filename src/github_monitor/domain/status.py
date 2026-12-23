"""GitHub's platform status from githubstatus.com (spec story 10)."""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass

LEVELS = {"none": 0, "minor": 1, "maintenance": 1, "major": 2, "critical": 3}
WORDS = {"none": "OK", "minor": "MINOR", "maintenance": "MAINT", "major": "MAJOR", "critical": "CRITICAL"}
_COMPONENT_RANK = {"operational": 0, "under_maintenance": 1, "degraded_performance": 2, "partial_outage": 3,
                   "major_outage": 4}  # fmt: skip


@dataclass(frozen=True)
class PlatformStatus:
    indicator: str  # none, minor, major, critical (maintenance)
    description: str
    component: str = ""  # the most affected component when not operational


def level(indicator: str) -> int:
    return LEVELS.get(indicator, 1)


def worst_component(components: Iterable[Mapping]) -> str:
    worst, rank = "", 0
    for c in components:
        r = _COMPONENT_RANK.get(str(c.get("status", "")), 0)
        if r > rank:
            worst, rank = str(c.get("name", "")), r
    return worst
