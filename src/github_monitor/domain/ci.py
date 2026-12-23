"""A repository's CI state from its workflow runs (research.md, plan decision 6).

The newest commit (`head_sha`) that has counted runs decides: a failed run makes it "fail", else a queued or running
run makes it "running", else a successful run makes it "pass". Cancelled, skipped, neutral and stale runs do not
count (a skipped helper workflow was the newest run in the feasibility probe). No counted run at all: "none".

Runs of pull requests do not count for the branch: the runs API's `branch` filter matches `head_branch`, which for a
pull request from a fork is the fork's branch name (a first-time contributor's PR from its own `main` waits for
approval as `action_required`), and `exclude_pull_requests` only empties the runs' `pull_requests` lists. So a run
counts only when its event is not a pull request event and, when GitHub names it, its head repository is the
repository itself.
"""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from dataclasses import dataclass

PASS = "pass"
FAIL = "fail"
RUNNING = "running"
NONE = "none"

FAILED = frozenset({"failure", "timed_out", "startup_failure", "action_required"})
IGNORED = frozenset({"cancelled", "skipped", "neutral", "stale"})
ACTIVE = frozenset({"queued", "in_progress", "waiting", "requested", "pending"})
PULL_REQUEST_EVENTS = frozenset({"pull_request", "pull_request_target", "pull_request_review",
                                 "pull_request_review_comment"})  # fmt: skip
_RANK = {NONE: 0, PASS: 1, RUNNING: 2, FAIL: 3}


@dataclass(frozen=True)
class Run:
    id: int
    head_sha: str
    status: str
    conclusion: str | None
    html_url: str
    path: str  # the workflow file, ".github/workflows/test.yml"
    created_at: str
    updated_at: str
    event: str = ""  # push, schedule, workflow_dispatch, pull_request, ...
    head_repo: str = ""  # "owner/name" of the head repository ("" when GitHub does not say)


@dataclass(frozen=True)
class CiSummary:
    state: str = NONE
    url: str = ""  # the run to open: the failing one, else the running one, else the newest successful one
    finished_at: str = ""  # ISO time the deciding run finished ("" while running)


def _state(run: Run) -> str | None:
    if run.status in ACTIVE:
        return RUNNING
    if run.conclusion in FAILED:
        return FAIL
    if run.conclusion == "success":
        return PASS
    return None  # ignored (cancelled, skipped, neutral, stale) or unknown


def _workflow_matches(run: Run, workflow: str) -> bool:
    if not workflow:
        return True
    return run.path == workflow or run.path.rpartition("/")[2] == workflow


def belongs(run: Run, repo: str) -> bool:
    """Whether a run is one of the repository's own branch runs (not a pull request's, not a fork's)."""
    if run.event in PULL_REQUEST_EVENTS:
        return False
    return not (repo and run.head_repo and run.head_repo.lower() != repo.lower())


def summarise(runs: Sequence[Run], workflow: str = "", repo: str = "") -> CiSummary:
    """The CI state of the newest commit with counted runs (runs newest first, as GitHub lists them)."""
    shas: list[str] = []
    by_sha: dict[str, list[tuple[str, Run]]] = {}
    for run in runs:
        if not _workflow_matches(run, workflow) or not belongs(run, repo):
            continue
        state = _state(run)
        if state is None:
            continue
        if run.head_sha not in by_sha:
            shas.append(run.head_sha)
            by_sha[run.head_sha] = []
        by_sha[run.head_sha].append((state, run))
    if not shas:
        return CiSummary()
    counted = by_sha[shas[0]]
    state, deciding = max(counted, key=lambda item: _RANK[item[0]])
    return CiSummary(state, deciding.html_url, "" if state == RUNNING else deciding.updated_at)


def worst(summaries: Iterable[CiSummary]) -> str:
    return max((s.state for s in summaries), key=lambda s: _RANK[s], default=NONE)
