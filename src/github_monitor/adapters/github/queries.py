"""The GraphQL documents the plugin sends: queries only (the request gate refuses anything else). Listed in
specs/001-github-monitor/contracts/github.md."""

from __future__ import annotations

from collections.abc import Sequence


def search_counts(n: int) -> str:
    """`n` counts in one query: aliases q0..q{n-1}, one String variable each (the search syntax)."""
    params = ", ".join(f"$q{i}: String!" for i in range(n))
    fields = " ".join(f"q{i}: search(query: $q{i}, type: ISSUE, first: 0) {{ issueCount }}" for i in range(n))
    return f"query SearchCounts({params}) {{ {fields} }}"


PULL_REQUEST_QUEUE = """query PullRequestQueue($q: String!, $first: Int!) {
  search(query: $q, type: ISSUE, first: $first) {
    nodes {
      ... on PullRequest {
        number title url isDraft reviewDecision
        repository { nameWithOwner isPrivate }
        commits(last: 1) { nodes { commit { statusCheckRollup { state } } } }
      }
    }
  }
}"""

REPOSITORY_COUNTS = """query RepositoryCounts($after: String) {
  viewer {
    repositories(first: 50, after: $after, ownerAffiliations: OWNER, orderBy: {field: PUSHED_AT, direction: DESC}) {
      nodes {
        nameWithOwner isPrivate isArchived
        pullRequests(states: OPEN) { totalCount }
        issues(states: OPEN) { totalCount }
        vulnerabilityAlerts(states: OPEN) { totalCount }
      }
      pageInfo { hasNextPage endCursor }
    }
  }
}"""

CONTRIBUTIONS = """query Contributions {
  viewer {
    contributionsCollection {
      contributionCalendar { weeks { contributionDays { date contributionCount contributionLevel weekday } } }
    }
  }
}"""


def alerts(n: int) -> str:
    """Open Dependabot alert severities of `n` repositories: aliases r0.., variables o0/n0 (owner, name)."""
    params = ", ".join(f"$o{i}: String!, $n{i}: String!" for i in range(n))
    fields = " ".join(
        f"r{i}: repository(owner: $o{i}, name: $n{i}) {{ vulnerabilityAlerts(states: OPEN, first: 100) "
        "{ totalCount nodes { securityVulnerability { severity } } pageInfo { hasNextPage endCursor } } }"
        for i in range(n)
    )
    return f"query Alerts({params}) {{ {fields} }}"


ALERTS_PAGE = """query AlertsPage($owner: String!, $name: String!, $after: String) {
  repository(owner: $owner, name: $name) {
    vulnerabilityAlerts(states: OPEN, first: 100, after: $after) {
      nodes { securityVulnerability { severity } }
      pageInfo { hasNextPage endCursor }
    }
  }
}"""

ALL_DOCUMENTS: Sequence[str] = (
    search_counts(2),
    PULL_REQUEST_QUEUE,
    REPOSITORY_COUNTS,
    CONTRIBUTIONS,
    alerts(2),
    ALERTS_PAGE,
)
