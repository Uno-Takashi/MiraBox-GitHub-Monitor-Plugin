# Data model: GitHub Monitor

Names here are the names in the code (`src/github_monitor/`), the property inspector and the final mockups
(`design/states-*.json`).

## Action instance

One placed key or knob, identified by Stream Dock's `context`.

| Field | Type | Source | Notes |
|---|---|---|---|
| context | string | `willAppear` | unique per placed control |
| action | string | `willAppear` | `com.unotakashi.githubmonitor.<suffix>`; never renamed after a release |
| controller | `Keypad` / `Knob` | `willAppear` `payload.controller` | 144x144 key face or 176x112 control-bar segment |
| settings | object | `willAppear`, `didReceiveSettings`, `keyUp` | see Settings |
| visible | bool | `willAppear` / `willDisappear` | pollers run only for visible controls |
| position | int | knob turns | the shown item of a knob list (not saved) |

Suffixes and controllers: `ci`, `overview`, `counts`, `alerts`, `releases`, `status`, `budget` (Keypad); `repos`,
`queue` (Knob); `contributions` (Keypad and Knob).

## Settings (per action)

Every action has `theme`: `mono` (default) / `neon` / `status`. No setting ever holds the token.

| Action | Key | Type | Default | Property inspector control | Validation |
|---|---|---|---|---|---|
| ci | repo | string `owner/name` | "" | select filled with the token's repositories | must look like `owner/name`; "" = not configured |
| ci | branch | string | "" (the default branch) | text | git ref characters only |
| ci | workflow | string | "" (all workflows) | text, a file name such as `test.yml` | file name only |
| ci, counts, alerts, releases | alias | string | "" | text | shown instead of the repository name, at most 24 characters |
| ci, counts, repos, queue, alerts, releases | showPrivate | bool | false | checkbox | private repository names appear only when true |
| overview, repos, alerts | exclude | list of `owner/name` | [] | checkboxes filled with the token's repositories | unknown names are kept and ignored |
| repos, queue | aliases | string, lines `owner/name = alias` | "" | text area | malformed lines are ignored |
| counts | mode | `review` / `mine` / `dependabot` / `open` / `assigned` / `repo-issues` | `review` | select | `repo-issues` needs `repo` |
| counts | repo | string `owner/name` | "" | select | used by `repo-issues` only |
| queue | mode | `review` / `mine` | `review` | select | |
| queue | showTitles | bool | false | checkbox | titles appear only when true |
| alerts | repo | string `owner/name` | "" (the automatic set) | select | |
| alerts | minSeverity | `low` / `medium` / `high` / `critical` | `high` | select | |
| alerts | showCounts | bool | false | checkbox | the number appears only when true |
| releases | repo | string `owner/name` | "" | select | "" = not configured |
| releases | which | `latest` / `all` | `latest` | select | |
| releases | pattern | string | "" (all assets) | text, comma-separated globs such as `*.zip` | |

## Account (not a setting)

| Field | Type | Source | Notes |
|---|---|---|---|
| token | secret string | `GITHUB_MONITOR_TOKEN`, then the credential store, then `credentials.env` | never leaves the credentials adapter except in the `Authorization` header |
| source | `environment` / `keyring` / `file` / none | the lookup | shown in the property inspector |
| login | string | `GET /user` | shown in the property inspector only |
| expires_at | timestamp / None | `github-authentication-token-expiration` header | the expiry marker at 14 days or less |

## Readings (application, from the GitHub port)

| Reading | Fields | Read by |
|---|---|---|
| Repo | owner, name, private, archived, default_branch, pushed_at, html_url, uses_actions | `repos` |
| Run | id, head_sha, status, conclusion, html_url, path, created_at, updated_at, event, head_repo | `runs:*`, `overview` |
| CiSummary | state (`pass` / `fail` / `running` / `none`), url, finished_at, workflow | from runs (`domain/ci.py`) |
| RepoCounts | open_prs, open_issues, open_alerts (None when not readable) | `repo-counts` |
| PullRequest | number, repo, private, title, url, draft, review_decision, checks (`pass` / `fail` / `running` / `none`) | `queue:*` |
| Day | date, count, level 0 to 4 | `contributions` |
| AlertSummary | counts per severity | `alerts` |
| Asset | name, download_count | `releases:*` |
| PlatformStatus | indicator (`none` / `minor` / `major` / `critical`), description, component | `status` |
| Budget | resource, limit, remaining, reset_at | every response, `budget` |

Each poller hands out a `Feed`: `status` (see States), the last good `value`, `error` text, `reset_at` (rate limit)
and `updated_at`.

## View models (what a picture shows)

| Picture | Fields | Text drawn |
|---|---|---|
| KeyFace (layout B, 144x144) | glyph, tone, big, caption, tag, stale, expiring, theme | big value ("PASS", "7", "12d", "999+"), caption ("my-plugin", "to review"), tag ("LIMIT", "OFF", "TOKEN", "SET UP") |
| RepoBar (layout A, 176x112) | label, position, glyph, tone, value, note, prs, issues, alerts, age, stale, expiring, theme | label, "3/12", "passing", note, "PR 3", "IS 1", "AL !", "2m" |
| QueueBar (layout C) | number, position, line2, glyph, tone, checks, review, draft, thumb, stale, expiring, theme | "#128", "2/7", repository / title, "checks passing", review decision, "DRAFT" |
| HeatmapBar (layout D) | streak, today, today_tone, levels (16 x 7, or None), value, note, stale, theme | "streak 12d", "today 3", or "SET UP" |

Alerts on the repository browser: "!" when a repository has open alerts, "0" when none, "n/a" when they cannot be
read (the number itself only on the alerts key with `showCounts`).

Glyphs: `ci-pass`, `ci-fail`, `ci-running`, `ci-none`, `prs`, `contributions`, `alerts`, `releases`, `plugin`, `key`
(`static/img/glyph-*.png`, tinted). Tones: `pass`, `fail`, `running`, `count`, `warn`, `offline`, `faded`, `fg`.
ASCII text only.

## States and transitions

| State | Entered when | Left when | Picture |
|---|---|---|---|
| loading | a poller starts, nothing read yet | the first answer | `--`, faded |
| setup | no token | a token is connected, or one is found (looked for every 60 s, no request) | SET UP, key glyph in warn |
| token | 401 from GitHub | a new token is connected | TOKEN, key glyph in fail; polling stops |
| ok | a read succeeded | | the value (passing / failing / running / no-ci; counts) |
| rate-limited | 403 or 429 with no budget left, or an answer with nothing left | `retry-after` passed (at least 60 s, no upper cap) or `x-ratelimit-reset` passed (at least 60 s and at most an hour by this computer's clock), and a read succeeds | last value faded, RATE LIMIT hh:mm |
| offline | a network error or a 5xx | a read succeeds (back-off 30 s doubling to 15 min) | last value faded, OFFLINE |
| no-access | 404, or 403 without a rate limit | settings change | "no access" |
| not-configured | an action needs a repository and has none | a repository is chosen | "choose a repository" |
| private-hidden | (a label rule, not a state) a private repository with `showPrivate` off | | "private" or the alias |
| expiring | (a marker) the token expires within 14 days | | a small dot in warn |

Knob lists (repos, queue, heatmap weeks) move one item per tick and stop at their ends; several fast ticks
coalesce into one redraw.
