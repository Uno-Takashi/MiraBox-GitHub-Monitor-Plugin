"""The user's repositories and the automatic set (spec FR-017): owned, not archived, using GitHub Actions, not
excluded by the user, newest push first."""

from __future__ import annotations

import re
from collections.abc import Iterable
from dataclasses import dataclass

_NAME = re.compile(r"(?!\.{1,2}/)[A-Za-z0-9._-]+/(?!\.{1,2}$)[A-Za-z0-9._-]+")


@dataclass(frozen=True)
class Repo:
    full_name: str  # "owner/name"
    private: bool
    archived: bool
    default_branch: str
    pushed_at: str  # ISO time ("" if never pushed)
    html_url: str
    uses_actions: bool | None = None  # None: not known yet

    @property
    def owner(self) -> str:
        return self.full_name.partition("/")[0]

    @property
    def name(self) -> str:
        return self.full_name.partition("/")[2]


def valid_name(name: str) -> bool:
    return bool(_NAME.fullmatch(name or ""))


def exclusions(value: object) -> set[str]:
    """The `exclude` setting: a list of "owner/name" strings (anything else is ignored)."""
    if not isinstance(value, list):
        return set()
    return {v for v in value if isinstance(v, str) and valid_name(v)}


def automatic_set(repos: Iterable[Repo], exclude: Iterable[str] = ()) -> list[Repo]:
    excluded = set(exclude)
    chosen = [r for r in repos if not r.archived and r.uses_actions and r.full_name not in excluded]
    return sorted(chosen, key=lambda r: r.pushed_at, reverse=True)


@dataclass(frozen=True)
class RepoCounts:
    open_prs: int
    open_issues: int
    open_alerts: int | None  # None: the token cannot read them
