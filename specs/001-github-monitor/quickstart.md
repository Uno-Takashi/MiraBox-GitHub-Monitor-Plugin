# Quickstart: GitHub Monitor

## Prerequisites

- uv and Python 3.12; Node.js 18+ for the Stream Dock skill's checks (`<skill folder>` below is the skill's
  `building-streamdock-integrations` folder); set-up in [docs/development.md](../../docs/development.md).
- No token, network or device for scenarios 1 to 4.

## 1. Tests (no device, no network)

    uv run --frozen pytest -q
    uv run --frozen ruff check . && uv run --frozen ruff format --check .

Expected: all pass, branch coverage at least 90 %.

## 2. The plugin folder

    node <skill folder>/scripts/check-plugin.mjs com.unotakashi.githubmonitor.sdPlugin

Expected: no errors (warnings: no `Software` entry; the binaries are added by packaging).

## 3. Against a fake Stream Dock and the simulated GitHub

    GITHUB_MONITOR_SIMULATOR=1 node <skill folder>/scripts/fake-streamdock.mjs --plugin-dir com.unotakashi.githubmonitor.sdPlugin -- uv run --frozen python main.py

Expected: the plugin registers; every action sends a picture; every image is 144x144 (keys) or 176x112 (knobs).

## 4. End to end against the fake GitHub server

    uv run --frozen pytest -q tests/e2e

Expected: `main.py` registers with a fake Stream Dock, every action draws at its exact size, the CI key turns from
running to failing as the fake server's runs change, the pull request queue knob turns to the second pull request, the
presses record the run and that pull request (`GITHUB_MONITOR_OPEN_LOG`, no browser), the property inspector gets the
account and the repositories, and the fake server received only requests on the allow-list, with the token only in API
requests.

## 4b. The binary's smoke test (the same check CI runs on the Windows and macOS builds)

    uv run --frozen python scripts/exe_smoke.py -- python main.py

Expected: "smoke test passed" for the normal and setup scenarios.

## 5. On the device (with the user)

1. Create the fine-grained token as in [docs/token.md](../../docs/token.md).
2. Quit MiraBox Stream Dock completely (tray icon, Quit); install the build (unzip into
   `%APPDATA%\HotSpot\StreamDock\plugins\`); start Stream Dock.
3. Place a CI Status key, open its settings, paste the token into "Token" and press Connect: the panel shows
   "Connected as <login>" and the expiry date.
4. Choose a repository: the key shows PASS, FAIL or RUN within a minute; press it: the run opens in the browser.
5. Place the Repository Browser on a knob: turn it, check the CI symbols and counts; private names show "private".
6. Check each user story's acceptance scenarios in `spec.md` and the themes (mono, neon, status).

Record what was seen (device, Stream Dock version, OS, date) in `research.md`, "Verified and unverified". macOS:
[docs/testing-macos.md](../../docs/testing-macos.md).
