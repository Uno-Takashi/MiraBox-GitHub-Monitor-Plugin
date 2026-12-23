# Testing on macOS

The macOS binary is built and smoke-tested by CI on the simulated GitHub, but nobody has run the plugin on a Mac yet.
These steps check it on a real Mac with MiraBox Stream Dock. They take about 20 minutes. Nothing here writes to
GitHub.

## What you need

- A Mac with Apple silicon, macOS 11 or later, MiraBox Stream Dock 3.10.206 or later and a Stream Dock device (an N4
  Pro shows the knobs too).
- A fine-grained, read-only GitHub token ([token.md](token.md)).
- The plugin zip `com.unotakashi.githubmonitor.sdPlugin.zip` from a release or a CI run (the "release-files"
  artifact).

## Install

1. Quit MiraBox Stream Dock completely (menu bar icon > Quit).
2. Unzip into `~/Library/Application Support/HotSpot/StreamDock/plugins/` so that
   `com.unotakashi.githubmonitor.sdPlugin` is a folder there.
3. Remove the quarantine flag (the binary is not signed by Apple):
   `xattr -dr com.apple.quarantine ~/Library/Application\ Support/HotSpot/StreamDock/plugins/com.unotakashi.githubmonitor.sdPlugin`
4. Start Stream Dock.

## Steps and expected results

| # | Do | Expected |
|---|---|---|
| 1 | Open Stream Dock's action list | a **GitHub Monitor** category with 10 actions and their icons |
| 2 | Place **GitHub Status** on a key | within a few seconds: OK, MINOR, MAJOR or CRITICAL (no token needed) |
| 3 | Place **CI Status** on a key | SET UP, "add a token"; pressing it opens docs/token.md in the browser |
| 4 | Open its settings, paste the token, press **Connect** | "Connected as <login>, expires <date>."; macOS may ask whether GitHubMonitor may use the Keychain: allow it |
| 5 | Choose a repository with GitHub Actions | PASS, FAIL or RUN within about a minute; press it: the run opens in the browser |
| 6 | Quit and start Stream Dock again | the key shows the result again without asking for the token (it is in the Keychain); macOS may ask again after an update of the plugin |
| 7 | Place **Repository Browser** on a knob (N4 Pro) | a repository with its CI state and counts; turning moves through them and stops at the ends; private ones show "private" |
| 8 | Try the themes (settings > Theme) | mono, neon and status redraw at once |
| 9 | Turn off Wi-Fi for two minutes, then on | the keys show OFF / OFFLINE with the last value dimmed, then recover by themselves |

## If something goes wrong

- Nothing appears or the keys stay empty: the log is
  `~/Library/Application Support/HotSpot/StreamDock/plugins/com.unotakashi.githubmonitor.sdPlugin/logs/plugin.log`.
- "GitHubMonitor cannot be opened": the quarantine step (Install, 3) was missed.
- TLS or certificate errors in the log: report them (the binary carries its own CA bundle, certifi).

## What to send back

Open an issue with: the Mac model and macOS version, the Stream Dock version and device, the result of each step
(# and expected / what you saw), the end of `plugin.log` (it holds no token and no repository names), and whether
macOS asked about the Keychain and when. Never paste the token.

## Uninstall

Quit Stream Dock, delete the `com.unotakashi.githubmonitor.sdPlugin` folder, start Stream Dock. Delete the Keychain
item `com.unotakashi.githubmonitor` (Keychain Access) and revoke the token on GitHub.
