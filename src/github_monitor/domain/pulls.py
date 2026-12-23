"""Pull requests in the queue (spec story 5)."""

from __future__ import annotations

from dataclasses import dataclass

from . import ci

REVIEW_WORDS = {
    "REVIEW_REQUIRED": "review required",
    "APPROVED": "approved",
    "CHANGES_REQUESTED": "changes requested",
    "": "no review yet",
}
CHECK_STATES = {"SUCCESS": ci.PASS, "FAILURE": ci.FAIL, "ERROR": ci.FAIL, "PENDING": ci.RUNNING,
                "EXPECTED": ci.RUNNING}  # fmt: skip
CHECK_WORDS = {ci.PASS: "checks passing", ci.FAIL: "checks failing", ci.RUNNING: "checks running", ci.NONE: "no checks"}


@dataclass(frozen=True)
class PullRequest:
    number: int
    repo: str  # "owner/name"
    private: bool
    title: str
    url: str
    draft: bool
    review: str  # REVIEW_REQUIRED, APPROVED, CHANGES_REQUESTED or ""
    checks: str  # ci.PASS / FAIL / RUNNING / NONE


def checks_state(rollup: str | None) -> str:
    return CHECK_STATES.get((rollup or "").upper(), ci.NONE)


def review_words(decision: str | None) -> str:
    return REVIEW_WORDS.get(decision or "", "no review yet")
