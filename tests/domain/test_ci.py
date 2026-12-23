from github_monitor.domain import ci
from github_monitor.domain.ci import Run


def run(
    sha,
    status="completed",
    conclusion="success",
    path=".github/workflows/test.yml",
    n=1,
    updated="2026-12-22T10:00:00Z",
):
    return Run(
        n, sha, status, conclusion, f"https://github.com/me/r/actions/runs/{n}", path, "2026-12-22T09:00:00Z", updated
    )


def test_no_runs_is_none():
    s = ci.summarise([])
    assert s.state == ci.NONE and s.url == ""


def test_success():
    s = ci.summarise([run("b"), run("a", conclusion="failure")])
    assert s.state == ci.PASS and s.url.endswith("/1") and s.finished_at == "2026-12-22T10:00:00Z"


def test_skipped_runs_of_the_newest_commit_fall_back_to_the_next_commit():
    s = ci.summarise([run("b", conclusion="skipped", n=3), run("a", conclusion="failure", n=2)])
    assert s.state == ci.FAIL and s.url.endswith("/2")


def test_failure_beats_running_beats_success():
    runs = [run("a", n=1), run("a", status="in_progress", conclusion=None, n=2), run("a", conclusion="timed_out", n=3)]
    s = ci.summarise(runs)
    assert s.state == ci.FAIL and s.url.endswith("/3")
    s = ci.summarise(runs[:2])
    assert s.state == ci.RUNNING and s.url.endswith("/2") and s.finished_at == ""


def test_ignored_conclusions():
    for c in ("cancelled", "skipped", "neutral", "stale"):
        assert ci.summarise([run("a", conclusion=c)]).state == ci.NONE
    for c in ("failure", "timed_out", "startup_failure", "action_required"):
        assert ci.summarise([run("a", conclusion=c)]).state == ci.FAIL
    for s in ("queued", "in_progress", "waiting", "requested", "pending"):
        assert ci.summarise([run("a", status=s, conclusion=None)]).state == ci.RUNNING


def test_workflow_filter_by_file_name():
    runs = [run("a", conclusion="failure", path=".github/workflows/build.yml", n=1), run("a", n=2)]
    assert ci.summarise(runs, workflow="test.yml").state == ci.PASS
    assert ci.summarise(runs, workflow="build.yml").state == ci.FAIL
    assert ci.summarise(runs, workflow=".github/workflows/build.yml").state == ci.FAIL
    assert ci.summarise(runs, workflow="other.yml").state == ci.NONE


def test_worst_of_many_summaries():
    p, f, r, n = (ci.CiSummary(s) for s in (ci.PASS, ci.FAIL, ci.RUNNING, ci.NONE))
    assert ci.worst([p, r, n]) == ci.RUNNING and ci.worst([p, f, r]) == ci.FAIL and ci.worst([n]) == ci.NONE
    assert ci.worst([]) == ci.NONE


# --- review #1: runs of pull requests from forks must not count for the repository's branch ---
def pr_run(sha="f", conclusion="action_required", event="pull_request", head_repo="stranger/fork", n=9):
    return Run(n, sha, "completed", conclusion, f"https://github.com/me/r/actions/runs/{n}", ".github/workflows/t.yml",
               "2026-12-22T11:00:00Z", "2026-12-22T11:00:00Z", event, head_repo)  # fmt: skip


def test_a_fork_pull_request_from_its_main_does_not_count():
    runs = [pr_run(), run("a", n=1)]
    s = ci.summarise(runs, repo="me/r")
    assert s.state == ci.PASS and s.url.endswith("/1")


def test_pull_request_events_and_other_head_repositories_are_ignored():
    for event in ("pull_request", "pull_request_target", "pull_request_review", "pull_request_review_comment"):
        assert ci.summarise([pr_run(event=event, head_repo="me/r", conclusion="failure")], repo="me/r").state == ci.NONE
    assert ci.summarise([pr_run(event="push", head_repo="other/r", conclusion="failure")], repo="me/r").state == ci.NONE
    assert ci.summarise([pr_run(event="push", head_repo="me/r", conclusion="failure")], repo="me/r").state == ci.FAIL
    assert ci.summarise([pr_run(event="schedule", head_repo="", conclusion="failure")], repo="me/r").state == ci.FAIL
    assert ci.summarise([pr_run(event="push", head_repo="ME/R", conclusion="failure")], repo="me/r").state == ci.FAIL
