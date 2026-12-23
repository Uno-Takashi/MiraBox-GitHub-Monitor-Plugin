# Creating the token

GitHub Monitor reads your GitHub account with a **fine-grained personal access token** that you create and that
can only **read**. The plugin never writes anything to GitHub, whatever a token would allow; a read-only token makes
sure of it a second time.

## 1. Create a fine-grained, read-only token

1. On GitHub, open **Settings** > **Developer settings** > **Personal access tokens** > **Fine-grained tokens**
   (<https://github.com/settings/personal-access-tokens/new>) and choose **Generate new token**.
2. **Token name**: for example `GitHub Monitor (Stream Dock)`.
3. **Expiration**: up to 366 days, or a shorter time. The plugin shows a small yellow dot on its keys 14 days before
   the token expires, and the *Token & API Budget* key counts the days.
4. **Resource owner**: your own account. (Repositories of organizations are not covered yet.)
5. **Repository access**: **All repositories**, or **Only select repositories** if you want to limit what the plugin
   can see.
6. **Permissions** > **Repository permissions**, each **Read-only**:

   | Permission | Read-only | What the plugin reads with it |
   |---|---|---|
   | Metadata | required (always on) | the list of your repositories |
   | Actions | yes | workflows and workflow runs (CI Status, CI Overview, Repository Browser) |
   | Contents | yes | releases and their download counts (Release Downloads) |
   | Issues | yes | issue counts (Pull Requests & Issues, Repository Browser) |
   | Pull requests | yes | pull request counts and the queue (Pull Requests & Issues, Pull Request Queue) |
   | Dependabot alerts | yes | open alerts and their severities (Security Alerts, Repository Browser) |
   | Commit statuses | yes (optional) | the checks of a pull request in the queue |

   Leave every other repository permission at **No access**, and every **Account permission** at **No access**:
   the plugin needs none. Never choose **Read and write**.
7. **Generate token** and copy it (it starts with `github_pat_`). GitHub shows it only once.

What the plugin cannot do with such a token, because GitHub does not allow it for fine-grained tokens: count unread
notifications, read the Checks API, or see repositories of organizations. See
[research.md](../specs/001-github-monitor/research.md) for the details.

## 2. Connect it in MiraBox Stream Dock

1. Place any GitHub Monitor action on a key or a knob and open its settings.
2. Paste the token into **Token** and press **Connect**. The plugin asks GitHub who you are (one read) and, if GitHub
   accepts the token, keeps it in your system's credential store. The field is cleared at once.
3. The settings show **Connected as <your login>, expires <date>.** Every GitHub Monitor action uses the same token;
   you connect it only once.

Where the token is kept: **Windows Credential Manager** (Windows) or the **Keychain** (macOS), under the name
`com.unotakashi.githubmonitor` (user `github.com`). It is never written to Stream Dock's settings or profiles, the
plugin's log, its pictures or anywhere else, and it is sent only to `api.github.com`.

To remove it: press **Remove the token** in the settings (or delete the credential), and revoke the token on GitHub
(<https://github.com/settings/personal-access-tokens>).

## Other ways (for developers)

- `GITHUB_MONITOR_TOKEN` in the environment of the plugin process overrides the credential store (tests and
  development).
- A file `credentials.env` next to `GitHubMonitor.exe` (or the file `GITHUB_MONITOR_CREDENTIALS_FILE` names) with a
  line `GITHUB_MONITOR_TOKEN=github_pat_...` is read when the other two have no token. It is plain text: prefer the
  credential store. The plugin never writes this file, and the release zip never contains it.

## Not yet tried

The plugin's requests were checked against the real GitHub with a classic token during the feasibility check; the
same requests with a fine-grained token, the pull request checks (`statusCheckRollup`) and the Dependabot alerts in
particular, are still to be tried on a real account. Where GitHub refuses a field to the token, the plugin shows
"n/a" instead of failing.
