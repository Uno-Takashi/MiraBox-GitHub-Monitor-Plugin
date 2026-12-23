# Security policy

Please report a security problem privately through
[GitHub's private vulnerability reporting](https://github.com/Uno-Takashi/MiraBox-GitHub-Monitor-Plugin/security/advisories/new)
instead of a public issue. Expect a first answer within a week. Never post a token in an issue.

The plugin runs locally as the signed-in user and opens no network ports: it connects to MiraBox Stream Dock's local
WebSocket, sends read-only requests (GET and GraphQL queries, checked against one allow-list in
`src/github_monitor/domain/gate.py`) to `api.github.com` with the user's token, and reads `www.githubstatus.com`
without it. It sends no telemetry. The token is kept in the OS credential store (Windows Credential Manager, macOS
Keychain), or read from `GITHUB_MONITOR_TOKEN` or a `credentials.env` the user created; it is never written to
settings, logs or pictures, and it is sent only to `api.github.com`. A press opens a page in the default browser
(HTTPS only).

Release builds are made by GitHub Actions from tagged commits; each release lists the SHA-256 of its files and
carries build provenance attestations.
