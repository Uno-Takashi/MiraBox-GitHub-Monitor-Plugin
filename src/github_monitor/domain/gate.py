"""The request gate: the only allow-list of what the plugin may send (constitution, principle I).

Every HTTP request is checked here before it leaves the process: its method, its destination (`API`: the GitHub
API base; `STATUS`: githubstatus.com) and its path (without the query string). GraphQL goes to `POST /graphql`
and must be a query document: a document with a `mutation` or `subscription` operation is refused. The table is
the one in specs/001-github-monitor/contracts/github.md; tests/test_gate_contract.py keeps the two the same.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from .errors import RequestRefused

API = "api"
STATUS = "status"

# An owner or repository name: letters, digits, ".", "_" and "-", but never "." or ".." alone.
SEGMENT = r"(?!\.{1,2}(?:/|$))[A-Za-z0-9._-]+"


@dataclass(frozen=True)
class Rule:
    method: str
    destination: str
    template: str
    pattern: re.Pattern = field(compare=False, repr=False, default=None)  # type: ignore[assignment]

    def __post_init__(self) -> None:
        regex = re.escape(self.template).replace(r"\{owner\}", SEGMENT).replace(r"\{repo\}", SEGMENT)
        object.__setattr__(self, "pattern", re.compile(regex))

    def matches(self, method: str, destination: str, path: str) -> bool:
        return method == self.method and destination == self.destination and bool(self.pattern.fullmatch(path))


ALLOWED: tuple[Rule, ...] = (
    Rule("GET", API, "/user"),
    Rule("GET", API, "/user/repos"),
    Rule("GET", API, "/repos/{owner}/{repo}/actions/workflows"),
    Rule("GET", API, "/repos/{owner}/{repo}/actions/runs"),
    Rule("GET", API, "/repos/{owner}/{repo}/releases"),
    Rule("GET", API, "/repos/{owner}/{repo}/releases/latest"),
    Rule("GET", API, "/rate_limit"),
    Rule("POST", API, "/graphql"),
    Rule("GET", STATUS, "/api/v2/status.json"),
    Rule("GET", STATUS, "/api/v2/components.json"),
)

_STRINGS = re.compile(r'"""[\s\S]*?"""|"(?:\\.|[^"\\])*"')
_COMMENTS = re.compile(r"#[^\n]*")
_FORBIDDEN = re.compile(r"\b(mutation|subscription)\b")


def check_graphql(document: str | None) -> None:
    """Refuse anything but a GraphQL query document."""
    if not document or not document.strip():
        raise RequestRefused("GraphQL needs a query document")
    bare = _COMMENTS.sub(" ", _STRINGS.sub('""', document))
    if _FORBIDDEN.search(bare):
        raise RequestRefused("GraphQL mutations and subscriptions are never sent")
    if not re.match(r"\s*(query\b|\{)", bare):
        raise RequestRefused("GraphQL documents must be queries")


def check(method: str, destination: str, path: str, graphql: str | None = None) -> None:
    """Raise `RequestRefused` unless the request is on the allow-list."""
    if not any(rule.matches(method, destination, path) for rule in ALLOWED):
        raise RequestRefused(f"not on the allow-list: {method} {destination} {path}")
    if (method, path) == ("POST", "/graphql"):
        check_graphql(graphql)
