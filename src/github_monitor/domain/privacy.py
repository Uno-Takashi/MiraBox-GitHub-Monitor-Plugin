"""What a picture may show (constitution, principle III): private repository names, titles and alert counts appear
only when the user turned them on; an alias always replaces the name."""

from __future__ import annotations

MAX_ALIAS = 24
PRIVATE = "private"


def label(full_name: str, private: bool, alias: str = "", show_private: bool = False) -> str:
    """The name drawn for a repository: the alias, "private", or the name without the owner."""
    alias = (alias or "").strip()
    if alias:
        return alias[:MAX_ALIAS]
    if private and not show_private:
        return PRIVATE
    return full_name.rpartition("/")[2]


def title(text: str, show_titles: bool) -> str:
    return text if show_titles else ""


def parse_aliases(text: str | None) -> dict[str, str]:
    """`owner/name = alias` lines; malformed lines are ignored."""
    found: dict[str, str] = {}
    for line in (text or "").splitlines():
        name, sep, alias = line.partition("=")
        name, alias = name.strip(), alias.strip()
        if sep and "/" in name and alias:
            found[name] = alias[:MAX_ALIAS]
    return found
