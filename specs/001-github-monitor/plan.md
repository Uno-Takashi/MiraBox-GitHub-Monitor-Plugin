# Implementation Plan: GitHub Monitor

**Branch**: `feat/initial` (feature folder `specs/001-github-monitor`) | **Date**: 2026-12-23 | **Spec**: [spec.md](./spec.md)

**Note**: written by following the `speckit-plan` command by hand, with the Stream Dock skill's additions.

## Summary

A read-only MiraBox Stream Dock plugin for the user's own GitHub repositories: CI status, a CI overview, pull
request and issue counts, a repository browser knob, a pull request queue knob, contributions (key and heatmap
knob), security alerts, release downloads, GitHub's platform status and the token's API budget (spec stories 1 to
8, 10 and 11; story 9 is out of v1). The feasibility verdict, approved on 2026-12-23, is **go with limits**
([research.md](./research.md)): one fine-grained, read-only token; no notifications; the user's own repositories
only; polling, no push. Data comes from GitHub's REST API (2022-11-28) and GraphQL API and from the public
githubstatus.com API; every request passes a request gate (allow-list) in the domain layer. The token lives in the
operating system's credential store behind a port. The pictures follow the chosen designs in
[design.md](./design.md): filled symbols, key face B, control bars A, C and D, themes mono (default), neon and
status.

## Technical Context

**Language/Version**: Python 3.12 (`.python-version` 3.12.16)

**Primary Dependencies**: websocket-client (Stream Dock connection), Pillow (pictures), keyring (Windows Credential
Manager / macOS Keychain), certifi (TLS roots, also for the frozen macOS binary); the standard library's
`urllib.request` for HTTPS (no HTTP client dependency); PyInstaller for the binaries. Development: pytest,
pytest-cov, ruff, websockets (the fake Stream Dock). uv with `uv.lock` and `exclude-newer = "1 day"`.

**Storage**: action settings in Stream Dock (no secrets); the token in the OS credential store (service
`com.unotakashi.githubmonitor`, user `github.com`); for development `GITHUB_MONITOR_TOKEN`; a `credentials.env`
the user created next to the executable as a fallback. In-memory ETag cache only.

**Testing**: pytest with branch coverage (fails under 90 %), a local fake GitHub server (`http.server` in a
thread) for the HTTP adapter and the end-to-end test, a simulated GitHub (in-memory) for the actions and the frozen
binary's smoke test, a fake Stream Dock (websockets) and the skill's `fake-streamdock.mjs`, an in-memory token
store, a fake clock. `PYTHON_KEYRING_BACKEND=keyring.backends.fail.Keyring` in every subprocess test, so no test
can touch a real credential store.

**Target Platform**: MiraBox Stream Dock 3.10.206 or later on Windows 11 (device: N4 Pro E) and macOS 11 or later
(built and smoke-tested by CI only).

**Project Type**: desktop plugin (a PyInstaller one-file executable started by Stream Dock).

**Performance Goals**: a press opens the page within 1 s; a finished CI run shows within 90 s while its key is
visible (SC-001); pictures are redrawn only when they change.

**Constraints**: pictures 144x144 (keys) and 176x112 (knob segments), PNG data URLs; the manifest is read only at
start-up; at most a few percent of the user's hourly API budget in typical use (SC-002); requests one at a time;
ASCII text only (Pillow's default font).

**Scale/Scope**: 10 actions; a typical desk holds 4 to 12 placed controls; dozens of owned repositories.

## Constitution Check

*GATE: checked before the research (2026-12-22) and again after this design (2026-12-23): passes.*

| Principle | How the plan meets it |
|---|---|
| I. Read-only GitHub, real accounts protected | `domain/gate.py` holds the only allow-list: `GET` on the REST paths of [contracts/github.md](./contracts/github.md), `POST /graphql` with a query document that `gate` checks contains no `mutation` or `subscription`, and `GET` on two githubstatus.com paths. `adapters/github/transport.py` asks the gate before every request; `tests/test_gate_contract.py` compares the gate with the contract. Tests and CI use the fake server or the simulator; the base URLs come from `GITHUB_MONITOR_API_URL` / `GITHUB_MONITOR_STATUS_URL` and may only be the real bases (`https://api.github.com`, `https://www.githubstatus.com`) or `http://` on 127.0.0.1 or localhost (the tests' fake server), so the token never goes to another host. A press opens a page with the system browser. |
| II. Credentials stay private | `adapters/credentials/` reads `GITHUB_MONITOR_TOKEN`, then keyring, then `credentials.env` beside the executable; the property inspector sends the token once (`connect`), the plugin verifies it with `GET /user` and saves it to keyring only, and answers with the login and expiry, never the token. The token goes only into the `Authorization` header to the API base; never to githubstatus.com, settings, logs or pictures. A test plants a canary token and scans logs, settings and pictures (SC-003). No other app's store is read. |
| III. Private by default on camera | `domain/privacy.py` decides every label: a private repository is "private" or its alias unless `showPrivate` is on; titles only with `showTitles`; alert counts only with `showCounts`; the login never on a picture. Logs name pollers by kind and number, never by repository. |
| IV. Test-first against fakes | `tasks.md` puts every test task before its code; layers have their own tests; the end-to-end test starts `main.py` between a fake Stream Dock and the fake GitHub server; coverage gate 90 % (branch), ruff check and format, `tests/test_architecture.py`, `tests/test_versions.py`, `tests/test_gate_contract.py`, `tests/test_privacy.py` (no private name or token on any picture, message or log line). |
| V. Clean Architecture | `src/github_monitor/{domain,application,adapters}` and the composition root `main.py`; the domain is pure; ports in `application/ports.py`; HTTP runs on poller threads, never on the WebSocket thread; one poller per data key shared by all controls. |
| VI. A good API citizen | ETags on every REST read; one process-wide request lock; `retry-after` and `x-ratelimit-reset` obeyed, and a rate-limited resource (`core`, `graphql`) blocked for every poller until its reset (none of the v1 endpoints sends `X-Poll-Interval`); intervals multiplied by 3 below 20 % of a budget; no polling for hidden controls; exponential back-off (to 15 min) after failures; the last value stays, marked stale. |
| VII. Verified facts only | Response shapes come from the probes in `research.md`; anything not yet tried with a fine-grained token, keyring in a frozen build, macOS and `touchTap` is marked unverified in `research.md` and the README. |

## Project Structure

### Documentation (this feature)

```text
specs/001-github-monitor/
├── spec.md              # stories, requirements, clarifications
├── research.md          # feasibility (approved), decisions, plan decisions
├── design.md, design/   # icon, colour, control-bar and key-face rounds; the user's picks
├── plan.md              # this file
├── data-model.md        # settings, readings, view models, states
├── quickstart.md        # runnable scenarios
├── contracts/
│   ├── streamdock.md    # events handled, commands sent, property inspector messages
│   └── github.md        # every request to GitHub and githubstatus.com, the allow-list
├── checklists/requirements.md
└── tasks.md             # the work (speckit-tasks)
```

### Source Code (repository root)

```text
main.py, main.spec                   entry point and PyInstaller build (GitHubMonitor.exe / GitHubMonitor)
src/github_monitor/
├── _version.py
├── main.py                          composition root
├── domain/                          pure rules
│   ├── errors.py                    GitHubError and its kinds (not configured, token, rate limit, offline, ...)
│   ├── gate.py                      the request allow-list and the GraphQL mutation check
│   ├── ci.py                        runs -> CI state (newest commit, worst conclusion)
│   ├── repos.py                     repositories, the automatic set, sorting
│   ├── privacy.py                   labels on pictures (alias, "private")
│   ├── counts.py                    count modes, search queries, "999+"
│   ├── contributions.py             calendar, streak, heatmap window
│   ├── alerts.py                    severities, summaries
│   ├── releases.py                  asset patterns, download sums
│   ├── pulls.py                     pull requests in the queue, check and review words
│   ├── status.py                    githubstatus.com indicator
│   ├── budget.py                    rate budget, slow-down, token expiry
│   └── text.py                      ages and compact numbers
├── application/
│   ├── ports.py                     GitHub, StatusPage, TokenStore, Browser, Clock, Scheduler, Log, TaskRunner
│   ├── monitor.py                   Poller and PollerRegistry: one poller per data key
│   ├── feeds.py                     the data keys and their fetches and intervals
│   └── account.py                   connect / disconnect the token
└── adapters/
    ├── github/                      transport (urllib, gate, ETags, errors), queries (GraphQL), gateway
    ├── statuspage.py                githubstatus.com reads (no token)
    ├── credentials/                 env, keyring and file stores, their chain, in-memory store
    ├── simulator/                   a simulated GitHub with invented data
    ├── system/                      the browser, the clock
    ├── render/                      Pillow pictures from plain view models, themes, glyph masks
    └── streamdock/                  runtime (from the MiraboxSpace SDK), actions (one GitHubAction for all kinds),
                                     presenter, settings, inspector (the property inspector's answers), services
com.unotakashi.githubmonitor.sdPlugin/   manifest.json, propertyInspector/, static/img/
design/                              icon and mockup sources; design/final -> scripts/export_icons.py
scripts/                             export_icons.py, screenshots.py, licenses.py, package.py, exe_smoke.py
tests/                               domain/, application/, adapters/, e2e/ and repository-wide checks
docs/                                development.md, token.md, testing-macos.md, images/
.github/                             workflows (test, build, release, ci, coverage), templates, dependabot
.devcontainer/, .claude/skills/      development container; maintenance and release runbooks
```

**Structure Decision**: the layout of the user's other plugins (Corsair Headset, System Monitor): `src/` package
with Clean Architecture layers, the plugin folder at the root, PyInstaller entry `main.py`. No command line or
library facade in v1 (not in the spec).

## Integration details

| Data key (one poller each) | Request | Interval (visible) | Used by |
|---|---|---|---|
| (no poller) | `GET /user` | on connect, and once for the login (cached until the token changes) | the account line, search queries that need the login |
| (a cache, no poller) | `GET /user/repos?affiliation=owner&per_page=100&sort=pushed` (pages) + `GET /repos/{o}/{r}/actions/workflows?per_page=1` per repository not archived, all with ETags | read again after 30 min, or when the token changes | settings lists, the automatic set, default branches, visibility for the privacy rule |
| `runs:<repo>:<branch>` | `GET /repos/{o}/{r}/actions/runs?branch=&exclude_pull_requests=true&per_page=50` + ETag (pull request and fork runs dropped) | 30 s, 10 s while running | CI status key |
| `overview` | the same runs request for every repository of the automatic set, ETags | 5 min, 1 min while a run is going | CI overview key, repository browser |
| `repo-counts` | GraphQL: open PRs, issues and Dependabot alerts per owned repository (pages of 50) | 5 min | repository browser |
| `counts:<mode>` | GraphQL `search(type: ISSUE, first: 0) { issueCount }` | 2 min | counts key |
| `queue:<mode>` | GraphQL search, 20 pull requests with checks and review decision | 2 min | PR queue knob |
| `contributions` | GraphQL `viewer.contributionsCollection.contributionCalendar` | 15 min | contributions key and knob |
| `alerts` | GraphQL `vulnerabilityAlerts(states: OPEN)` severities per repository | 30 min | alerts key |
| `releases:<repo>:<latest/all>` | `GET /repos/{o}/{r}/releases/latest` or `/releases?per_page=100` + ETag | 30 min | releases key |
| `status` | `GET https://www.githubstatus.com/api/v2/status.json` (+ `components.json` when not operational), no token | 2 min | status key |
| `budget` | `GET /rate_limit` (free) | 1 min | budget key |

Polling budget, typical desk (one of each control plus two CI keys, 30 repositories with Actions): REST about
2 x 120 runs polls per hour (mostly free 304s) + 6 x 30 overview polls of 30 repositories (mostly 304) + 2
releases + 60 `rate_limit` (free) + repository refresh 2 x 31 (mostly 304) = well under 300 counted requests per hour
(6 % of 5,000) and far fewer once 304s are counted as free; GraphQL about 30 + 30 + 12 + 4 + 2 = under 100 points per
hour (2 %). Below 20 % remaining every interval is tripled; at 0 the pollers wait for the reset.

Feedback: before the first read the picture shows `--` (loading); a press opens the page in the default browser
and flashes nothing else; without a token it opens the token help (`docs/token.md` on GitHub); with nothing else to
open (no repository chosen, nothing read yet) it flashes `showAlert`; a failed read keeps the
last value in the faded colour with OFFLINE, RATE LIMIT hh:mm or TOKEN; no token shows SET UP. Credentials are
looked up while none is known: pollers in SET UP look again every 60 s without any network request, so a
`credentials.env` or environment token that appears later is found;
a found token is kept in memory until `connect` or `disconnect`, which take effect at once without a restart and make
the transport forget the old token's expiry, budgets and rate-limit blocks. Verifying a candidate token changes none
of that state.
After the computer sleeps (the wall clock jumps ahead of the monotonic clock by more than a minute) every poller
reads at once (FR-015); Stream Dock restarting restarts the plugin, which starts fresh.

## Design

The icon, colour, control-bar and key-face picks are in [design.md](./design.md) (final mockups and
`design/final/`). Theme names in code and in the property inspector: `mono` (default), `neon`, `status`; state names
are those of [data-model.md](./data-model.md) and the final mockups.

## Complexity Tracking

No constitution violations.
