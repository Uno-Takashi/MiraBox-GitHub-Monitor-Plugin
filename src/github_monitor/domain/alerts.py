"""Dependabot alert severities (spec story 7). GraphQL says MODERATE where REST says medium."""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass, field

SEVERITIES = ("low", "medium", "high", "critical")
DEFAULT_MINIMUM = "high"
_ALIASES = {"moderate": "medium"}


@dataclass(frozen=True)
class AlertSummary:
    counts: dict[str, int] = field(default_factory=dict)


def normalise(severity: str) -> str | None:
    s = _ALIASES.get(severity.lower(), severity.lower())
    return s if s in SEVERITIES else None


def summary(severities: Iterable[str]) -> AlertSummary:
    counts: dict[str, int] = {}
    for raw in severities:
        s = normalise(raw)
        if s:
            counts[s] = counts.get(s, 0) + 1
    return AlertSummary(counts)


def merge(summaries: Iterable[AlertSummary]) -> AlertSummary:
    counts: dict[str, int] = {}
    for s in summaries:
        for k, v in s.counts.items():
            counts[k] = counts.get(k, 0) + v
    return AlertSummary(counts)


def _from(minimum: str) -> tuple[str, ...]:
    m = normalise(minimum) or DEFAULT_MINIMUM
    return SEVERITIES[SEVERITIES.index(m) :]


def at_or_above(s: AlertSummary, minimum: str) -> int:
    return sum(s.counts.get(k, 0) for k in _from(minimum))


def worst(s: AlertSummary, minimum: str) -> str | None:
    for k in reversed(_from(minimum)):
        if s.counts.get(k):
            return k
    return None
