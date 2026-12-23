"""Short texts for 144x144 keys and 176x112 knob segments (ASCII only)."""

from __future__ import annotations

COUNT_CAP = 999


def count(n: int) -> str:
    """A count as drawn: "999+" above 999."""
    return f"{COUNT_CAP}+" if n > COUNT_CAP else str(n)


def compact(n: int) -> str:
    """Large numbers in a few characters: 950, 1.2k, 12k, 2.5M."""
    if n < 1000:
        return str(n)
    if n < 10_000:
        return f"{n / 1000:.1f}k"
    if n < 1_000_000:
        return f"{n // 1000}k"
    return f"{n / 1_000_000:.1f}M"


def age(seconds: float | None) -> str:
    """How long ago: "now", "5m", "3h", "2d" ("" when unknown)."""
    if seconds is None:
        return ""
    if seconds < 60:
        return "now"
    if seconds < 3600:
        return f"{int(seconds // 60)}m"
    if seconds < 86400:
        return f"{int(seconds // 3600)}h"
    return f"{int(seconds // 86400)}d"
