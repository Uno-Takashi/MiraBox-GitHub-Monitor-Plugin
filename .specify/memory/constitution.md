# GitHub Monitor Plugin Constitution

## Core Principles

### I. GitHub is read-only; real accounts are protected (NON-NEGOTIABLE)

- The plugin only reads from GitHub. It MUST send nothing but `GET` requests to the REST API and query
  documents to the GraphQL API; the client MUST refuse a GraphQL document that contains a `mutation` or a
  `subscription` before it leaves the process.
- Every request MUST pass one allow-list in the domain layer (the request gate): HTTP method, host and path
  pattern, exactly as listed in `specs/*/contracts/github.md`. Anything else is refused and logged by its
  method and path pattern only.
- Never sent, whatever the token allows: re-running or cancelling workflows, merging, approving or commenting
  on pull requests, creating or editing issues, releases or labels, marking notifications read or done
  (`PUT /notifications`, `PATCH`/`DELETE /notifications/threads/*`, `PUT /repos/*/*/notifications`), changing
  subscriptions, dismissing alerts, and any `POST`, `PUT`, `PATCH` or `DELETE` to `api.github.com`. A later
  feature that needs a write (for example the OAuth device flow's two `POST`s to `github.com/login/...`) MUST
  amend this principle and the contract first.
- Tests, CI and development runs MUST NOT call `api.github.com`, `github.com` or `www.githubstatus.com`: they use
  a local fake GitHub server, recorded or hand-written fixtures and a fake Stream Dock. Read-only probes of the
  user's real account run only with the user's consent, one request at a time, and never print a token.

Rationale: a status display has no reason to change anything; a bug or a stolen settings file must not be able
to change code, issues, runs or notification state.

### II. Credentials stay private

- The plugin MUST read GitHub tokens only from, in this order: an environment variable reserved for tests and
  development (never the generic `GITHUB_TOKEN`), the operating system's credential store (Windows Credential
  Manager, macOS Keychain), or a file the user created next to the executable. A token typed into the property
  inspector is sent to the plugin once, verified, stored in the credential store and never sent back.
- Tokens MUST NOT be written to Stream Dock settings or profiles, logs, crash reports, images, the repository,
  test fixtures or command output, and MUST NOT be sent anywhere but `api.github.com` over HTTPS (never to the
  status page, the property inspector or a fake server in a test that could be pointed elsewhere).
- Least privilege: the documentation recommends a fine-grained personal access token with read-only
  permissions; any broader token (a classic token, another tool's login) is opt-in and documented as broader.
- No one reads another application's token store (for example the GitHub CLI's) or a credentials file they
  did not create without the user's explicit consent, and no `.env` file is ever opened.

### III. Private by default on camera

- The device is visible when the user streams or shares a screen. By default the plugin MUST NOT draw the
  names of private repositories, pull request or issue titles, notification titles, alert counts or
  details or the login of the account; it shows counts, states and the names of public repositories or aliases the user
  typed. Each of these is shown only after the user turns on its setting.
- Logs hold status codes, counts, durations and path patterns only: no titles, repository names of private
  repositories, advisory details or tokens.
- Screenshots, fixtures and examples in the repository use invented data, never the user's real account.

### IV. Test-first against fakes

- Tests are written before the code they cover and fail first. Every user story has unit tests (domain and
  application), adapter tests against the fake GitHub server and the fake credential store, and an
  end-to-end test that starts the plugin between a fake Stream Dock and the fake GitHub server.
- The suite MUST pass with the network off and no Stream Dock running. Tests are organised by layer
  (`tests/domain`, `tests/application` with in-memory fakes, `tests/adapters/*`, `tests/e2e`).
- Quality bar (as in the Corsair Headset plugin): `pytest` with branch coverage at or above 90 % (the run fails
  below it), `ruff check` and `ruff format --check` with line length 120, a test that enforces the dependency
  rule, a test that the versions agree, and a test that lists every method and path the request gate allows.

### V. Clean Architecture

- `domain <- application <- adapters <- composition roots`. The domain is pure Python (no I/O, threads, clocks,
  HTTP, Pillow or WebSocket). Application code reaches time, HTTP and storage only through ports
  (`typing.Protocol`). GitHub, the status page, the credential store, rendering and Stream Dock live in
  adapters; the renderer takes plain view models and imports neither the domain nor the application.
- `tests/test_architecture.py` fails when an inner layer imports an outer one.
- Network calls run off the WebSocket thread. Controls that show the same data share one poller and one cache.

### VI. A good API citizen

- The user's hourly API budget is shared with every other tool acting for them (the GitHub CLI, agents). The
  plugin MUST use conditional requests where GitHub offers them, send requests one at a time, obey
  `retry-after`, `x-ratelimit-reset` and, where an endpoint sends it, `X-Poll-Interval`, send nothing to a
  rate-limited resource before its reset, slow down when less than 20 % of a budget remains, and stop polling for
  controls that are not visible.
- After any failure the last value stays on screen, marked stale; the plugin never retries in a tight loop.

### VII. Verified facts only

- Every statement about Stream Dock, GitHub's APIs or token permissions is verified (say the device, OS,
  versions and date) or labelled "upstream" with its source, or "CI only". Documents and specs match the code;
  unverified behaviour (for example anything tried only with a classic token) is written down as unverified.

## Product Constraints

- Unofficial: the README's first paragraph says the plugin is not affiliated with, endorsed by or sponsored by
  GitHub or MiraBox. "GitHub" is used only to say what the plugin works with. No GitHub logo, Octocat, mark or
  look-alike appears in icons, images or the store listing; icons are original, generic symbols.
- The user makes every user-facing choice: the spec, go / no-go, icons, colours, the control-bar layout, which
  repositories count, and releases. The control bar and keys default to mono (white on black); colour themes
  are optional settings.
- Action UUIDs never change after a release. Versions agree in `pyproject.toml`, `manifest.json` and the version
  module.
- Stack: Python 3.12, websocket-client, Pillow, PyInstaller built per OS in CI; licence MIT, with the licences of
  bundled packages in `THIRD_PARTY_NOTICES.md`.
- Supported: MiraBox Stream Dock 3.10.206 or later on Windows 11 (the device verified is an N4 Pro E) and
  macOS 11 or later (built and smoke-tested by CI only; `docs/testing-macos.md` until tried on a Mac).

## Development Workflow

- Spec Kit flow per feature: specify, clarify, research and feasibility (approved by the user before any
  design or code), design, plan, tasks, analyze, implement, converge. Documents live in `specs/<NNN-name>/`.
- English for code, comments, documents, UI strings and commit messages; Conventional Commits.
- Installing anything outside the project, quitting MiraBox Stream Dock, copying into its plugins folder,
  pushing, tagging and publishing happen only with the user's consent.
- CI runs the tests, lint and the per-OS builds on every push and pull request; GitHub Actions are pinned to
  commit SHAs.

## Governance

This constitution overrides other practices in this repository. Amendments go through `speckit-constitution`
with a version bump (MAJOR for removing or redefining a principle, MINOR for a new principle or materially
expanded guidance, PATCH for wording) and a note in the pull request. Every plan re-checks these principles in
its Constitution Check; reviews of pull requests check the request gate, the never-send list and the privacy
defaults. Runtime guidance for agents lives in `AGENTS.md`.

**Version**: 1.0.1 | **Ratified**: 2026-12-22 | **Last Amended**: 2026-12-23
