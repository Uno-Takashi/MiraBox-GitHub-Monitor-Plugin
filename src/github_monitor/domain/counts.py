"""The count modes of the pull request and issue key (spec story 3): GitHub search queries."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Mode:
    id: str
    caption: str  # drawn under the number
    query: str  # GitHub search syntax; {login} and {repo} are filled in
    kind: str  # the search page: "pullrequests" or "issues"


MODES: dict[str, Mode] = {
    m.id: m
    for m in (
        Mode("review", "to review", "is:open is:pr review-requested:@me archived:false", "pullrequests"),
        Mode("mine", "my PRs", "is:open is:pr author:@me archived:false", "pullrequests"),
        Mode(
            "dependabot",
            "Dependabot",
            "is:open is:pr author:app/dependabot user:{login} archived:false",
            "pullrequests",
        ),
        Mode("open", "open PRs", "is:open is:pr user:{login} archived:false", "pullrequests"),
        Mode("assigned", "assigned", "is:open is:issue assignee:@me archived:false", "issues"),
        Mode("repo-issues", "issues", "is:open is:issue repo:{repo}", "issues"),
    )
}
DEFAULT = "review"


def mode(mode_id: str) -> Mode:
    return MODES.get(mode_id, MODES[DEFAULT])


def needs_login(mode_id: str) -> bool:
    return "{login}" in mode(mode_id).query


def query(mode_id: str, login: str, repo: str = "") -> str:
    m = mode(mode_id)
    if "{repo}" in m.query and not repo:
        raise ValueError("this mode needs a repository")
    return m.query.format(login=login, repo=repo)
