# Contract: GitHub Monitor -> GitHub and githubstatus.com

Everything GitHub Monitor sends, how it is encoded, where it comes from and what was verified. Every request in the
code is listed here and in the request gate (`src/github_monitor/domain/gate.py`); `tests/test_gate_contract.py`
fails when the two differ. Sources and reasoning: [../research.md](../research.md).

## Sources

| Source | What it covers | License / terms | Checked |
|---|---|---|---|
| [GitHub REST API 2022-11-28](https://docs.github.com/en/rest) | users, repositories, Actions workflows and runs, releases, rate limit | GitHub Terms of Service | 2026-12-22 |
| [GitHub GraphQL API](https://docs.github.com/en/graphql) | search counts and nodes, repositories, vulnerability alerts, contribution calendar | GitHub Terms of Service | 2026-12-22 |
| [Permissions for fine-grained tokens](https://docs.github.com/en/rest/authentication/permissions-required-for-fine-grained-personal-access-tokens) | read permissions per endpoint | GitHub Terms of Service | 2026-12-22 |
| [githubstatus.com API](https://www.githubstatus.com/api) | status and components | public | 2026-12-22 |

## Connection and authentication

- API base: `https://api.github.com`. `GITHUB_MONITOR_API_URL` may only name that same base or an `http://` base on
  127.0.0.1 or localhost (the tests' fake server): the token never goes to another host. Status base:
  `https://www.githubstatus.com` (`GITHUB_MONITOR_STATUS_URL`, same rule).
- Headers to the API: `Authorization: Bearer <token>`, `Accept: application/vnd.github+json`,
  `X-GitHub-Api-Version: 2022-11-28`, `User-Agent: GitHubMonitor-StreamDock/<version>`, `If-None-Match` when an
  ETag is known. To the status page: `Accept: application/json`, the same User-Agent, no token.
- One request at a time in the whole process (a lock); timeout 10 s; TLS roots from certifi; redirects are not
  followed (a redirected request would leave the allow-list).
- The token: `GITHUB_MONITOR_TOKEN`, then the OS credential store (keyring: service `com.unotakashi.githubmonitor`,
  user `github.com`), then `GITHUB_MONITOR_TOKEN=` in `credentials.env` next to the executable. A fine-grained
  personal access token, resource owner = the user, repository permissions read-only: Metadata, Actions,
  Contents, Issues, Pull requests, Dependabot alerts, and optionally Commit statuses (steps in `docs/token.md`).

## Requests used

| Name | Direction | Request | Encoding | Used by | Verified |
|---|---|---|---|---|---|
| viewer | read | `GET /user` | JSON: `login`; header `github-authentication-token-expiration` | connect, budget key, search queries | real service with a classic token, 2026-12-22 |
| repositories | read | `GET /user/repos?affiliation=owner&per_page=100&sort=pushed&page=N` | JSON array: `full_name`, `owner.login`, `name`, `private`, `archived`, `default_branch`, `pushed_at`, `html_url` | settings lists, the automatic set | shape from the REST reference; listing probed 2026-12-22 |
| workflows | read | `GET /repos/{owner}/{repo}/actions/workflows?per_page=1` | JSON: `total_count` | the automatic set (uses GitHub Actions) | REST reference, not probed |
| workflow runs | read | `GET /repos/{owner}/{repo}/actions/runs?branch=<b>&exclude_pull_requests=true&per_page=50` | JSON: `workflow_runs[]`: `id`, `head_sha`, `status`, `conclusion`, `html_url`, `path`, `event`, `head_repository.full_name`, `created_at`, `updated_at`; runs of pull request events or of another head repository (forks) do not count | CI status key, overview, repository browser | real service, 2026-12-22 (ETag 304s free); the fork filter with the fake server |
| latest release | read | `GET /repos/{owner}/{repo}/releases/latest` | JSON: `html_url`, `assets[]`: `name`, `download_count` | releases key | real service, 2026-12-22 |
| releases | read | `GET /repos/{owner}/{repo}/releases?per_page=100` | JSON array of releases | releases key (`which = all`) | real service, 2026-12-22 |
| rate limit | read | `GET /rate_limit` | JSON: `resources.core`, `resources.graphql`: `limit`, `remaining`, `reset` | budget key | real service, 2026-12-22 (does not count) |
| GraphQL | read | `POST /graphql` with `{"query": <document>, "variables": {...}}`; the documents in `adapters/github/queries.py`: `search_counts(n)` (generated aliases q0.., one variable each), `PULL_REQUEST_QUEUE`, `REPOSITORY_COUNTS`, `alerts(n)` (aliases r0.., owner and name variables, 20 repositories per query, 100 alerts each) and `ALERTS_PAGE` (the next 100 of one repository, by `pageInfo.endCursor`), `CONTRIBUTIONS` | JSON `data`, `errors` | counts, queue, repository browser, alerts, contributions | search, counts and calendar probed 2026-12-22 with a classic token |
| status | read | `GET https://www.githubstatus.com/api/v2/status.json` | JSON: `status.indicator`, `status.description` | status key | real service, 2026-12-22 |
| components | read | `GET https://www.githubstatus.com/api/v2/components.json` | JSON: `components[]`: `name`, `status` | status key, when not operational | real service, 2026-12-22 |

The request gate's allow-list, exactly (method, destination, path pattern):

| Method | Destination | Path |
|---|---|---|
| GET | api | `/user` |
| GET | api | `/user/repos` |
| GET | api | `/repos/{owner}/{repo}/actions/workflows` |
| GET | api | `/repos/{owner}/{repo}/actions/runs` |
| GET | api | `/repos/{owner}/{repo}/releases` |
| GET | api | `/repos/{owner}/{repo}/releases/latest` |
| GET | api | `/rate_limit` |
| POST | api | `/graphql` (only a document without `mutation` or `subscription`) |
| GET | status | `/api/v2/status.json` |
| GET | status | `/api/v2/components.json` |

`{owner}` and `{repo}` match `[A-Za-z0-9._-]+`.

## Errors and limits

| Code / condition | Meaning | What the plugin does |
|---|---|---|
| 304 | not modified (ETag) | the cached body; does not count against the budget |
| 401 | token invalid, expired or revoked | TOKEN on every control that needs it; polling stops until a new token |
| 403 or 429 with `x-ratelimit-remaining: 0` or `retry-after`; an answer with `x-ratelimit-remaining: 0`; GraphQL `RATE_LIMITED` | rate limited | the resource (`core` or `graphql`) is blocked until `x-ratelimit-reset` / `retry-after` (`retry-after` is relative and obeyed as given, at least 60 s, with no upper cap; `x-ratelimit-reset` and the learnt GraphQL reset for `RATE_LIMITED` are absolute times by GitHub's clock: one already past by this computer's clock counts as 60 s, one more than an hour away as an hour; no reset named: 60 s): every poller of it, including requests already waiting, shows RATE LIMIT and nothing is sent before the reset |
| 403 otherwise, 404 | no access (permission or repository) | "no access" |
| 5xx, timeout, network error | GitHub or the network unavailable | OFFLINE, last value faded, back-off 30 s doubling to 15 min |
| GraphQL `errors` with partial `data` | a field the token cannot read (for example alerts) | the readable part is used; the rest shows "n/a" |

Rate limits: REST 5,000 requests and GraphQL 5,000 points per hour, shared with the user's other tools; intervals
in `plan.md`; tripled below 20 % remaining.

## Safety rules

- Only the requests above are sent, enforced by the gate (constitution principle I); there is no write endpoint at
  all in the allow-list; GraphQL documents with `mutation` or `subscription` are refused.
- Never sent: anything that re-runs, cancels, merges, approves, comments, creates, edits, dismisses, subscribes or
  marks notifications read; no request to `api.github.com/notifications`.
- The token is sent only to the API base, never to the status page.
- Tests and CI never reach GitHub: the fake server, the simulator and the gate tests.

## Untested

- Every request with a **fine-grained** token (the probes used a classic token), in particular GraphQL
  `statusCheckRollup` in the queue and `vulnerabilityAlerts`; the plugin treats missing fields as "n/a".
- The workflows count request (from the REST reference only).
