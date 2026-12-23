"""An action's settings (data-model.md, "Settings"), parsed and validated. No setting ever holds the token."""

from __future__ import annotations

import re
from collections.abc import Mapping
from dataclasses import dataclass, field

from ...domain import alerts, counts, privacy
from ...domain.repos import exclusions, valid_name
from ..render import DEFAULT_THEME, THEMES

_BRANCH = re.compile(r"[A-Za-z0-9._/-]{1,200}")
_WORKFLOW = re.compile(r"[A-Za-z0-9._-]{1,100}")


def _bool(value: object) -> bool:
    return value is True or (isinstance(value, str) and value.lower() in ("true", "1", "on", "yes"))


def _str(value: object) -> str:
    return value.strip() if isinstance(value, str) else ""


@dataclass(frozen=True)
class Settings:
    theme: str = DEFAULT_THEME
    repo: str = ""
    branch: str = ""
    workflow: str = ""
    alias: str = ""
    show_private: bool = False
    exclude: frozenset[str] = frozenset()
    aliases: Mapping[str, str] = field(default_factory=dict)
    mode: str = counts.DEFAULT
    show_titles: bool = False
    min_severity: str = alerts.DEFAULT_MINIMUM
    show_counts: bool = False
    latest: bool = True
    pattern: str = ""

    @staticmethod
    def parse(raw: Mapping | None) -> Settings:
        s = raw if isinstance(raw, Mapping) else {}
        theme = _str(s.get("theme"))
        repo = _str(s.get("repo"))
        branch = _str(s.get("branch"))
        workflow = _str(s.get("workflow")).rpartition("/")[2]
        mode = _str(s.get("mode"))
        severity = alerts.normalise(_str(s.get("minSeverity")) or alerts.DEFAULT_MINIMUM) or alerts.DEFAULT_MINIMUM
        return Settings(
            theme=theme if theme in THEMES else DEFAULT_THEME,
            repo=repo if valid_name(repo) else "",
            branch=branch if _BRANCH.fullmatch(branch) and ".." not in branch else "",
            workflow=workflow if _WORKFLOW.fullmatch(workflow) else "",
            alias=_str(s.get("alias"))[: privacy.MAX_ALIAS],
            show_private=_bool(s.get("showPrivate")),
            exclude=frozenset(exclusions(s.get("exclude"))),
            aliases=privacy.parse_aliases(_str(s.get("aliases"))),
            mode=mode if mode in counts.MODES else counts.DEFAULT,
            show_titles=_bool(s.get("showTitles")),
            min_severity=severity,
            show_counts=_bool(s.get("showCounts")),
            latest=_str(s.get("which")) != "all",
            pattern=_str(s.get("pattern"))[:200],
        )
