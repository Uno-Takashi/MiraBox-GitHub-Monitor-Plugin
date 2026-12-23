# Tasks: GitHub Monitor

**Input**: [spec.md](./spec.md), [plan.md](./plan.md), [research.md](./research.md), [data-model.md](./data-model.md),
[contracts/](./contracts/), [design.md](./design.md), [quickstart.md](./quickstart.md)

**Tests**: required (constitution principle IV, FR-024): in every phase the test tasks come first and must fail
before the code they cover exists. All tests run without network, GitHub or Stream Dock.

Format: `- [ ] T001 [P] [US1] description with file path`; `[P]` = can run in parallel (different files, no
dependency). Skill steps in brackets: [S6] = step 6 of the Stream Dock skill.

## Phase 1: Setup (Shared Infrastructure)

- [ ] T001 [S6] Project files: `pyproject.toml` (Python 3.12, websocket-client, Pillow, keyring, certifi; dev: pytest, pytest-cov, ruff, websockets, PyInstaller; uv `exclude-newer = "1 day"`; coverage gate 90 %), `uv.lock`, `.gitignore`
- [ ] T002 [S6] Plugin folder `com.unotakashi.githubmonitor.sdPlugin/manifest.json` with the 10 actions and their controllers (data-model.md)
- [ ] T003 [S6] [P] `design/final/` from `design/tools/make_final.py`; `scripts/export_icons.py` (headless Chrome) writes the manifest images and `static/img/glyph-*.png`
- [ ] T004 [S6] Package skeleton `src/github_monitor/` (`__init__.py`, `_version.py`, `domain/`, `application/`, `adapters/`), entry `main.py`; `THIRD_PARTY_NOTICES.md` with the MiraboxSpace SDK notice
- [ ] T005 [S6] `node <skill>/scripts/check-plugin.mjs com.unotakashi.githubmonitor.sdPlugin` reports no errors (after T030)

## Phase 2: Foundational (Blocking Prerequisites)

Tests first:

- [ ] T006 [P] [S13] `tests/test_architecture.py`: the dependency rule (domain pure; application imports only the domain; render imports neither; GitHub and credentials adapters do not import Stream Dock or render)
- [ ] T007 [P] [S8] `tests/domain/test_gate.py`: every allowed request passes; other methods, paths, destinations and GraphQL documents with `mutation` / `subscription` are refused
- [ ] T008 [P] [S8] `tests/test_gate_contract.py`: the gate's allow-list equals the table in `contracts/github.md`
- [ ] T009 [P] [S8] `tests/domain/test_errors_budget_text.py`: error kinds, budget slow-down and expiry days, ages and compact numbers
- [ ] T010 [P] [S8] `tests/adapters/github/test_transport.py` against a local fake server (`tests/fakes/github_server.py`): headers, the token only on the API base, ETag 304 reuse, error mapping (401, 403/429 rate limit with reset, 403, 404, 5xx, timeout), budget and expiry headers, the gate refusing before any I/O, the HTTPS rule for base URLs, one request at a time
- [ ] T011 [P] [S8] `tests/adapters/credentials/test_stores.py`: environment, keyring (a fake keyring backend), file and chain lookup; save only to keyring; the token never in logs
- [ ] T012 [P] [S8] `tests/application/test_monitor.py`: shared pollers, fastest interval, stop when unsubscribed, loading / ok / offline / rate-limited / token / setup / no-access feeds, back-off, waiting for the reset, slow-down below 20 %, token change restarts, a wall-clock jump (sleep) reads at once, a raising subscriber is skipped (fake clock and runner)
- [ ] T013 [P] [S8] `tests/application/test_account.py`: connect verifies with the viewer read before saving; a rejected token is not saved; disconnect clears
- [ ] T014 [P] [S7] `tests/adapters/streamdock/test_runtime.py`: registration, dispatch, unknown actions, a raising handler does not drop the connection
- [ ] T015 [P] [S12] `tests/adapters/render/test_pictures.py`: sizes per controller, every theme and state renders, deterministic bytes, long text fits, glyph tinting and the glow only in neon

Implementation:

- [ ] T016 [S13] `src/github_monitor/domain/errors.py`, `budget.py`, `text.py`, `privacy.py`
- [ ] T017 [S8] `src/github_monitor/domain/gate.py` (the allow-list of `contracts/github.md`)
- [ ] T018 [S8] `src/github_monitor/application/ports.py` (GitHub, StatusPage, TokenStore, Browser, Clock, Log, TaskRunner)
- [ ] T019 [S8] `src/github_monitor/adapters/github/transport.py` (urllib, certifi, lock, ETags, gate, errors, budget)
- [ ] T020 [S8] `src/github_monitor/adapters/credentials/` (env, keyring, file, chain, memory)
- [ ] T021 [S8] `src/github_monitor/application/monitor.py` (Poller, PollerRegistry, Feed) and `account.py`
- [ ] T022 [S7] `src/github_monitor/adapters/streamdock/runtime/` (plugin, action, logger, timer; derived from the MiraboxSpace SDK, as in the user's System Monitor plugin)
- [ ] T023 [S12] `src/github_monitor/adapters/render/` (themes mono / neon / status, glyph cache keyed on path and mtime, key face B, data URLs)
- [ ] T024 [S8] `src/github_monitor/adapters/simulator/github.py` (invented data, every state reachable)
- [ ] T025 [S8] `src/github_monitor/adapters/system/` (browser, clock)
- [ ] T026 [S9] `src/github_monitor/adapters/streamdock/actions/base.py` (subscribe on appear, leave on disappear, redraw only on change, open pages on release) and `settings.py`
- [ ] T027 [S11] `src/github_monitor/adapters/streamdock/inspector.py`: `account`, `connect`, `disconnect`, `repos` answers (tests in `tests/adapters/streamdock/test_inspector.py` first)
- [ ] T028 [S7] `src/github_monitor/main.py` composition root (simulator with `GITHUB_MONITOR_SIMULATOR=1`); `tests/test_composition.py` first
- [ ] T029 [S11] `com.unotakashi.githubmonitor.sdPlugin/propertyInspector/` (`index.html`, `pi.js`, `pi.css`): token field (password, cleared after Connect), account line, rows per action, repository lists from `repos`
- [ ] T030 [S7] `GITHUB_MONITOR_SIMULATOR=1 node <skill>/scripts/fake-streamdock.mjs --plugin-dir com.unotakashi.githubmonitor.sdPlugin -- uv run --frozen python main.py` passes

**Checkpoint**: the plugin registers and draws `--` / SET UP for every action.

## Phase 3: User Story 1 - CI status of one repository on a key (P1) MVP

- [ ] T031 [P] [US1] `tests/domain/test_ci.py`: newest commit with counted runs, failure beats running beats success, skipped / neutral / cancelled ignored, no runs = none, the URL to open
- [ ] T032 [P] [US1] `tests/adapters/github/test_gateway_runs.py`: runs parsed from the fake server, the workflow filter by file name, the branch parameter
- [ ] T033 [P] [US1] `tests/adapters/streamdock/test_ci_action.py`: SET UP without a token (no request; the press opens the token help), PASS / FAIL / RUN pictures, 10 s interval while running, the press opens the failing run, private names hidden, alias, "no access"
- [ ] T034 [US1] `src/github_monitor/domain/ci.py`, the runs read in `adapters/github/gateway.py`, the `runs` feed in `application/feeds.py`
- [ ] T035 [US1] `src/github_monitor/adapters/streamdock/actions/ci.py` and its presenter in `adapters/streamdock/presenter.py`
- [ ] T036 [US1] Property inspector rows for ci (repo, branch, workflow, alias, showPrivate, theme)

## Phase 4: User Story 2 - CI overview (P2)

- [ ] T037 [P] [US2] `tests/domain/test_repos.py`: the automatic set (owned, not archived, uses Actions, not excluded), sorting by last push
- [ ] T038 [P] [US2] `tests/adapters/github/test_gateway_repos.py`: repository pages, the workflows count
- [ ] T039 [P] [US2] `tests/adapters/streamdock/test_overview_action.py`: "2 failing / 1 running", "all passing", exclusions, the press opens the first failing run
- [ ] T040 [US2] `domain/repos.py`, repositories and workflows reads, the `repos` and `overview` feeds
- [ ] T041 [US2] `adapters/streamdock/actions/overview.py`, presenter, property inspector rows (exclude, theme)

## Phase 5: User Story 3 - Pull request and issue counts (P2)

- [ ] T042 [P] [US3] `tests/domain/test_counts.py`: queries per mode, "999+", the page to open
- [ ] T043 [P] [US3] `tests/adapters/github/test_gateway_graphql.py`: the search counts document (aliases, variables), partial errors
- [ ] T044 [P] [US3] `tests/adapters/streamdock/test_counts_action.py`
- [ ] T045 [US3] `domain/counts.py`, `adapters/github/queries.py` (SEARCH_COUNTS), the counts read and feed
- [ ] T046 [US3] `adapters/streamdock/actions/counts.py`, presenter, property inspector rows (mode, repo, alias, showPrivate, theme)

## Phase 6: User Story 4 - Repository browser knob (P2)

- [ ] T047 [P] [US4] `tests/adapters/streamdock/test_repos_action.py`: turning stops at the ends, fast turns redraw once, the press opens Actions, private names hidden, aliases, counts with alerts as "!" or "n/a"
- [ ] T048 [P] [US4] `tests/adapters/render/test_knob_pictures.py` (layout A in every state)
- [ ] T049 [US4] REPOSITORY_COUNTS query and read, the `repo-counts` feed, `adapters/streamdock/actions/repos.py`, layout A in `render/`, property inspector rows (exclude, aliases, showPrivate, theme)

## Phase 7: User Story 5 - Pull request queue knob (P3)

- [ ] T050 [P] [US5] `tests/adapters/streamdock/test_queue_action.py`: titles off by default, empty queue, checks unknown when the token cannot read them, turning and pressing
- [ ] T051 [US5] PULL_REQUEST_QUEUE query and read, the `queue` feed, `actions/queue.py`, layout C, property inspector rows (mode, showTitles, aliases, showPrivate, theme)

## Phase 8: User Story 6 - Contributions (P3)

- [ ] T052 [P] [US6] `tests/domain/test_contributions.py`: streak with and without a contribution today, the 16-week window, scrolling limits
- [ ] T053 [P] [US6] `tests/adapters/streamdock/test_contributions_action.py`: key streak, knob heatmap, scrolling, the press opens the profile
- [ ] T054 [US6] `domain/contributions.py`, CONTRIBUTIONS query and read, the feed, `actions/contributions.py`, layout D

## Phase 9: User Story 7 - Security alerts (P3)

- [ ] T055 [P] [US7] `tests/domain/test_alerts.py` and `tests/adapters/streamdock/test_alerts_action.py`: severity filter, the count hidden by default, "n/a" when alerts cannot be read
- [ ] T056 [US7] `domain/alerts.py`, ALERTS query and read, the feed, `actions/alerts.py`, property inspector rows (repo, minSeverity, showCounts, exclude, alias, showPrivate, theme)

## Phase 10: User Story 8 - Release downloads (P3)

- [ ] T057 [P] [US8] `tests/domain/test_releases.py` and `tests/adapters/streamdock/test_releases_action.py`: patterns, latest or all, "no release"
- [ ] T058 [US8] `domain/releases.py`, release reads, the feed, `actions/releases.py`, property inspector rows (repo, which, pattern, alias, showPrivate, theme)

## Phase 11: User Story 10 - GitHub platform status (P4)

- [ ] T059 [P] [US10] `tests/adapters/test_statuspage.py` and `tests/adapters/streamdock/test_status_action.py`: no token sent, works without a token, the worst component
- [ ] T060 [US10] `domain/status.py`, `adapters/statuspage.py`, the feed, `actions/status.py`

## Phase 12: User Story 11 - Token and API budget (P4)

- [ ] T061 [P] [US11] `tests/adapters/streamdock/test_budget_action.py`: remaining share, expiry days, the expiry marker on other controls, slow-down
- [ ] T062 [US11] the rate-limit read and feed, `actions/budget.py`

## Phase 13: Polish & Cross-Cutting Concerns

- [ ] T063 [S13] `tests/e2e/test_e2e.py`: `main.py` between a fake Stream Dock and the fake GitHub server; registration, pictures of every action, a CI change, a knob turn, a press, only allow-listed requests, the token only in API requests
- [ ] T064 [S13] `tests/test_secrets.py`: a canary token never reaches logs, settings messages, pictures or the property inspector answers (SC-003); `tests/test_privacy.py`: no private name on any default picture (SC-004)
- [ ] T065 [S13] `tests/test_versions.py`, `tests/test_plugin_folder.py` (manifest images exist at their sizes, glyphs present, the description says "Unofficial" and "not affiliated with GitHub", FR-025)
- [ ] T066 [S12] `scripts/screenshots.py` and `docs/images/` (simulator, every action and theme); a test that they are current
- [ ] T067 [S14] `main.spec` (one file, windowed on Windows, hidden imports incl. keyring backends), `scripts/licenses.py`, `scripts/package.py`, `scripts/exe_smoke.py`, `packaging/licenses/`; tests for packaging and licences
- [ ] T068 [S15] `.github/workflows/` (test, build, release, ci, coverage; actions pinned to commit SHAs; attestations; a coverage comment), `.github/dependabot.yml`, issue and pull request templates; `tests/test_workflows.py`
- [ ] T069 [S17] `.devcontainer/` (simulator), `.claude/skills/maintenance` and `.claude/skills/release`
- [ ] T070 [S17] `README.md` (unofficial notice first, badges, install, token, every action's settings, screenshots, troubleshooting, untested), `docs/token.md` (the exact read-only permissions), `docs/development.md`, `docs/testing-macos.md`, `AGENTS.md`, `CLAUDE.md`, `CHANGELOG.md`, `CONTRIBUTING.md`, `SECURITY.md`, `THIRD_PARTY_NOTICES.md` with the bundled licences
- [ ] T071 [S17] Spec Kit documents match the code (spec, research, plan, data-model, contracts, quickstart); `speckit-converge` (by hand) reports converged
- [ ] T072 [S14] Build the Windows binary and install it into MiraBox Stream Dock (only with the user's consent)
- [ ] T073 [S16] Check every story on the N4 Pro E with the user and a real fine-grained token; record the results in `research.md`
- [ ] T074 [S15] Release v0.1.0 (only when the user asks)

## Dependencies & Execution Order

- Setup (Phase 1) -> Foundational (Phase 2, blocks every story) -> stories in priority order: US1 (MVP), then US2,
  US3, US4 (US4 reuses the overview feed of US2), then US5 to US8, US10, US11 in any order -> Polish.
- In every phase the test tasks come first and fail before the implementation.
- T072 to T074 need the user (install consent, the device and a real token, the release decision).

### Parallel opportunities

- T006 to T015 (different test files); T031 to T033; the [P] test tasks of each story.
- Packaging and CI (T067, T068) can run beside the documents (T070) once the code is in place.
