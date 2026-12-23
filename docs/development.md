# Development

## Set-up

```bash
uv sync                          # Python 3.12 (.python-version) and the locked dependencies
uv run pytest -q                 # tests with branch coverage (fails under 90 %); no token, network or device needed
uv run ruff check . && uv run ruff format --check .
```

On a PC with network-filtering software that inspects local traffic (seen on Windows), a few of the
tests that talk to the local fake GitHub server may fail with `Offline: network: ConnectionResetError`, different ones
on every run: the standard library alone sees the same resets on such a PC. CI's runners do not have that software.
The comparison of `docs/images` runs on Linux only (Pillow draws text slightly differently on Windows and macOS).

Tests never reach github.com or githubstatus.com: they use a local fake GitHub server (`tests/fakes/github_server.py`),
an in-memory GitHub (`tests/application/github_fake.py`), the simulated GitHub and a fake Stream Dock. Every subprocess
test sets `PYTHON_KEYRING_BACKEND=keyring.backends.fail.Keyring`, so no test touches your credential store.

### Dev Container

`.devcontainer/` runs everything on the simulated GitHub (`GITHUB_MONITOR_SIMULATOR=1`): no token, no network, no
device. Your `~/.claude` and `~/.config/gh` are bind-mounted.

### Maintenance and releases

`.claude/skills/maintenance/SKILL.md` (`/maintenance`) and `.claude/skills/release/SKILL.md` (`/release`).

## Layers and the dependency rule

`src/github_monitor/`, enforced by `tests/test_architecture.py`:

```
domain  <-  application  <-  adapters  <-  composition root (main.py)
```

- `domain/`: pure rules (no I/O, threads or clocks): `gate` (the request allow-list), `ci`, `repos`, `privacy`,
  `counts`, `contributions`, `alerts`, `releases`, `pulls`, `status`, `budget`, `text`, `errors`.
- `application/`: `ports` (GitHub, StatusPage, TokenStore, Browser, Clock, Scheduler, Log), `monitor` (one shared
  poller per data key: back-off, rate-limit waits, slow-down, wake from sleep), `feeds` (the data keys, their fetches
  and intervals), `account` (connect and disconnect the token).
- `adapters/`: `github/` (transport over urllib with the gate, ETags and one request at a time; GraphQL queries;
  the gateway), `statuspage`, `credentials/` (environment, keyring, file, chain, memory), `simulator/`, `system/`
  (browser, clock), `render/` (Pillow pictures from plain view models), `streamdock/` (runtime from the MiraboxSpace
  SDK, actions, presenter, settings, the property inspector's answers).
- `main.py`: wires the real GitHub (or the simulator) into the plugin. The root `main.py` only puts `src` on the path.

## Running with the simulated GitHub

```bash
GITHUB_MONITOR_SIMULATOR=1 node <skill>/scripts/fake-streamdock.mjs --plugin-dir com.unotakashi.githubmonitor.sdPlugin -- uv run python main.py
uv run python scripts/exe_smoke.py -- python main.py      # the same smoke test CI runs against the binaries
```

Scenarios: `1` (normal), `setup` (no token), `offline`, `ratelimit`, `token`. `<skill>` is the
`building-streamdock-integrations` folder of the Stream Dock skill. Other variables: `GITHUB_MONITOR_TOKEN`,
`GITHUB_MONITOR_API_URL` / `GITHUB_MONITOR_STATUS_URL` (only the real bases, or http on 127.0.0.1 or localhost for
tests: the token never goes to another host),
`GITHUB_MONITOR_CREDENTIALS_FILE`, `GITHUB_MONITOR_LOG_DIR`, `GITHUB_MONITOR_OPEN_LOG` (pages a press would open are
written to this file instead; tests).

## Building

PyInstaller does not cross-compile: build the Windows binary on Windows and the macOS binary on macOS (CI does both).

```bash
uv run pyinstaller --noconfirm main.spec                  # dist/GitHubMonitor.exe or dist/GitHubMonitor
uv run python scripts/exe_smoke.py                        # the binary against a fake Stream Dock
uv run python scripts/licenses.py --platform windows-x86_64 --build build/main --out dist/THIRD_PARTY_LICENSES-windows-x86_64.txt
uv run python scripts/package.py plugin --win dist/GitHubMonitor.exe --licenses dist/THIRD_PARTY_LICENSES-windows-x86_64.txt
```

From WSL, build Windows with the Windows `uv.exe` in a Windows clone of the repository. To try a build, quit MiraBox
Stream Dock completely, unzip `dist/com.unotakashi.githubmonitor.sdPlugin.zip` into
`%APPDATA%\HotSpot\StreamDock\plugins\` and start Stream Dock again (it reads the manifest only at start-up).

## Images

- Device icons and glyph masks: `design/final/*.svg` (from `design/tools/make_final.py`), exported with
  `uv run python scripts/export_icons.py --chrome <chrome> --workdir <folder>` (headless Chrome; from WSL the
  Windows one with a Windows work folder). Commit the PNGs.
- README pictures: `uv run python scripts/screenshots.py` (CI fails when `docs/images` is stale).
- Design history and the user's choices: [specs/001-github-monitor/design.md](../specs/001-github-monitor/design.md).

## Releasing

CI (`ci.yml`) runs the checks (`test.yml`) and builds both binaries (`build.yml`) on pushes to `main` and pull
requests. A `v*` tag runs both again and publishes one zip with checksums and build provenance (`release.yml`).
Bump the version in `pyproject.toml`, the manifest and `src/github_monitor/_version.py` together, and add the
CHANGELOG section first (the release skill does all of it).

## Specs

The feature was planned with GitHub Spec Kit: [specs/001-github-monitor/](../specs/001-github-monitor/) holds the
spec, research (feasibility, sources, probes, decisions), design, plan, data model, contracts, quickstart and tasks;
the project's rules are in [.specify/memory/constitution.md](../.specify/memory/constitution.md). A change to the
plugin's behaviour starts as a new feature folder (`speckit-specify`); before `speckit-plan` and the later commands
in a fresh clone, write `.specify/feature.json` with `{"feature_directory": "specs/<NNN-name>"}`.
