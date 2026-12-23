"""Release downloads (spec story 8): only assets whose names match the user's patterns count."""

from __future__ import annotations

import fnmatch
from collections.abc import Iterable
from dataclasses import dataclass


@dataclass(frozen=True)
class Asset:
    name: str
    downloads: int


def patterns(text: str) -> list[str]:
    return [p.strip().lower() for p in (text or "").split(",") if p.strip()]


def downloads(assets: Iterable[Asset], pattern: str) -> int:
    """The sum of the download counts of the matching assets ("" or only commas: every asset)."""
    wanted = patterns(pattern)
    return sum(a.downloads for a in assets if not wanted or any(fnmatch.fnmatchcase(a.name.lower(), p) for p in wanted))


@dataclass(frozen=True)
class ReleaseInfo:
    url: str  # the page to open
    assets: tuple[Asset, ...]
