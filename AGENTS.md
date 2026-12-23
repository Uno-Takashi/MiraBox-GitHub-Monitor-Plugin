# AGENTS.md

Guidance for AI coding agents (Claude Code, Codex, Copilot and others) working on this repository. Humans: see
[README.md](README.md) and [docs/development.md](docs/development.md).

## What this is

GitHub Monitor: a read-only MiraBox Stream Dock plugin written in Python and packaged with PyInstaller as
`GitHubMonitor.exe` (Windows) and `GitHubMonitor` (macOS). Ten actions show the user's GitHub account on keys
(144x144) and N4 Pro knobs (the control bar, 176x112): CI status, CI overview, pull request and issue counts, a
repository browser knob, a pull request queue knob, contributions (key and heatmap knob), security alerts, release
downloads, GitHub's platform status and the token's API budget. It reads GitHub's REST and GraphQL APIs with a
fine-grained, read-only token kept in the OS credential store, and githubstatus.com without a token. A press opens a
page in the browser; nothing on GitHub ever changes. Unofficial; not affiliated with GitHub or MiraBox.

The project's rules are the Spec Kit constitution, [.specify/memory/constitution.md](.specify/memory/constitution.md);
the feature's documents are in [specs/001-github-monitor/](specs/001-github-monitor/).

## Commands

```bash
uv sync                                   # set up
uv run pytest -q                          # tests with branch coverage (fails under 90 %); no token, network or device
uv run ruff check . && uv run ruff format --check .
uv run python scripts/exe_smoke.py -- python main.py     # the plugin against a fake Stream Dock, simulated GitHub
uv run python scripts/screenshots.py      # after changing adapters/render or the presenter (CI checks docs/images)
uv run python scripts/export_icons.py --chrome <chrome> --workdir <dir>   # after changing design/final/*.svg
```

Building: `uv run pyinstaller --noconfirm main.spec` (on Windows or macOS), then `scripts/exe_smoke.py`,
`scripts/licenses.py` and `scripts/package.py plugin`. CI (`ci.yml`) runs `test.yml` and `build.yml` on pushes to
`main` and pull requests; a `v*` tag publishes a release (`release.yml`). Environment: `.devcontainer/` (the
simulated GitHub). Periodic maintenance: `.claude/skills/maintenance/SKILL.md`; releases:
`.claude/skills/release/SKILL.md`.

## Layers (Clean Architecture)

`src/github_monitor/`, with the dependency rule enforced by `tests/test_architecture.py`:

```
domain  <-  application  <-  adapters  <-  composition root (main.py)
```

- `domain/`: pure Python (only `__future__`, `collections`, `dataclasses`, `datetime`, `enum`, `fnmatch`, `math`,
  `re`, `typing`): `gate` (the request allow-list), `ci`, `repos`, `privacy`, `counts`, `contributions`, `alerts`,
  `releases`, `pulls`, `status`, `budget`, `text`, `errors`.
- `application/`: imports only the domain (and `threading`): `ports`, `monitor` (`Poller`, `PollerRegistry`,
  `Feed`, `Subscription`), `feeds` (data keys, fetches, intervals), `account`.
- `adapters/`: `github/` (`transport`: urllib + certifi, the gate before every request, ETags, one request at a time,
  error kinds without paths or tokens; `queries`: the GraphQL documents; `gateway`), `statuspage`, `credentials/`
  (`stores`: environment, keyring, file, chain, memory), `simulator/`, `system/` (browser, clock), `render/` (the
  pictures from plain view models; imports no domain or application), `streamdock/` (`runtime/` from the MiraboxSpace
  SDK, `actions/` (one `GitHubAction` for all ten kinds), `presenter`, `settings`, `inspector`, `services`).
- `main.py` wires the real GitHub, or the simulator (`GITHUB_MONITOR_SIMULATOR`), into the plugin.
- `com.unotakashi.githubmonitor.sdPlugin/`: manifest (10 actions), the property inspector (`index.html`, `pi.js`:
  binds `data-setting` fields, sends the token once with `connect`), the icons and glyph masks from `design/final/`.

## Rules

- **Read-only GitHub** (constitution I). Every request goes through `domain/gate.py`, whose allow-list must equal the
  table in `specs/001-github-monitor/contracts/github.md` (`tests/test_gate_contract.py`). Only GET and GraphQL
  queries; never a write, never `mutation`, never a notification marked read. A new request is added to the gate and
  the contract in the same change, and only if it reads.
- **Credentials** (II). The token comes from `GITHUB_MONITOR_TOKEN`, the credential store (keyring) or a
  `credentials.env` the user created; it is saved only to the credential store after GitHub accepted it, and never
  appears in settings, logs, pictures, error messages, test fixtures or command output. Never read, print or copy a
  `.env` or `credentials.env` file, and never use the user's token or the GitHub CLI's.
- **Privacy on camera** (III). Labels go through `domain/privacy.py`: private repository names, titles, alert counts
  and the login stay hidden by default; a repository whose visibility is unknown counts as private. Logs name pollers
  by kind and number, never by repository.
- **Tests against fakes** (IV). Tests never reach github.com or githubstatus.com; subprocess tests set
  `PYTHON_KEYRING_BACKEND=keyring.backends.fail.Keyring`. Every behaviour change comes with tests; coverage at least
  90 % (branch), ruff clean. Never replace `time.sleep` itself (`tests/conftest.py` fails a test that does).
- **API budget** (VI). Keep ETags, the single request lock, the waits for `retry-after` / `x-ratelimit-reset`, the
  slow-down below 20 % and "no polling for hidden controls".
- **MiraBox Stream Dock.** Do not copy into its plugins folder, quit it or restart it unless the user asks.
- **Pictures.** Change drawing only in `adapters/render`, the content only in the presenter; keep the chosen designs
  (key face B, control bars A, C, D; themes mono (default), neon, status; ASCII text). Regenerate `docs/images`.
- **Versions.** `pyproject.toml`, `manifest.json` and `src/github_monitor/_version.py` agree (`tests/test_versions.py`).
  Never rename an action UUID or a setting key. Add a `CHANGELOG.md` entry for user-visible changes.
- **Threads.** Reads and credential-store calls happen only in the pollers' background jobs and the inspector's
  jobs, never on the WebSocket thread; the inspector's jobs always answer and log an unexpected failure by its type
  only.
- **Language.** English everywhere; "MiraBox Stream Dock" in prose. Conventional Commits.

## Gotchas

- GitHub's fine-grained tokens cannot read notifications or the Checks API and cover one owner: no notifications key,
  CI from Actions workflow runs, organizations later (research.md).
- The newest workflow run may be a skipped helper: `domain/ci.py` decides by the newest commit with counted runs.
- The runs API's `branch` filter matches `head_branch`, which for a fork's pull request is the fork's branch name:
  `domain/ci.py` drops pull request events and runs of another head repository.
- A rate limit blocks its whole resource (`core` or `graphql`) in the transport until the reset: no poller sends
  anything to it meanwhile.
- A GraphQL field the token cannot read comes back as an error with partial data: show "n/a", do not fail the read.
- Stream Dock must be quit before replacing `GitHubMonitor.exe`, and reads the manifest only at start-up.
- The packaged Windows plugin has no console; logs go to `logs/plugin.log` next to the executable
  (`GITHUB_MONITOR_LOG_DIR` moves them).
- `docs/images` is compared byte for byte on Linux only (Pillow's text differs by platform). On a Windows PC with
  network-filtering software, loopback HTTP tests may fail at random with `ConnectionResetError`; CI is the
  reference.
- `setImage` has no state field: the actions resend the whole picture when anything changes and skip identical ones.
