# Tasks: GitHub Monitor

**Input**: [spec.md](./spec.md), [plan.md](./plan.md), [research.md](./research.md), [data-model.md](./data-model.md),
[contracts/](./contracts/), [design.md](./design.md), [quickstart.md](./quickstart.md)

**Status (2026-12-23)**: T001-T071 and T075-T094 done (518 tests, 98 % branch coverage, ruff clean); T072-T074 need the
user.

**Tests**: required (constitution principle IV, FR-024): in every phase the test tasks come first and must fail
before the code they cover exists. All tests run without network, GitHub or Stream Dock.

Format: `- [x] T001 [P] [US1] description with file path`; `[P]` = can run in parallel (different files, no
dependency). Skill steps in brackets: [S6] = step 6 of the Stream Dock skill.

## Phase 1: Setup (Shared Infrastructure)

- [x] T001 [S6] Project files: `pyproject.toml` (Python 3.12, websocket-client, Pillow, keyring, certifi; dev: pytest, pytest-cov, ruff, websockets, PyInstaller; uv `exclude-newer = "1 day"`; coverage gate 90 %), `uv.lock`, `.gitignore`
- [x] T002 [S6] Plugin folder `com.unotakashi.githubmonitor.sdPlugin/manifest.json` with the 10 actions and their controllers (data-model.md)
- [x] T003 [S6] [P] `design/final/` from `design/tools/make_final.py`; `scripts/export_icons.py` (headless Chrome) writes the manifest images and `static/img/glyph-*.png`
- [x] T004 [S6] Package skeleton `src/github_monitor/` (`__init__.py`, `_version.py`, `domain/`, `application/`, `adapters/`), entry `main.py`; `THIRD_PARTY_NOTICES.md` with the MiraboxSpace SDK notice
- [x] T005 [S6] `node <skill>/scripts/check-plugin.mjs com.unotakashi.githubmonitor.sdPlugin` reports no errors (after T030)

## Phase 2: Foundational (Blocking Prerequisites)

Tests first:

- [x] T006 [P] [S13] `tests/test_architecture.py`: the dependency rule (domain pure; application imports only the domain; render imports neither; GitHub and credentials adapters do not import Stream Dock or render)
- [x] T007 [P] [S8] `tests/domain/test_gate.py`: every allowed request passes; other methods, paths, destinations and GraphQL documents with `mutation` / `subscription` are refused
- [x] T008 [P] [S8] `tests/test_gate_contract.py`: the gate's allow-list equals the table in `contracts/github.md`
- [x] T009 [P] [S8] `tests/domain/test_errors_budget_text.py`: error kinds, budget slow-down and expiry days, ages and compact numbers
- [x] T010 [P] [S8] `tests/adapters/github/test_transport.py` against a local fake server (`tests/fakes/github_server.py`): headers, the token only on the API base, ETag 304 reuse, error mapping (401, 403/429 rate limit with reset, 403, 404, 5xx, timeout), budget and expiry headers, the gate refusing before any I/O, the HTTPS rule for base URLs, one request at a time
- [x] T011 [P] [S8] `tests/adapters/credentials/test_stores.py`: environment, keyring (a fake keyring backend), file and chain lookup; save only to keyring; the token never in logs
- [x] T012 [P] [S8] `tests/application/test_monitor.py`: shared pollers, fastest interval, stop when unsubscribed, loading / ok / offline / rate-limited / token / setup / no-access feeds, back-off, waiting for the reset, slow-down below 20 %, token change restarts, a wall-clock jump (sleep) reads at once, a raising subscriber is skipped (fake clock and runner)
- [x] T013 [P] [S8] `tests/application/test_account.py`: connect verifies with the viewer read before saving; a rejected token is not saved; disconnect clears
- [x] T014 [P] [S7] `tests/adapters/streamdock/test_runtime.py`: registration, dispatch, unknown actions, a raising handler does not drop the connection
- [x] T015 [P] [S12] `tests/adapters/render/test_pictures.py`: sizes per controller, every theme and state renders, deterministic bytes, long text fits, glyph tinting and the glow only in neon

Implementation:

- [x] T016 [S13] `src/github_monitor/domain/errors.py`, `budget.py`, `text.py`, `privacy.py`
- [x] T017 [S8] `src/github_monitor/domain/gate.py` (the allow-list of `contracts/github.md`)
- [x] T018 [S8] `src/github_monitor/application/ports.py` (GitHub, StatusPage, TokenStore, Browser, Clock, Log, TaskRunner)
- [x] T019 [S8] `src/github_monitor/adapters/github/transport.py` (urllib, certifi, lock, ETags, gate, errors, budget)
- [x] T020 [S8] `src/github_monitor/adapters/credentials/` (env, keyring, file, chain, memory)
- [x] T021 [S8] `src/github_monitor/application/monitor.py` (Poller, PollerRegistry, Feed) and `account.py`
- [x] T022 [S7] `src/github_monitor/adapters/streamdock/runtime/` (plugin, action, logger, timer; derived from the MiraboxSpace SDK, as in the user's System Monitor plugin)
- [x] T023 [S12] `src/github_monitor/adapters/render/` (themes mono / neon / status, glyph cache keyed on path and mtime, key face B, data URLs)
- [x] T024 [S8] `src/github_monitor/adapters/simulator/github.py` (invented data, every state reachable)
- [x] T025 [S8] `src/github_monitor/adapters/system/` (browser, clock)
- [x] T026 [S9] `src/github_monitor/adapters/streamdock/actions/base.py` (subscribe on appear, leave on disappear, redraw only on change, open pages on release) and `settings.py`
- [x] T027 [S11] `src/github_monitor/adapters/streamdock/inspector.py`: `account`, `connect`, `disconnect`, `repos` answers (tests in `tests/adapters/streamdock/test_inspector.py` first)
- [x] T028 [S7] `src/github_monitor/main.py` composition root (simulator with `GITHUB_MONITOR_SIMULATOR=1`); `tests/test_composition.py` first
- [x] T029 [S11] `com.unotakashi.githubmonitor.sdPlugin/propertyInspector/` (`index.html`, `pi.js`, `pi.css`): token field (password, cleared after Connect), account line, rows per action, repository lists from `repos`
- [x] T030 [S7] `GITHUB_MONITOR_SIMULATOR=1 node <skill>/scripts/fake-streamdock.mjs --plugin-dir com.unotakashi.githubmonitor.sdPlugin -- uv run --frozen python main.py` passes

**Checkpoint**: the plugin registers and draws `--` / SET UP for every action.

## Phase 3: User Story 1 - CI status of one repository on a key (P1) MVP

- [x] T031 [P] [US1] `tests/domain/test_ci.py`: newest commit with counted runs, failure beats running beats success, skipped / neutral / cancelled ignored, no runs = none, the URL to open
- [x] T032 [P] [US1] `tests/adapters/github/test_gateway.py`: runs parsed from the fake server, the workflow filter by file name, the branch parameter
- [x] T033 [P] [US1] `tests/adapters/streamdock/test_actions.py` (US1): SET UP without a token (no request; the press opens the token help), PASS / FAIL / RUN pictures, 10 s interval while running, the press opens the failing run, private names hidden, alias, "no access"
- [x] T034 [US1] `src/github_monitor/domain/ci.py`, the runs read in `adapters/github/gateway.py`, the `runs` feed in `application/feeds.py`
- [x] T035 [US1] `src/github_monitor/adapters/streamdock/actions/ci.py` and its presenter in `adapters/streamdock/presenter.py`
- [x] T036 [US1] Property inspector rows for ci (repo, branch, workflow, alias, showPrivate, theme)

## Phase 4: User Story 2 - CI overview (P2)

- [x] T037 [P] [US2] `tests/domain/test_repos.py`: the automatic set (owned, not archived, uses Actions, not excluded), sorting by last push
- [x] T038 [P] [US2] `tests/adapters/github/test_gateway.py`: repository pages, the workflows count
- [x] T039 [P] [US2] `tests/adapters/streamdock/test_actions.py` (US2): "2 failing / 1 running", "all passing", exclusions, the press opens the first failing run
- [x] T040 [US2] `domain/repos.py`, repositories and workflows reads, the `repos` and `overview` feeds
- [x] T041 [US2] `adapters/streamdock/actions/overview.py`, presenter, property inspector rows (exclude, theme)

## Phase 5: User Story 3 - Pull request and issue counts (P2)

- [x] T042 [P] [US3] `tests/domain/test_counts_contributions.py`: queries per mode, "999+", the page to open
- [x] T043 [P] [US3] `tests/adapters/github/test_gateway.py`: the search counts document (aliases, variables), partial errors
- [x] T044 [P] [US3] `tests/adapters/streamdock/test_actions.py` (US3)
- [x] T045 [US3] `domain/counts.py`, `adapters/github/queries.py` (SEARCH_COUNTS), the counts read and feed
- [x] T046 [US3] `adapters/streamdock/actions/counts.py`, presenter, property inspector rows (mode, repo, alias, showPrivate, theme)

## Phase 6: User Story 4 - Repository browser knob (P2)

- [x] T047 [P] [US4] `tests/adapters/streamdock/test_actions.py` (US4): turning stops at the ends, fast turns redraw once, the press opens Actions, private names hidden, aliases, counts with alerts as "!" or "n/a"
- [x] T048 [P] [US4] `tests/adapters/render/test_pictures.py` (layout A in every state)
- [x] T049 [US4] REPOSITORY_COUNTS query and read, the `repo-counts` feed, `adapters/streamdock/actions/repos.py`, layout A in `render/`, property inspector rows (exclude, aliases, showPrivate, theme)

## Phase 7: User Story 5 - Pull request queue knob (P3)

- [x] T050 [P] [US5] `tests/adapters/streamdock/test_actions.py` (US5): titles off by default, empty queue, checks unknown when the token cannot read them, turning and pressing
- [x] T051 [US5] PULL_REQUEST_QUEUE query and read, the `queue` feed, `actions/queue.py`, layout C, property inspector rows (mode, showTitles, aliases, showPrivate, theme)

## Phase 8: User Story 6 - Contributions (P3)

- [x] T052 [P] [US6] `tests/domain/test_counts_contributions.py`: streak with and without a contribution today, the 16-week window, scrolling limits
- [x] T053 [P] [US6] `tests/adapters/streamdock/test_actions.py` (US6): key streak, knob heatmap, scrolling, the press opens the profile
- [x] T054 [US6] `domain/contributions.py`, CONTRIBUTIONS query and read, the feed, `actions/contributions.py`, layout D

## Phase 9: User Story 7 - Security alerts (P3)

- [x] T055 [P] [US7] `tests/domain/test_alerts_releases_status.py` and `tests/adapters/streamdock/test_actions.py` (US7): severity filter, the count hidden by default, "n/a" when alerts cannot be read
- [x] T056 [US7] `domain/alerts.py`, ALERTS query and read, the feed, `actions/alerts.py`, property inspector rows (repo, minSeverity, showCounts, exclude, alias, showPrivate, theme)

## Phase 10: User Story 8 - Release downloads (P3)

- [x] T057 [P] [US8] `tests/domain/test_alerts_releases_status.py` and `tests/adapters/streamdock/test_actions.py` (US8): patterns, latest or all, "no release"
- [x] T058 [US8] `domain/releases.py`, release reads, the feed, `actions/releases.py`, property inspector rows (repo, which, pattern, alias, showPrivate, theme)

## Phase 11: User Story 10 - GitHub platform status (P4)

- [x] T059 [P] [US10] `tests/adapters/github/test_gateway.py` (status page) and `tests/adapters/streamdock/test_actions.py` (US10): no token sent, works without a token, the worst component
- [x] T060 [US10] `domain/status.py`, `adapters/statuspage.py`, the feed, `actions/status.py`

## Phase 12: User Story 11 - Token and API budget (P4)

- [x] T061 [P] [US11] `tests/adapters/streamdock/test_actions.py` (US11): remaining share, expiry days, the expiry marker on other controls, slow-down
- [x] T062 [US11] the rate-limit read and feed, `actions/budget.py`

## Phase 13: Polish & Cross-Cutting Concerns

- [x] T063 [S13] `tests/e2e/test_e2e.py`: `main.py` between a fake Stream Dock and the fake GitHub server; registration, pictures of every action, a CI change, a knob turn, a press, only allow-listed requests, the token only in API requests
- [x] T064 [S13] `tests/test_privacy.py`: a canary token never reaches logs, messages, pictures or the property inspector answers (SC-003); no private name, title or login on any default picture (SC-004)
- [x] T065 [S13] `tests/test_versions.py`, `tests/test_plugin_folder.py` (manifest images exist at their sizes, glyphs present, the description says "Unofficial" and "not affiliated with GitHub", FR-025)
- [x] T066 [S12] `scripts/screenshots.py` and `docs/images/` (simulator, every action and theme); a test that they are current
- [x] T067 [S14] `main.spec` (one file, windowed on Windows, hidden imports incl. keyring backends), `scripts/licenses.py`, `scripts/package.py`, `scripts/exe_smoke.py`, `packaging/licenses/`; tests for packaging and licences
- [x] T068 [S15] `.github/workflows/` (test, build, release, ci, coverage; actions pinned to commit SHAs; attestations; a coverage comment), `.github/dependabot.yml`, issue and pull request templates; `tests/test_workflows.py`
- [x] T069 [S17] `.devcontainer/` (simulator), `.claude/skills/maintenance` and `.claude/skills/release`
- [x] T070 [S17] `README.md` (unofficial notice first, badges, install, token, every action's settings, screenshots, troubleshooting, untested), `docs/token.md` (the exact read-only permissions), `docs/development.md`, `docs/testing-macos.md`, `AGENTS.md`, `CLAUDE.md`, `CHANGELOG.md`, `CONTRIBUTING.md`, `SECURITY.md`, `THIRD_PARTY_NOTICES.md` with the bundled licences
- [x] T071 [S17] Spec Kit documents match the code (spec, research, plan, data-model, contracts, quickstart); `speckit-converge` (by hand) reports converged
- [ ] T072 [S14] Build the Windows binary and install it into MiraBox Stream Dock (only with the user's consent). Open: needs the user's consent and a Windows build (CI or the Windows `uv.exe`)
- [ ] T073 [S16] Check every story on the N4 Pro E with the user and a real fine-grained token; record the results in `research.md`. Open: needs the user, the device and the user's own token
- [ ] T074 [S15] Release v0.1.0 (only when the user asks). Open: not asked for; nothing is pushed

## Phase 14: Review fixes (PR #1, 2026-12-23)

Added after the independent review of pull request #1; tests first, each failing before its fix.

- [x] T075 [US1] Runs of pull request events and of another head repository (a fork's `main`) do not count for the branch; 50 runs per page (`domain/ci.py`, `adapters/github/gateway.py`; `tests/domain/test_ci.py`, `tests/adapters/github/test_gateway.py`, `tests/application/test_feeds.py`, `tests/adapters/streamdock/test_actions.py`)
- [x] T076 [US11] A rate limit blocks its resource (`core`, `graphql`) for every poller until the reset, from 403/429, `retry-after`, a spent budget and GraphQL `RATE_LIMITED` with the learnt reset (`adapters/github/transport.py`; `tests/adapters/github/test_transport.py`)
- [x] T077 The token's expiry is cleared by an answer without the header and forgotten with the token; verifying a candidate changes no shared state and the inspector answers with the candidate's expiry (`transport.py`, `gateway.py`, `application/feeds.py`, `inspector.py`)
- [x] T078 The API base may only be `https://api.github.com` or http on loopback (`transport.py`)
- [x] T079 Redirects are not followed, tested with two fake servers (`tests/adapters/github/test_transport.py`)
- [x] T080 Token characters are checked before any request; the inspector's jobs catch everything, answer with a generic error and log types only; header-encoding errors are offline without their text; credential-store calls run off the WebSocket thread; unexpected poller errors are named by type (`application/account.py`, `inspector.py`, `transport.py`, `application/monitor.py`)
- [x] T081 One repository-list read for concurrent readers; the ETag is looked up inside the request lock (`application/feeds.py`, `transport.py`)
- [x] T082 [US7] Dependabot alerts are paged beyond 100 per repository (`ALERTS_PAGE`; `adapters/github/queries.py`, `gateway.py`)
- [x] T083 "No token" is looked up again on each read; the documents say that no v1 endpoint sends `X-Poll-Interval` (constitution 1.0.1, plan, research) (`main.py`)

### Re-review of PR #1 (2026-12-23)

- [x] T084 [US11] The rate-limit block and the token are read inside the request lock, so requests already waiting see a block set meanwhile (`transport.py`; six concurrent pollers, one request)
- [x] T085 [US11] A reset time already past by this computer's clock blocks for 60 s, one hours away for at most an hour, in the transport and the pollers (`transport.py`, `application/monitor.py`)
- [x] T086 Answers to requests sent before a token change are not learnt: generation counters in the transport and the feeds (repository list, login)
- [x] T087 [US1] Only runs that count (not pull request or fork runs) make the CI key poll every 10 s (`application/feeds.py`)
- [x] T088 Pollers in SET UP look for a token every 60 s without any request (`application/monitor.py`)
- [x] T089 The token's expiry is cleared only by an answer of `GET /user` without the header (other endpoints are not relied on to send it); to confirm on the real service in T073
- [x] T090 Documents: plan (allowed base URLs), test counts, constitution 1.1.0

### Third review and the first CI builds (2026-12-23)

- [x] T091 Licence step: namespace packages (a PYMODULE whose source is "-", such as `jaraco`) bundle no file and are skipped; an unowned file is named with its table-of-contents entry; setuptools (pulled in only through version-guarded imports that never run on Python 3.12) is excluded from the build (`scripts/licenses.py`, `main.spec`)
- [x] T092 [US11] A poller's refresh (token change, wake from sleep) drops a read still running, so the old token's 401 cannot leave a key on TOKEN (`application/monitor.py`)
- [x] T093 [US11] `retry-after` is obeyed as given (at least 60 s, no upper cap); only `x-ratelimit-reset` is clamped (`transport.py`)
- [x] T094 The transport's generation is read before the token and carried to what is learnt from the answer (`/rate_limit` budgets, the GraphQL rate-limit block) (`transport.py`, `gateway.py`)

## Dependencies & Execution Order

- Setup (Phase 1) -> Foundational (Phase 2, blocks every story) -> stories in priority order: US1 (MVP), then US2,
  US3, US4 (US4 reuses the overview feed of US2), then US5 to US8, US10, US11 in any order -> Polish.
- In every phase the test tasks come first and fail before the implementation.
- T072 to T074 need the user (install consent, the device and a real token, the release decision).

### Parallel opportunities

- T006 to T015 (different test files); T031 to T033; the [P] test tasks of each story.
- Packaging and CI (T067, T068) can run beside the documents (T070) once the code is in place.
