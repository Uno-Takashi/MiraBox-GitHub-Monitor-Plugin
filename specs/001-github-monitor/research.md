# Research: GitHub Monitor

Phase 0 of the plan. This part is the feasibility check (step 2 of the Stream Dock skill), written before
`speckit-plan`; the plan adds its own decisions under "Plan decisions". Checked on 2026-12-22; verdict and
decisions approved by the user on 2026-12-23. Figures about the user's account are rounded on purpose
(constitution, principle III).

## Feasibility verdict

- **Decision**: **Go with limits**, approved by the user on 2026-12-23 (chosen from Go with limits / Go / Stop,
  together with the decisions under "Decisions" below).
- **Rationale**: every planned read is available through GitHub's official, documented REST API (version
  2022-11-28) and GraphQL API, reachable over plain HTTPS from Windows and macOS with no elevation, driver or
  other app; the platform status comes from GitHub's public status page API without authentication. No
  undocumented source is needed. All endpoints in the plan were probed read-only with a classic token.
- **Alternatives considered**: reusing the GitHub CLI's login token (works, but carries write scopes and is
  another app's credential: opt-in at most); an OAuth App with device flow (private repositories need the
  read/write `repo` scope: rejected); a GitHub App with device flow (the best fit for a public release, but the
  author has to register and maintain the app: a later feature); webhooks (need a server GitHub can reach:
  out of scope).
- Not possible / limits:
  - a fine-grained token cannot call the Checks API: CI state comes from the Actions workflow-runs API instead
    (whether GraphQL `statusCheckRollup` works with a fine-grained token is unverified);
  - notifications accept only a classic token (`notifications` scope): fine-grained and GitHub App user tokens
    are refused. Accepted: the notifications key is left out of v1 (decision 1);
  - a fine-grained token covers one resource owner: each organization needs its own token, possibly approved by
    that organization, or the GitHub App route. Accepted: organization repositories come later (decision 2);
  - no real-time push without a server; no write actions by policy (constitution, principle I).

## Summary

- Interface: GitHub REST API 2022-11-28 and GraphQL API (official); githubstatus.com Statuspage API v2
  (official, public). Links under "Sources".
- Authentication: one fine-grained personal access token, read-only, resource owner = the user, all owned
  repositories (or selected ones); no classic token in v1 (decision 1). Stored in Windows Credential Manager /
  macOS Keychain; never in Stream Dock settings, the repository or the log.
- Limits: 5,000 REST requests and 5,000 GraphQL points per hour per user, **shared with every other tool acting
  for the user** (gh, agents); a `304 Not Modified` answer to a conditional request is free (probed). Polled
  only; realistic latency 10-60 s for CI, at least 60 s for notifications.
- Operating systems: Windows 11 (every request probed from this machine; the plugin is not built yet); macOS
  expected (plain HTTPS, Keychain), built and tested by CI only.
- Stream Dock: N4 Pro E: keys 144x144, knob segment 176x112, Stream Dock 3.10.206 (verified by the skill's
  plugins); `touchTap`, `openUrl`, `systemDidWakeUp` and global settings are upstream-only.
- Spec Kit: 1.5.1 via `specify init` (integration `claude`, scripts `sh`).

## Technical findings

### Interface: official REST and GraphQL APIs

- **Decision**: use the REST API for workflow runs, releases, alerts, notifications and the rate limit; GraphQL for
  counts across many repositories (search counts, repository lists, contribution calendar).
- **Rationale**: both are documented and supported; GraphQL costs 1 point per query for counts that would take
  dozens of REST calls; REST supports conditional requests (free 304s), GraphQL does not.
- **Alternatives considered**: REST only (many more requests for the overview); GraphQL only (no conditional
  requests, no notifications); the events API (documented as not real-time, 30 s to 6 h latency).

### CI state from the Actions workflow-runs API

- **Decision**: read `GET /repos/{owner}/{repo}/actions/runs?branch=<default>&exclude_pull_requests=true&per_page=50`
  with `If-None-Match`; drop runs of pull request events and runs whose `head_repository.full_name` is another
  repository; group the rest by the newest `head_sha`; the worst conclusion wins; `skipped` and `neutral` are
  ignored. (Corrected 2026-12-23 after the review of PR #1: `branch` matches `head_branch`, which for a pull request
  from a fork is the fork's branch name, so a first-time contributor's PR from its own `main`, waiting for approval
  as `action_required`, showed FAIL for `main`; `exclude_pull_requests` only empties the runs' `pull_requests`
  lists. 50 per page leaves room for the branch's own runs among such pull request runs, at the same cost.)
- **Rationale**: works with a fine-grained token (Actions: read); the newest run of a probed repository was a
  skipped helper workflow, so the newest run alone is misleading; the legacy combined status said `pending` with
  0 statuses on a repository that only uses Actions.
- **Alternatives considered**: the Checks API (not available to fine-grained tokens); the combined status API
  (misleading for Actions-only repositories); GraphQL `statusCheckRollup` (1 point for 50 repositories with a
  classic token; unverified with a fine-grained token, kept as an optimisation to test once the token exists).

### Authentication and storage

- **Decision**: v1 uses a fine-grained, read-only personal access token typed once into the property inspector,
  verified with `GET /user`, stored with `keyring` (Windows Credential Manager, macOS Keychain); settings keep only
  `{"tokenConfigured": true}`. Lookup order: a test/development environment variable (a plugin-specific name, not
  `GITHUB_TOKEN`), the credential store, then `credentials.env` beside the executable with a warning. Warn 14 days
  before the expiry GitHub reports in `github-authentication-token-expiration`.
- **Rationale**: no app registration; truly read-only; identical on Windows and macOS; Stream Dock stores action
  settings as plain text under `%APPDATA%\HotSpot\StreamDock\profiles`, so a token there would leak.
- **Alternatives considered**: see "Authentication options".

### Polling with conditional requests, no webhooks

- **Decision**: poll serially with ETags, obey `retry-after` and `x-ratelimit-reset`, block every request of a
  rate-limited resource (`core` or `graphql`) until its reset before anything is sent (a spent budget in an answer
  blocks too), slow down below 20 % of a budget, stop polling hidden controls, refresh at once after a detected clock
  jump (sleep). None of the v1 endpoints sends `X-Poll-Interval` (notifications and events do), so nothing reads it;
  a later feature that uses those endpoints must obey it.
- **Rationale**: 304s are free (probed: `X-Ratelimit-Used` unchanged over five 304s); the typical total stays well
  under 10 % of each budget (see "Polling plan").
- **Alternatives considered**: webhooks (need a URL GitHub can reach; possible later through a relay the user
  runs, for example behind an existing tunnel: out of scope for v1).

### Notifications count from the Link header

- **Decision**: `GET /notifications?per_page=1` with `If-Modified-Since`; the page number of `Link: rel="last"` is
  the unread count; draw "999+" above 999; never call a write endpoint.
- **Rationale**: one request for any count; the probed account has thousands of unread notifications, most of them
  CI activity.
- **Alternatives considered**: paging through every notification (wasteful); GraphQL (no notifications API).

### Platform status from githubstatus.com

- **Decision**: `GET https://www.githubstatus.com/api/v2/status.json` (and `components.json` when not
  operational) without any token.
- **Rationale**: public, official, not counted against the GitHub API budget, `max-age=10`.
- **Alternatives considered**: none needed.

## Sources

| Source | Official or undocumented | What it covers | Checked |
|---|---|---|---|
| [GitHub REST API](https://docs.github.com/en/rest) | official | workflow runs, pulls, issues, releases, Dependabot / code / secret scanning alerts, notifications, events, traffic, rate limit | 2026-12-22 |
| [GitHub GraphQL API](https://docs.github.com/en/graphql) | official | repositories with counts, search, `contributionsCollection` | 2026-12-22 |
| [githubstatus.com API](https://www.githubstatus.com/api) | official (GitHub's public Statuspage) | `/api/v2/status.json`, `/api/v2/components.json` | 2026-12-22 |
| [Managing personal access tokens](https://docs.github.com/en/authentication/keeping-your-account-and-data-secure/managing-your-personal-access-tokens) | official | fine-grained vs classic tokens, expiry, one resource owner, 50 fine-grained tokens per user | 2026-12-22 |
| [Permissions required for fine-grained PATs](https://docs.github.com/en/rest/authentication/permissions-required-for-fine-grained-personal-access-tokens) | official | read permissions per endpoint; no Checks, user Projects or Packages | 2026-12-22 |
| [Notifications REST API](https://docs.github.com/en/rest/activity/notifications) | official | classic tokens only (`notifications` or `repo`); the write endpoints to avoid | 2026-12-22 |
| [Generating a user access token for a GitHub App](https://docs.github.com/en/apps/creating-github-apps/authenticating-with-a-github-app/generating-a-user-access-token-for-a-github-app) | official | device flow, intervals, code lifetime | 2026-12-22 |
| [Refreshing user access tokens](https://docs.github.com/en/apps/creating-github-apps/authenticating-with-a-github-app/refreshing-user-access-tokens) | official | 8 h tokens, 6-month refresh tokens | 2026-12-22 |
| [Authorizing OAuth apps](https://docs.github.com/en/apps/oauth-apps/building-oauth-apps/authorizing-oauth-apps) | official | OAuth device flow, classic scopes | 2026-12-22 |
| [REST rate limits](https://docs.github.com/en/rest/using-the-rest-api/rate-limits-for-the-rest-api) | official | primary and secondary limits, back-off headers | 2026-12-22 |
| [GraphQL rate and query limits](https://docs.github.com/en/graphql/overview/rate-limits-and-query-limits-for-the-graphql-api) | official | points, timeouts over 10 s | 2026-12-22 |
| [REST best practices](https://docs.github.com/en/rest/using-the-rest-api/best-practices-for-using-the-rest-api) | official | conditional requests, serial requests | 2026-12-22 |
| [About webhooks](https://docs.github.com/en/webhooks/about-webhooks) | official | webhooks need a reachable URL; no personal-account webhooks | 2026-12-22 |
| [Events REST API](https://docs.github.com/en/rest/activity/events) | official | not real-time (30 s to 6 h) | 2026-12-22 |
| [keyring on PyPI](https://pypi.org/project/keyring/) | official (third-party library, MIT, 25.7.0) | Windows Credential Manager and macOS Keychain backends | 2026-12-22 |
| The skill's `hardware-notes.md` and `protocol.md` | verified on a device / upstream as marked there | key and knob sizes, events, `openUrl` (upstream) | 2026-12-22 |

## Findings

| Question | Answer | Source | Checked |
|---|---|---|---|
| Interface exists and is documented | Yes: every read needed is a REST `GET` or a GraphQL query. | REST and GraphQL docs | 2026-12-22 |
| Authentication: fine-grained PAT | Read-only permissions per area: Metadata, Actions, Commit statuses, Contents, Issues, Pull requests, Dependabot alerts (optional: Administration for traffic, Code / Secret scanning alerts; account permission Events). Expiry 1-366 days or none (unless an organization forbids it). One resource owner per token. No Checks API, user-owned Projects or Packages. The response header `github-authentication-token-expiration` gives the expiry. | PAT docs, permissions page | 2026-12-22 |
| Authentication: notifications | "These endpoints only support authentication using a personal access token (classic)"; scopes `notifications` or `repo`. The `notifications` scope cannot read code but can mark threads read and unsubscribe, so the plugin must never call `PUT /notifications`, `PATCH /notifications/threads/*`, `DELETE /notifications/threads/*` or `PUT /repos/*/*/notifications`. | Notifications docs | 2026-12-22 |
| Authentication: OAuth device flow | Works for a desktop app without a client secret (OAuth App or GitHub App with "Enable Device Flow"). Code valid 15 min; poll every `interval` (5 s, +5 s on `slow_down`); 50 code submissions per hour per app. GitHub App user tokens: 8 h, refresh token 6 months, refresh without a client secret for device-flow tokens; permissions = the app's read-only permissions intersected with the user's, only where the app is installed; GitHub Apps have a Checks permission. GitHub's documentation says apps registered from 2027-01-05 support only expiring user tokens. | GitHub App and OAuth docs | 2026-12-22 |
| Authentication: reuse the GitHub CLI's token | Possible (`gh auth token`), but the CLI's OAuth token carries write scopes (`repo`, `workflow`, ...) and is another app's credential (reading it needs the user's explicit consent). At most an opt-in "use my gh login" switch. | `gh auth status` (scopes only) | 2026-12-22 |
| Elevation | None: plain HTTPS to `api.github.com`; no administrator rights, driver or other app. | - | 2026-12-22 |
| Rate limits, push or poll, latency | REST 5,000/h per user, shared by all tokens and apps acting for the user; GraphQL 5,000 points/h (at least 1 per query); secondary: 100 concurrent requests, 900 REST points/min, 2,000 GraphQL points/min, 60 s GraphQL CPU per minute; GraphQL requests over 10 s are cut with 502/504 and cost extra. Conditional requests: a 304 with an `Authorization` header does not count; responses carry `Cache-Control: private, max-age=60`. Notifications and events return `X-Poll-Interval` (60 s observed). Webhooks need a reachable URL. | rate-limit, best-practice, webhook and events docs; probes | 2026-12-22 |
| Reach on Windows | HTTPS works; `keyring` uses Windows Credential Manager. Opening a page: `openUrl` (upstream) or `webbrowser.open`. | keyring | 2026-12-22 |
| Reach on macOS | Same HTTPS calls; `keyring` uses the Keychain. An unsigned PyInstaller binary may get the Keychain "allow access" prompt again after each update (the code identity changes). Python's bundled OpenSSL may not see the system roots: ship `certifi` or `truststore`. Not tested on a Mac. | keyring | 2026-12-22 |
| Stream Dock controls on the user's device | Keys 144x144 (symbol + number), knob segment 176x112 (repository browser, PR queue, contribution heatmap); knob press `dialUp`, turn `dialRotate` (verified); touch above the knob `touchTap`, `openUrl`, `systemDidWakeUp` and global settings are upstream-only. | skill's hardware-notes.md, protocol.md | 2026-12-22 |
| Exclusive access | None. One plugin process; identical queries from several controls share one poller and one cache. Other tools of the user consume the same hourly budget: read `x-ratelimit-remaining` and slow down below 20 %. | rate-limit docs | 2026-12-22 |
| Write risks | Read-only by design: only `GET` (REST) and GraphQL queries (the client refuses `mutation`). The tokens are read-only (fine-grained) or limited to notification state (classic `notifications`), so a bug cannot change code, issues or runs. | - | 2026-12-22 |

## Authentication options

| Option | What the user does | Pros | Cons | Verdict |
|---|---|---|---|---|
| A. Fine-grained PAT (read-only) | Settings > Developer settings > Fine-grained tokens > Generate: owner = own account; repository access = all (or selected); repository permissions read-only: Metadata, Actions, Commit statuses, Contents, Issues, Pull requests, Dependabot alerts (optional: Code scanning alerts, Secret scanning alerts); expiry up to 366 days. Paste into the property inspector. | No app registration; truly read-only; per-repository choice; the same on Windows and macOS. | One owner per token (organizations need their own, possibly approved by the organization); no Checks API; no notifications; manual renewal. | **Recommended for v1** |
| B. Classic PAT, `notifications` scope only | Developer settings > Tokens (classic) > Generate, tick only `notifications`, set an expiry. | The only way to read notifications for a personal setup. | Can mark notifications read (the plugin never does); classic tokens unused for a year are removed by GitHub. | **Declined for v1** (decision 1, 2026-12-23) |
| C. Device flow with a GitHub App | The author registers a GitHub App (webhook off, "Enable Device Flow", read-only permissions incl. Checks, installable by any account); the user installs it and enters an 8-character code at github.com/login/device. The client ID is embedded (not secret). | Best for a public release: no token copying, Checks permission, 8 h tokens with refresh, works for organizations that install it. | The author registers and maintains the app; still no notifications; the refresh token must be stored and rotated; organization owners approve installs; needs the two device-flow `POST`s (a constitution amendment). | **Later option, not decided** (decision 4, 2026-12-23) |
| D. OAuth App device flow | Register an OAuth App with device flow. | Simple. | Private repositories need the classic `repo` scope: full read/write. | Not recommended |
| E. Reuse `gh auth token` | Install and log in to the GitHub CLI; the plugin runs `gh auth token` after explicit consent. | Zero setup where gh exists. | Grants the plugin write scopes; depends on gh being on Stream Dock's PATH; another app's credential. | Opt-in fallback at most |

## Polling plan (default intervals)

| Data | Request | Interval | Cost per poll | Per hour (worst / typical) |
|---|---|---|---|---|
| Watched repository CI | REST workflow runs (default branch, 20 per page) + ETag | 30 s idle, 10 s while a run is queued or in progress, 5 min when hidden | 1 request, 0 if 304 | 360 / ~20 |
| CI overview, all counted repositories | REST per repository with ETag; or GraphQL `statusCheckRollup` in pages of 50 if it works with the token | 5 min | about one request per repository, mostly 304, or 2 points | ~900 / ~30 (REST); 24 points (GraphQL) |
| Pull requests and review requests | GraphQL `search(type: ISSUE)` counts, one query for all modes | 2 min | 1 point | 30 points |
| Notifications (not in v1) | REST `GET /notifications?per_page=1` + `If-Modified-Since` | `X-Poll-Interval` (60 s) | 1 request, 0 if 304 | 60 / ~10 |
| Release downloads | REST latest release (or 100 per page for totals) + ETag | 30 min | 1 request | 2 per repository |
| Security alerts | GraphQL `vulnerabilityAlerts(states: OPEN){totalCount}` per repository; REST Dependabot alerts for one repository | 30 min | 1-2 points / 1 request per page | 4 |
| Issues | GraphQL counts (overview query or `is:open is:issue assignee:@me`) | 5 min | 1 point | 12 |
| Contributions | GraphQL `viewer.contributionsCollection.contributionCalendar` | 15 min | 1 point | 4 |
| Platform status | `www.githubstatus.com/api/v2/status.json` (no token, ETag) | 2 min | not GitHub's API budget | - |
| Budget check | `GET /rate_limit` (free) and response headers | with every response | 0 | 0 |

Typical total: well under 10 % of each hourly budget. GraphQL queries must stay well below 10 s: probes took 7.4 s
for 50 repositories with every field and 9.4 s for 100 (one 502 on the first try), but 2-5 s when split into one
query per topic: keep pages at 50, one topic per query, and halve the page on 502/504. After any error keep the
last value on screen and mark it stale. A watched run polled every 10 s with 304s is free, so a CI key turns red
within about 10-60 s of the run finishing (bounded by the API's 60 s cache).

## Proposed features

Permissions are fine-grained PAT permissions (classic equivalent in brackets). The spec's user stories are in
brackets in the first column.

| # | Control | What it shows / does | API | Permission | Cost per poll | Feasibility | Privacy |
|---|---|---|---|---|---|---|---|
| 1 | Key: CI status (US1) | pass / fail / running / none for the default branch head; press opens the run | REST workflow runs, grouped by newest `head_sha`, worst wins | Actions read [repo for private] | 1, 0 on 304 | **Feasible** | name only if typed or public; alias |
| 2 | Key: CI overview (US2) | "3 failing / 1 running"; press opens the first failing run | REST per repository with ETag; GraphQL rollup if it works with the token (with a classic token: 50 repositories in 1 point) | Actions read; rollup may need Checks | about one request per repository, mostly 304, or 2 points | **Feasible** (REST); GraphQL path **unverified** for fine-grained | counts only |
| 3 | Key: PR and issue counts (US3) | count per mode; press opens the matching search | GraphQL `search(... type: ISSUE, first: 0){issueCount}` (all modes in one query) | Pull requests, Issues read | 1 point | **Feasible with limits**: a fine-grained token sees only the owner's and public repositories, so review requests from private organization repositories are missed | count only |
| 4 | Key: notifications (US9) | unread count, "999+"; press opens the notifications page | REST `/notifications?per_page=1`, `Link rel="last"` | classic `notifications` only | 1, 0 on 304 | **Feasible with limits** (second token); **not in v1** (decision 1) | never titles; never marks read |
| 5 | Key: release downloads (US8) | downloads of matching assets; press opens the release | REST releases, sum of `assets[].download_count` filtered by pattern (checksum files inflate a plain sum) | Contents read (none for public) | 1, 0 on 304 | **Feasible** | public data for public repositories |
| 6 | Key: security alerts (US7) | open Dependabot alerts at or above a severity; press opens the security tab | GraphQL `vulnerabilityAlerts`; REST Dependabot alerts (cursor paging); code scanning returns 404 "no analysis found" where not set up | Dependabot alerts read (+ code / secret scanning) [repo or security_events] | 1-2 points | **Feasible**; needs filters: old repositories hold most open alerts | counts hidden by default on camera; never log advisory details |
| 7 | Key: issues (US3, a mode) | open issues (REST `open_issues_count` includes PRs, so GraphQL `issues(states: OPEN)`) | GraphQL | Issues read | 1 point | **Feasible** | count only |
| 8 | Knob / key: contributions (US6) | 16-week heatmap + streak; rotate scrolls weeks; press opens the profile | GraphQL `contributionCalendar` (days follow the account's time zone) | none beyond the token for public; private contributions with a fine-grained token **unverified** | 1 point | **Feasible** | counts include private work for the viewer |
| 9 | Knob: repository browser (US4) | name, CI symbol, PR / issue / alert counts; rotate = next repository; press = Actions; touch = repository | overview data | as 2, 3, 7 | 0 extra | **Feasible** | private names hidden by default |
| 10 | Knob: PR queue (US5) | "#12 repo", checks, review decision, draft; rotate scrolls; press opens | GraphQL search, 20 nodes with `statusCheckRollup` of the last commit | Pull requests read (+ rollup caveat) | 1 point | **Feasible**; most of the probed account's open PRs are in private repositories, so titles are off by default | titles off by default |
| 11 | Key: platform status (US10) | indicator and the affected component | Statuspage API | none | not GitHub's budget | **Feasible** | public |
| 12 | Key: token and budget (US11) | remaining budget, token expiry, "not configured" | `/rate_limit`, response headers | any | 0 | **Feasible** | no token shown |
| 13 | Key: traffic | clones / views, last 14 days | REST traffic | Administration read | 1 | **Feasible with limits**; out of scope for v1 | owner-only data |
| 14 | Key: Actions minutes / billing | minutes used this month | billing usage endpoint | Plan read [classic `user`] | 1 | **Not in v1**: 404 for this account with the probe token; unverified | - |
| 15 | Write actions (re-run, approve, merge, mark read) | - | REST writes | write permissions | - | **Excluded by policy** | - |
| 16 | Live push (webhooks) | instant updates | webhooks | a public endpoint | - | **Not feasible** without a server | - |

## Probes on the real service or device

All read-only, with the developer's GitHub CLI login in WSL (a classic OAuth token; scopes checked, token never
printed). Personal account with dozens of owned repositories (about a third private) and membership in several
organizations. Repository names are given only for public repositories.

| Date | Command or request (read-only) | Device / account | Result |
|---|---|---|---|
| 2026-12-22 | `gh api user`, `gh api rate_limit`, `gh auth status` (scopes only) | personal account | OK; core 5,000/h, GraphQL 5,000/h, search 30/min |
| 2026-12-22 | `GET /repos/{owner}/MiraBox-Pulsar-Mouse-Plugin/actions/runs?per_page=1`, then 5x with `If-None-Match` | public repository | 200 with a weak ETag; five 304s, `X-Ratelimit-Used` unchanged (free); the newest run was a skipped `workflow_run` helper |
| 2026-12-22 | `GET .../commits/main/check-runs`, `.../check-suites`, `.../status` | public repository | 12 check runs; the legacy combined status said `pending` with 0 statuses (misleading alone) |
| 2026-12-22 | GraphQL overview of owned repositories (rollup, open PRs, issues, alerts, latest release) | pages of 50 / 100 repositories | 1 point per page; 7.4 s / 9.4 s; one 502 at 100; split queries 2-5 s |
| 2026-12-22 | `GET /notifications?per_page=50` and `?per_page=1` (headers) | account | `X-Poll-Interval: 60`, `Last-Modified`; the `Link` last page gave a count in the thousands; most of the newest are `ci_activity`; nothing marked read |
| 2026-12-22 | GraphQL `search` counts (review requested, my PRs, assigned, Dependabot PRs) and the contribution calendar | account | 1 point; calendar days follow the account's time zone (the window ended at the account's local midnight, not UTC) |
| 2026-12-22 | `GET .../releases?per_page=100`, `.../releases/latest` | 3 public repositories | download counts per asset; checksum and source assets inflate a plain sum |
| 2026-12-22 | `GET .../dependabot/alerts?state=open`, `.../code-scanning/alerts`, `.../secret-scanning/alerts` | public repositories | cursor paging for Dependabot; code scanning 404 "no analysis found"; secret scanning 200 |
| 2026-12-22 | `GET .../traffic/views`, `.../traffic/clones` | public repository | 200, 14 days |
| 2026-12-22 | `GET /users/{user}/settings/billing/usage` | account | 404 (needs the classic `user` scope) |
| 2026-12-22 | `GET https://www.githubstatus.com/api/v2/status.json`, `components.json` | public | 200, ETag, `max-age=10` |
| 2026-12-22 | `where gh`, `gh auth status` on the Windows host | Windows 11 | gh installed and logged in (Windows keyring), scopes include `repo` |

No probe used a fine-grained token: none exists for this plugin yet (creating one is the user's action).

## Verified and unverified

- Verified on the real service: every endpoint above with a classic token; 304s are free; GraphQL costs and
  timings; counting notifications through the `Link` header; the calendar's time zone.
- Verified with fakes (2026-12-23, 518 tests, 98 % branch coverage): every request shape against a local fake
  GitHub server built from the documented and probed shapes; the request gate; the token only in API requests and
  nowhere in messages, logs or pictures; private names hidden; the whole plugin (`main.py`) between a fake Stream
  Dock and the fake server; the skill's `fake-streamdock.mjs` run on the simulated GitHub (every action, exact sizes).
- Verified locally only on Linux (not a release target): a PyInstaller one-file build of `main.spec` passed
  `scripts/exe_smoke.py` (keyring with the fail-only backend, certifi and Pillow bundled). The first CI builds failed
  at the licence step on a namespace package (`jaraco`, listed without a file); fixed, and setuptools (pulled in only
  through version-guarded imports for older Pythons) is left out of the binary; on Linux the step now reports only
  the system libraries Linux builds link (libgcc, libstdc++, zlib), which do not concern the Windows and macOS
  builds. The Windows and macOS
  builds, their smoke tests and their licence texts are left to CI (`build.yml`); not run yet (nothing is pushed).
- Not verified: the same calls with a **fine-grained** token (especially GraphQL `statusCheckRollup`, GraphQL
  search, `vulnerabilityAlerts` and private contributions); the plugin on the N4 Pro E (task T073, with the user);
  the GitHub App device flow (no app registered); `keyring` against the real Windows Credential Manager and macOS
  Keychain inside the frozen binaries; macOS altogether; `touchTap` on the device (upstream-only); whether GitHub
  sends `github-authentication-token-expiration` on every authenticated answer (the plugin reads it from any answer but
  clears it only from `GET /user` answers; check `/user`, `/rate_limit` and `/graphql` headers in T073). Pages open with
  Python's `webbrowser` (no upstream-only `openUrl`); a wake from sleep is detected from the wall clock (no
  upstream-only `systemDidWakeUp`).

## Tool and dependency versions (checked 2026-12-23)

The user asked for the latest versions of every dependency. Checked on 2026-12-23 with read-only requests:

- Python **3.12.16**: the newest 3.12 patch uv offers (`uv python list 3.12`). The project stays on 3.12, like its
  sibling plugins and the Stream Dock skill's default stack (one interpreter for the whole family of plugins, CI's
  recorded file lists in `tests/data`, and PyInstaller and keyring builds proven there); a newer minor is for a
  later maintenance run, when its support has settled.
- uv **0.14.0** (the latest release of astral-sh/uv; CI's setup-uv installs the latest).
- Python packages, the newest releases inside the `exclude-newer = "1 day"` cooldown (`uv lock`; lower bounds in
  `pyproject.toml` raised to them): Pillow 13.0.0, websocket-client 1.9.2, keyring 25.7.0, certifi 2026.11.20,
  PyInstaller 6.22.3, pytest 9.2.0, pytest-cov 7.1.0, ruff 0.17.8, websockets 17.4.
- GitHub Actions, each pinned to the commit of its latest release: actions/checkout v7.0.1, astral-sh/setup-uv
  v10.4.2, actions/upload-artifact v7.0.2, actions/download-artifact v8.0.2, actions/attest-build-provenance v4.2.2,
  py-cov-action/python-coverage-comment-action v4.7 (`gh api repos/<owner>/<repo>/releases/latest`, tags resolved to
  commits).
- Dev Container: `mcr.microsoft.com/devcontainers/base:ubuntu26.04` (the newest Ubuntu variant, base-ubuntu 3.0.14);
  features common-utils 2.7.2, git 1.3.8, github-cli 1.1.3, node 2.1.2, va-h uv 1.1.4, Claude Code 1.0.5, rtk 1.0.0
  (the latest of each; `devcontainer-lock.json`).

## Risks and safety rules

- Read-only: only `GET` and GraphQL queries; refuse `mutation`; never call the notification "mark read / done"
  endpoints; a test lists the allowed methods and paths (the allow-list goes into `contracts/github.md`).
- Secrets: the token only in the OS credential store (or the environment for tests); never in settings, logs,
  images, crash reports or the repository; `.gitignore` covers `credentials.env` and `.env` files.
- Privacy: the device is visible on camera when the user streams: private repository names, PR titles and alert
  counts stay hidden unless the user turns them on; logs contain status codes and counts, no titles.
- Budget: shared with gh and agents of the same user; serial requests; obey `retry-after` and `x-ratelimit-reset`
  and send nothing to a rate-limited resource before its reset; slow down below 20 %; stop polling hidden controls.
- GraphQL timeouts: pages of 50, one topic per query, halve on 502/504.
- Token expiry and revocation: "token" state on the controls (401); warn 14 days before expiry.
- Branding: no GitHub logo or Octocat in the icons; the README says the plugin is not affiliated with GitHub.
- macOS: Keychain prompts after updates of an unsigned binary; TLS roots.

## Decisions

Answered by the user on 2026-12-23 (the first three were the spec's `NEEDS CLARIFICATION` markers; the spec's
"Clarifications / Session 2026-12-23" records them too):

1. **Tokens**
   - **Decision**: one fine-grained, read-only token only; no classic `notifications` token. The unread
     notifications key (US9) is out of v1.
   - **Rationale**: the user chose the recommended option: a truly read-only token, one secret to manage.
   - **Alternatives considered**: a second classic token with only the `notifications` scope (it can mark
     notifications read; needed for US9).
2. **Organization repositories**
   - **Decision**: later; v1 covers only the repositories the user's own account owns.
   - **Rationale**: a fine-grained token covers one owner; about ten more tokens, some needing organization
     approval, are not worth it for v1; a GitHub App would cover organizations more easily later.
   - **Alternatives considered**: one fine-grained token per organization in v1.
3. **Default repository set** (CI overview, repository browser, alerts)
   - **Decision**: automatic: every owned, non-archived repository that uses GitHub Actions; the user can exclude
     repositories in the settings.
   - **Rationale**: the user chose the recommended option; repositories without CI would only add "no CI" noise.
   - **Alternatives considered**: all owned repositories; only a list the user picks.
4. **GitHub App with device flow for a public release**
   - **Decision**: not decided; kept as a later option. No constitution amendment now.
   - **Rationale**: v1 is for the user's own desk; the App needs registration and maintenance by the author.
   - **Alternatives considered**: register it now; stay with tokens for good.
5. **Verdict**: Go with limits (approved, see the top of this file).

Open technical questions for the plan (no user decision needed):

- Does GraphQL `statusCheckRollup` work with a fine-grained token? It decides between the 2-query GraphQL overview
  and per-repository REST polling.
- How to tell cheaply which repositories "use GitHub Actions" for the automatic set (for example the
  `total_count` of `GET /repos/{owner}/{repo}/actions/workflows?per_page=1` with an ETag, refreshed with the
  repository list, or a GraphQL check for a `.github/workflows` folder): to be decided and measured in the plan.

## Plan decisions

Added by the plan (2026-12-23), each as Decision / Rationale / Alternatives considered.

1. **HTTP client**: the standard library's `urllib.request` with an `ssl` context from certifi. Rationale: a few
   GET/POST calls with headers need no dependency; certifi gives the frozen macOS binary its TLS roots (the
   feasibility risk). Alternatives: requests or httpx (more dependencies and licences to ship), truststore (the OS
   store; kept in mind for corporate proxies).
2. **Credential store**: keyring 25 (Windows Credential Manager, macOS Keychain) behind a `TokenStore` port, with
   the lookup order environment -> keyring -> `credentials.env`. Rationale: research; tests use an in-memory store
   and subprocesses run with `PYTHON_KEYRING_BACKEND=keyring.backends.fail.Keyring`. Alternatives: Stream Dock
   global settings (plain text, upstream-only), a file only (plain text).
3. **Opening pages**: Python's `webbrowser` from the plugin process, behind a `Browser` port. Rationale: works on
   Windows and macOS for the signed-in user; Stream Dock's `openUrl` is upstream-only. Alternative: `openUrl`
   (to verify on the device later).
4. **Alerts through GraphQL only**: `vulnerabilityAlerts(states: OPEN)` severities per repository, for one
   repository or the automatic set. Rationale: one query instead of paging REST alerts per repository; one fewer
   REST path in the allow-list. Alternative: REST `dependabot/alerts` (cursor paging per repository).
5. **"Uses GitHub Actions"**: `GET /repos/{owner}/{repo}/actions/workflows?per_page=1` (`total_count > 0`) with an
   ETag, refreshed with the repository list every 30 minutes. Rationale: one cheap, mostly free (304) request per
   repository. Alternative: a GraphQL check for a `.github/workflows` folder (does not see disabled workflows the
   same way; more complex).
6. **CI rule**: runs of the newest commit that has counted runs; `failure`, `timed_out`, `startup_failure` and
   `action_required` fail; queued or in-progress runs make it "running"; `cancelled`, `skipped`, `neutral` and
   `stale` are ignored; failure beats running beats success. Rationale: the feasibility probe (a skipped helper
   run was the newest); a cancelled run is usually superseded. Alternative: the newest run alone (misleading).
7. **Pollers**: one per data key (`plan.md`), shared by every control, at the fastest interval asked for, stopped
   when nobody follows; one process-wide request lock; back-off 30 s doubling to 15 min; intervals tripled below
   20 % of a budget. Rationale: constitution principle VI. Alternative: one poller per control (System Monitor's
   pattern before its registry; wastes budget).
8. **Pictures**: Pillow, drawn at 4x and scaled down; the symbols are the exported glyph masks
   (`static/img/glyph-*.png`) tinted with the theme's state colour, with a blurred copy under them for the neon
   glow. Rationale: matches the approved mockups exactly and keeps one source (`design/final/`). Alternative:
   drawing every symbol again in Pillow (two sources to keep in step).
9. **Scope of the code**: the plugin only; no command line or library facade (not in the spec). The simulated
   GitHub (`GITHUB_MONITOR_SIMULATOR=1`) serves the fake Stream Dock runs, the frozen binary's smoke test and the
   README screenshots.
