# GitHub Monitor for MiraBox Stream Dock

[![CI](https://github.com/Uno-Takashi/MiraBox-GitHub-Monitor-Plugin/actions/workflows/ci.yml/badge.svg)](https://github.com/Uno-Takashi/MiraBox-GitHub-Monitor-Plugin/actions/workflows/ci.yml)
[![Coverage](https://raw.githubusercontent.com/Uno-Takashi/MiraBox-GitHub-Monitor-Plugin/python-coverage-comment-action-data/badge.svg)](https://github.com/Uno-Takashi/MiraBox-GitHub-Monitor-Plugin/tree/python-coverage-comment-action-data)
[![Release](https://img.shields.io/github/v/release/Uno-Takashi/MiraBox-GitHub-Monitor-Plugin)](https://github.com/Uno-Takashi/MiraBox-GitHub-Monitor-Plugin/releases/latest)
[![Downloads](https://img.shields.io/github/downloads/Uno-Takashi/MiraBox-GitHub-Monitor-Plugin/total)](https://github.com/Uno-Takashi/MiraBox-GitHub-Monitor-Plugin/releases)
![Platforms](https://img.shields.io/badge/platform-Windows%20%7C%20macOS-informational)
![Python](https://img.shields.io/badge/python-3.12-3776AB?logo=python&logoColor=white)
[![Ruff](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/astral-sh/ruff/main/assets/badge/v2.json)](https://github.com/astral-sh/ruff)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)

**Unofficial**: this project is not affiliated with, endorsed by or sponsored by GitHub or MiraBox. "GitHub" is used
only to say what the plugin works with; it uses no GitHub logo.

A [MiraBox Stream Dock](https://www.mirabox.com/) plugin that shows your GitHub account at a glance on keys and on the
N4 Pro's knobs: **CI results, pull requests and issues waiting for you, security alerts, release downloads, your
contributions** and **GitHub's own status**. It only reads: a press opens the page in your browser, and nothing on
GitHub ever changes.

![Keys in the neon theme](docs/images/keys-neon.png)

![Knobs in the status theme](docs/images/knobs-status.png)

## Actions

| Action | On | Shows | Press / turn |
|---|---|---|---|
| **CI Status** | key | PASS, FAIL or RUN for one repository's branch (the newest commit; skipped helper runs do not count) | press: open the run (the failing one first) |
| **CI Overview** | key | how many of your repositories fail or run CI ("1 failing, 1 running", "all passing") | press: open the first failing run |
| **Pull Requests & Issues** | key | a count: awaiting your review (default), your open PRs, Dependabot PRs, all open PRs in your repositories, issues assigned to you, one repository's open issues; "999+" above 999 | press: open the list |
| **Repository Browser** | knob | one repository at a time: CI state, branch, open PRs, issues, alerts ("!" when there are any), age of the last run | turn: next / previous (stops at the ends); press: its Actions page; tap the screen: the repository |
| **Pull Request Queue** | knob | the pull requests awaiting your review (or yours): number, repository, checks, review decision, draft | turn: scroll; press: open the pull request |
| **Contributions** | key or knob | key: your streak and today's count; knob: the last 16 weeks as a heatmap | knob turn: scroll back by weeks; press: your profile |
| **Security Alerts** | key | open Dependabot alerts at or above a severity (default high): the worst severity, the number only if you allow it | press: the repository's security page |
| **Release Downloads** | key | downloads of a repository's latest (or all) releases, counting only assets that match a pattern such as `*.zip` | press: the release |
| **GitHub Status** | key | githubstatus.com: OK, MINOR, MAJOR or CRITICAL and the affected component (needs no token) | press: the status page |
| **Token & API Budget** | key | the hourly API budget left and the days until the token expires | press: GitHub's token settings |

The CI Overview, Repository Browser and Security Alerts count your own repositories that use GitHub Actions and are
not archived; you can leave some out in the settings. Repositories of organizations are not covered yet.

Every picture has three themes: **mono** (white on black, like Stream Dock's own knobs; the default), **neon** (blue
and violet with a soft glow, states in their colours) and **status** (white, states in colour). When something goes
wrong the last value stays, dimmed, with the reason:

![Problem states on keys](docs/images/key-states.png)

![Problem states on a knob](docs/images/knob-states.png)

| Shows | Means | What to do |
|---|---|---|
| SET UP, "add a token" | no token yet | connect one (below); a press opens [docs/token.md](docs/token.md) |
| TOKEN, "expired" | GitHub refused the token (expired or revoked) | create a new one and connect it |
| LIMIT / RATE LIMIT hh:mm | the hourly API budget is used up (it is shared with your other tools, such as `gh`) | nothing: the plugin waits until hh:mm |
| OFF / OFFLINE | GitHub or the network cannot be reached | nothing: it retries by itself (30 s, then less often) |
| "no access" | the token cannot see that repository | give the token access to it, or choose another |
| "n/a" (alerts) | the token cannot read Dependabot alerts there | add the Dependabot alerts permission, or ignore |
| "private" | a private repository, hidden for streams | turn on "Show private repository names", or give it an alias |
| a small yellow dot | the token expires within 14 days | create a new token before then |

## Requirements

- MiraBox Stream Dock 3.10.206 or later on **Windows 10/11** or **macOS 11 or later** (Apple silicon). Tried on an N4
  Pro E with Windows 11; the macOS build is made and smoke-tested by CI only (see [Untested](#untested)).
- A GitHub account and a fine-grained, read-only token ([docs/token.md](docs/token.md)).

## Install

Until the first release, build the plugin yourself ([docs/development.md](docs/development.md), "Building"). Then:

1. Download `com.unotakashi.githubmonitor.sdPlugin.zip` from the [latest release](https://github.com/Uno-Takashi/MiraBox-GitHub-Monitor-Plugin/releases/latest)
   and check it against `SHA256SUMS.txt` (and, if you like, `gh attestation verify <zip> --repo Uno-Takashi/MiraBox-GitHub-Monitor-Plugin`).
2. **Quit MiraBox Stream Dock completely** (its tray icon > Quit): it keeps running in the background otherwise.
3. Unzip into the plugins folder, so that `com.unotakashi.githubmonitor.sdPlugin` is a folder there:
   - Windows: `%APPDATA%\HotSpot\StreamDock\plugins\`
   - macOS: `~/Library/Application Support/HotSpot/StreamDock/plugins/`, then, because the binary is not signed by
     Apple: `xattr -dr com.apple.quarantine ~/Library/Application\ Support/HotSpot/StreamDock/plugins/com.unotakashi.githubmonitor.sdPlugin`
4. Start Stream Dock. The actions are in the **GitHub Monitor** category.
5. Place an action, open its settings, paste your token into **Token** and press **Connect** ([docs/token.md](docs/token.md)).

**Update**: quit Stream Dock, replace the folder's contents with the new zip's, start Stream Dock (the token stays in
the credential store). **Uninstall**: quit Stream Dock, delete the `com.unotakashi.githubmonitor.sdPlugin` folder,
start Stream Dock; then remove the token (settings > *Remove the token*, or delete the credential
`com.unotakashi.githubmonitor`) and revoke it on GitHub.

## Settings

Every action: **Token** (shared by all actions, kept in your system's credential store, never in the settings) and
**Theme** (mono, neon, status).

| Action | Settings |
|---|---|
| CI Status | Repository, Branch (default: the repository's default branch), Workflow (all, or a file such as `test.yml`), Alias, Private |
| CI Overview | Leave out (repositories not to count) |
| Pull Requests & Issues | Count (the mode), Repository (for "open issues of the repository"), Alias, Private |
| Repository Browser | Leave out, Aliases (`owner/name = alias`, one per line), Private |
| Pull Request Queue | Queue (awaiting my review / my open PRs), Titles (hidden by default), Aliases, Private |
| Contributions | Theme only |
| Security Alerts | Repository (or all your repositories with Actions), At least (low, medium, high, critical), Number (hidden by default), Leave out, Alias, Private |
| Release Downloads | Repository, Releases (latest or all), Assets (patterns such as `*.zip`, comma-separated), Alias, Private |
| GitHub Status, Token & API Budget | Theme only |

**Private** hides private repository names (the default: the device is visible when you stream); **Titles** and
**Number** stay off for the same reason. Pull request titles of private repositories need both Titles and Private.

## Safety and privacy

- **Read-only.** The plugin only sends GET requests and GraphQL queries, all checked against one allow-list in the
  code ([src/github_monitor/domain/gate.py](src/github_monitor/domain/gate.py), documented in
  [contracts/github.md](specs/001-github-monitor/contracts/github.md)); GraphQL mutations are refused before
  anything is sent. It never re-runs, merges, approves, comments or marks notifications read.
- **The token** lives in Windows Credential Manager or the macOS Keychain, is sent only to `api.github.com` (never to
  githubstatus.com), and never appears in settings, logs or pictures.
- **On camera**: private repository names, pull request titles, alert counts and your login stay hidden unless you
  turn them on. The log (`logs/plugin.log` in the plugin folder) holds no token and no repository names.
- **Your API budget** (5,000 requests an hour, shared with your other tools) is spared: answers are cached with
  ETags (an unchanged answer costs nothing), requests go one at a time, hidden keys are not polled, and the plugin
  slows down when less than 20 % is left. A watched CI key shows a finished run within about a minute and a half.

## Untested

- **macOS**: built and smoke-tested by CI (on the simulated GitHub), never run on a Mac yet. A step-by-step test:
  [docs/testing-macos.md](docs/testing-macos.md).
- **A fine-grained token on a real account**: the requests were checked against the real GitHub with a classic token;
  see [docs/token.md](docs/token.md), "Not yet tried".
- **The credential store inside the packaged binaries** (Windows Credential Manager, macOS Keychain): covered by
  tests with a stand-in store only.
- **The tap on the N4 Pro's screen** (`touchTap`, documented by MiraBox, not yet tried).

## Development

[docs/development.md](docs/development.md) (set-up, tests, the simulated GitHub, building, releasing) and
[AGENTS.md](AGENTS.md) (for coding agents). How it was planned: the GitHub Spec Kit documents in
[specs/001-github-monitor/](specs/001-github-monitor/) (spec, research, design, plan, contracts, tasks) and the
project's [constitution](.specify/memory/constitution.md).

## License

[MIT](LICENSE). Third-party notices: [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).
