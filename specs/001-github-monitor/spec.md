# Feature Specification: GitHub Monitor

**Feature Branch**: `feat/initial` (feature folder `specs/001-github-monitor`)

**Created**: 2026-12-22

**Status**: Clarified 2026-12-23 (questions answered; feasibility approved as "go with limits"; designs chosen
in `design.md`)

**Input**: User description: "GitHub Monitor: a MiraBox Stream Dock plugin that shows the state of the user's
GitHub account at a glance: CI results, pull requests and issues waiting, unread notifications, security
alerts, release downloads, contributions and GitHub's own status, on keys and on the N4 Pro control bar. Device:
N4 Pro E (keys and knobs with a control bar), Stream Dock 3.10.206, Windows 11 (macOS built by CI). Actions:
CI status key, CI overview key, pull request and issue count key, repository browser knob, pull request queue
knob, contribution heatmap knob and streak key, security alerts key, release downloads key, notifications key,
platform status key, token and budget key. Pressing opens the matching page in the browser. Never: any write to
GitHub (re-run, merge, approve, comment, mark notifications read), never show private repository names or
titles by default, never store the token in Stream Dock settings. Tests must never touch the real GitHub."

## Clarifications

### Session 2026-12-23

- Q: Should the plugin support a second, classic token with only the `notifications` scope for a notifications
  key, or use the fine-grained read-only token only? → A: The fine-grained, read-only token only. The unread
  notifications key (story 9) is moved out of v1.
- Q: Should repositories of the organizations the user belongs to be included in v1? → A: Later. v1 covers only
  the repositories the user's own account owns.
- Q: Which repositories count by default for the CI overview, the repository browser and the alerts key? → A:
  Automatic: every owned, non-archived repository that uses GitHub Actions; the user can exclude repositories in
  the settings.
- Q: Sign in through a registered GitHub App (device flow) for a public release? → A: Not decided; kept as a
  later option (no change to the constitution now).

## User Scenarios & Testing *(mandatory)*

Every control follows the same conventions, so the stories below only list what is specific:

- **Shows**: what the key (144x144) or the knob's control-bar segment (176x112) draws, in the default mono
  theme (white on black) or an optional colour theme.
- **Press / turn**: a key acts on release; a knob acts on release of a press and on each turn. A press only ever
  opens a page in the user's browser; nothing on GitHub changes.
- **Shared states** (every control has a picture for each): *not set up* (no token), *token problem* (invalid,
  expired or revoked), *loading* (nothing read yet, `--`), *rate-limited* (last value dimmed, the time the
  budget resets), *offline* (last value dimmed), *private hidden* (a private repository shown as "private" or the
  alias the user typed).

### User Story 1 - CI status of one repository on a key (Priority: P1)

The user places a key, picks one repository (and optionally a workflow and a branch), and sees at a glance
whether the latest CI on that branch passed, failed or is still running.

- **Shows**: a pass, fail or running symbol, the repository name or alias (hidden for private repositories
  unless allowed), and how long ago the run finished; "no CI" when the repository has no workflow runs.
- **Key press**: opens the latest run (the failing run when one failed) in the browser.

**Why this priority**: knowing at once that the default branch broke is the main reason to put GitHub on the
desk; it is also the smallest useful slice (one repository, one key).

**Independent Test**: start the plugin between a fake Stream Dock and a fake GitHub that serves workflow runs;
place one CI key; change the fake run from running to failed; the key's picture changes, and a key release asks
Stream Dock to open the run's page.

**Acceptance Scenarios**:

1. **Given** no token is set up, **When** the key appears, **Then** it shows "set up" and pressing it opens the
   settings help, and no request is sent to GitHub.
2. **Given** a valid token and a repository whose newest commit on the default branch has one successful and one
   skipped run, **When** the key is visible, **Then** it shows "pass" (skipped and neutral runs are ignored).
3. **Given** the newest commit has a run in progress, **When** the key is visible, **Then** it shows "running"
   and the plugin checks more often until the run ends.
4. **Given** a run is shown as running, **When** it finishes with a failure, **Then** the key shows "fail" within
   90 seconds.
5. **Given** the key shows "fail", **When** the key is released, **Then** the failing run's page opens in the
   browser and nothing is sent to GitHub except reads.
6. **Given** a private repository and "show private names" off (the default), **When** the key is visible,
   **Then** it shows the alias the user typed or "private", never the real name.
7. **Given** the token cannot see the repository, **When** the key is visible, **Then** it shows "no access".

---

### User Story 2 - CI overview of many repositories on a key (Priority: P2)

The user wants one key that says whether anything is broken across their repositories.

- **Shows**: the number of repositories whose default branch is failing and the number running ("3 failing /
  1 running"), coloured by the worst state in colour themes; "all passing" when none fail.
- **Key press**: opens the first failing run; with nothing failing, opens the list of the user's repositories.

**Why this priority**: it covers many repositories with one key, but depends on the same CI reading as story 1.

**Independent Test**: the fake GitHub serves ten repositories, two failing and one running; the key shows
"2 failing / 1 running"; a press asks to open the first failing run.

**Acceptance Scenarios**:

1. **Given** the counted repositories have no failing or running CI, **When** the key is visible, **Then** it
   shows "all passing".
2. **Given** two counted repositories fail, **When** the key is released, **Then** the run of the first one (most
   recently pushed) opens.
3. **Given** an archived repository fails, **When** the overview is counted, **Then** it is not counted.
4. **Given** a repository without any workflow, **When** the overview is counted, **Then** it is not in the
   automatic set and does not change the result.
5. **Given** the user excluded a failing repository in the settings, **When** the overview is counted, **Then** it
   is not counted.

---

### User Story 3 - Pull request and issue count key (Priority: P2)

The user wants to see how much is waiting for them.

- **Shows**: one count with a small symbol and caption for the chosen mode: pull requests awaiting my review
  (default), my open pull requests, open Dependabot pull requests in my repositories, all open pull requests in my
  repositories, issues assigned to me, or open issues of one repository.
- **Key press**: opens the matching search page on GitHub.

**Why this priority**: the review queue is the second most useful signal after broken CI.

**Independent Test**: the fake GitHub returns counts for each mode; switching the mode in the settings changes
the count and the caption; a press asks to open the matching search.

**Acceptance Scenarios**:

1. **Given** mode "awaiting my review" and 3 open review requests, **When** the key is visible, **Then** it shows
   3 with the review caption.
2. **Given** a count of 1,250, **When** the key is visible, **Then** it shows "999+".
3. **Given** the count is 0, **When** the key is visible, **Then** it shows 0 in the calm style (no accent).

---

### User Story 4 - Repository browser on a knob (Priority: P2)

The user turns a knob to flip through their repositories and see each one's health in the control bar.

- **Shows**: the repository name (or alias, or "private"), its CI state symbol, and its counts of open pull
  requests, open issues and open alerts; position dots for the place in the list.
- **Knob turn**: next or previous repository (sorted by last push); stops at the ends.
- **Knob press**: opens the repository's Actions page. **Touch** above the knob (where supported): opens the
  repository.

**Why this priority**: the N4 Pro's control bar is the user's richest display; this story uses data already read
for stories 1 to 3, so it costs little extra.

**Independent Test**: the fake GitHub serves five repositories; turning the fake knob right twice shows the
third repository; turning further than the last one keeps the last one; a press asks to open its Actions page.

**Acceptance Scenarios**:

1. **Given** the first repository is shown, **When** the knob turns left, **Then** the first repository stays
   (the list stops at its ends).
2. **Given** several fast turns, **When** they arrive within a short time, **Then** the segment jumps to the
   final position once, without drawing every step.
3. **Given** a private repository and names hidden, **When** it is shown, **Then** its name reads "private" and
   its counts are still shown.

---

### User Story 5 - Pull request queue on a knob (Priority: P3)

The user turns a knob through the pull requests that need them.

- **Shows**: "#number" and the repository (or "private"), the pull request's check state, whether it is a draft
  and its review decision; titles only when the user turns them on; "n of m" position.
- **Knob turn**: next or previous pull request; stops at the ends. **Knob press**: opens the pull request.

**Why this priority**: useful daily, but story 3 already gives the count.

**Independent Test**: the fake GitHub returns four pull requests with different check states; turning shows each
in order; a press asks to open the shown pull request.

**Acceptance Scenarios**:

1. **Given** titles are off (the default), **When** a pull request is shown, **Then** no title is drawn.
2. **Given** the queue is empty, **When** the segment is visible, **Then** it shows "queue empty".

---

### User Story 6 - Contribution heatmap on a knob and streak on a key (Priority: P3)

The user likes to see their recent activity.

- **Shows** (knob): a heatmap of the last 16 weeks (7 rows of days) and the current streak and today's count.
  (Key): the streak in days and today's count.
- **Knob turn**: scrolls back and forward by weeks (stops at the newest week and at one year back). **Knob
  press** or **key press**: opens the user's profile page.

**Why this priority**: motivating, but not needed to react to problems.

**Independent Test**: the fake GitHub returns a contribution calendar; the knob draws the expected cells; turning
left shows older weeks.

**Acceptance Scenarios**:

1. **Given** a contribution today, **When** the key is visible, **Then** the streak includes today.
2. **Given** no contribution yet today but one yesterday, **When** the key is visible, **Then** the streak still
   counts up to yesterday (today is not over).
3. **Given** the account's time zone differs from the computer's, **When** days are drawn, **Then** they follow
   GitHub's days for the account.

---

### User Story 7 - Security alerts key (Priority: P3)

- **Shows**: the number of open dependency alerts at or above a chosen severity (default: high), across the
  counted repositories or for one repository; colour themes colour it by the worst severity.
- **Key press**: opens the security page of the repository with the worst alert (or of the one repository).

**Why this priority**: important but slow-moving; checked every half hour.

**Independent Test**: the fake GitHub serves alerts of mixed severity; with the minimum at "high", only high and
critical are counted.

**Acceptance Scenarios**:

1. **Given** "show alert counts" is off (the default: open alerts are sensitive on camera), **When** the key is
   visible, **Then** it shows the worst severity and "alerts" without the number.
2. **Given** a repository whose Dependabot alerts the token cannot read (alerts off, or no permission), **When**
   alerts are counted, **Then** it is counted as "not available" ("n/a"), not as zero.

---

### User Story 8 - Release downloads key (Priority: P3)

- **Shows**: download count of the latest release (or all releases) of one repository, counting only assets whose
  name matches a pattern the user gives (for example `*.zip`), so checksum files do not inflate the number.
- **Key press**: opens the release page.

**Why this priority**: nice for the user's published plugins; changes slowly.

**Independent Test**: the fake GitHub returns a release with a zip and a checksum file; with the pattern `*.zip`
only the zip's downloads are counted.

**Acceptance Scenarios**:

1. **Given** the repository has no release, **When** the key is visible, **Then** it shows "no release".

---

### User Story 9 - Unread notifications key (moved out of v1)

Moved out of v1 on 2026-12-23 (see Clarifications): GitHub accepts only a classic token for notifications, and
v1 uses one fine-grained, read-only token. The story number stays reserved so stories 10 and 11 keep their
numbers; a later feature can bring the key back with its own token decision.

---

### User Story 10 - GitHub platform status key (Priority: P4)

- **Shows**: GitHub's public status (operational, minor, major, critical) and the most affected component (for
  example Actions) when not operational.
- **Key press**: opens GitHub's status page.

**Why this priority**: explains a red CI that is not the user's fault; needs no token at all.

**Independent Test**: the fake status page returns "major outage, Actions"; the key shows it; the request carries
no token.

**Acceptance Scenarios**:

1. **Given** no token is set up, **When** the key is visible, **Then** it still shows the platform status.

---

### User Story 11 - Token and budget key (Priority: P4)

- **Shows**: whether the token works, the days until it expires (when known), and how much of the hourly API
  budget is left, shared with the user's other tools.
- **Key press**: opens the token settings page on GitHub.

**Why this priority**: helps when keys go stale, but each control already shows its own problem state.

**Independent Test**: the fake GitHub reports 12 % of the budget left and an expiry in 9 days; the key shows both;
the plugin slows down its polling.

**Acceptance Scenarios**:

1. **Given** the token expires in 9 days, **When** any control is visible, **Then** that control shows a small
   expiry marker and this key shows "9 days".
2. **Given** less than 20 % of the budget is left, **When** the plugin polls, **Then** it polls less often until
   the budget resets.

---

### Edge Cases

- **Nothing read yet**: every value shows `--` until the first answer.
- **Offline or GitHub unreachable**: the last value stays, dimmed, with "offline"; the plugin retries with a
  growing wait and recovers without user action.
- **Rate-limited**: the last value stays, dimmed, with the time the budget resets; no request is sent before that
  time.
- **Token revoked or expired mid-session**: every control shows "token" and polling stops until a new token is
  saved.
- **Not configured**: a key without a repository shows "choose a repository".
- **Repository renamed, deleted or no longer visible**: "no access" on the controls that use it.
- **Several controls showing the same data**: one shared reading, one request per interval.
- **Organization repositories** (not covered in v1): the token sees only the user's own and public repositories,
  so review requests and CI of private organization repositories are not counted; the settings say so.
- **A repository starts or stops using GitHub Actions, or is archived**: the automatic set follows at the next
  refresh of the repository list.
- **Hidden controls** (another page or profile): their data is not polled.
- **Computer wakes from sleep or Stream Dock restarts**: everything refreshes at once, then returns to its pace.
- **Fast knob turns**: only the final position is drawn.
- **Very large numbers**: "999+".
- **Repository with hundreds of open alerts or pull requests**: counted, not listed.
- **Time zones**: contribution days follow GitHub's days for the account.

## Requirements *(mandatory)*

### Functional Requirements

Setup and credentials

- **FR-001**: Users MUST be able to connect the plugin by pasting a personal access token once into the settings
  panel; the plugin MUST verify it and then show only "connected", the account and the expiry date, never the
  token.
- **FR-002**: The plugin MUST keep the token only in the operating system's credential store (or read it from a
  development environment variable or a file the user created) and MUST NOT write it to Stream Dock settings,
  logs, images or crash reports.
- **FR-003**: Every control that needs the token MUST show the "set up" or "token" state when the token is missing,
  invalid, expired or revoked, and a small marker when it expires within 14 days.
- **FR-004**: The plugin MUST work fully with one fine-grained, read-only token for the user's own account and
  MUST NOT ask for any other kind of token in v1 (no classic token, no other tool's login).
- **FR-005**: The plugin MUST cover the repositories the user's own account owns; repositories of the user's
  organizations are out of scope for v1.

Read-only and privacy

- **FR-006**: The plugin MUST only read from GitHub. It MUST NOT re-run, cancel, merge, approve, comment, create,
  edit, dismiss, subscribe or mark anything read, whatever the token would allow; a press only opens a page in the
  browser.
- **FR-007**: The plugin MUST send requests only to the destinations and paths listed in the GitHub contract
  (written in the plan) and refuse anything else.
- **FR-008**: By default the plugin MUST NOT draw private repository names, pull request, issue or notification
  titles, alert counts or details or the account's login; each is shown only after the user turns on its own setting.
  Users MUST be able to give any repository an alias that is shown instead of its name.
- **FR-009**: Logs MUST contain no token, no titles and no private repository names.
- **FR-010**: The platform status MUST be read without sending the token.

Freshness and the shared budget

- **FR-011**: A finished CI run on a watched repository MUST be shown within 90 seconds while its key is visible.
- **FR-012**: Controls that show the same data MUST share one reading; controls that are not visible MUST NOT cause
  requests.
- **FR-013**: The plugin MUST respect the user's hourly API budget, shared with their other tools: it MUST follow
  the waits GitHub asks for, slow down when less than 20 % is left, and stop until the reset when the budget is
  used up.
- **FR-014**: After a failed read the plugin MUST keep the last value on screen marked stale (offline,
  rate-limited or token) and recover by itself.
- **FR-015**: The plugin MUST refresh at once after the computer wakes or Stream Dock restarts.

Repositories and counting

- **FR-016**: Users MUST be able to pick repositories from a list of the repositories the token can see.
- **FR-017**: By default the CI overview, the repository browser and the alerts key MUST count every owned,
  non-archived repository that uses GitHub Actions; users MUST be able to exclude repositories from that set in
  the settings.
- **FR-018**: A repository's CI state MUST be that of the newest commit on its default branch (or the chosen
  branch): the worst conclusion of that commit's runs wins, skipped and neutral runs are ignored, runs of pull
  requests (including a fork's branch of the same name) do not count, no runs means "no CI".
- **FR-019**: Release downloads MUST count only assets matching the user's pattern (default: all assets).
- **FR-020**: Security alerts MUST be counted at or above the chosen minimum severity (default: high).

Display and interaction

- **FR-021**: Every control MUST have a mono (white on black) default look and MAY offer colour themes as a
  setting; every state of every control MUST have a picture the user approved (see `design.md`).
- **FR-022**: Counts above 999 MUST show as "999+".
- **FR-023**: Keys MUST act on release; knobs MUST act on press release and on each turn; knob lists MUST stop at
  their ends; fast turns MUST be coalesced to the final position.

Quality and labelling

- **FR-024**: Tests MUST run without the network, without GitHub and without Stream Dock, and MUST be written
  before the code they cover (test tasks come first in `tasks.md`).
- **FR-025**: The plugin, its README and its listing MUST say it is unofficial and not affiliated with GitHub or
  MiraBox, and MUST NOT use GitHub's logos or Octocat.

### Key Entities

- **Action instance**: one placed key or knob (its context), its action type and its settings.
- **Settings**: per action: repository or repositories, workflow, branch, mode, minimum severity, asset pattern,
  alias, aliases, exclusions, theme, "show private names", "show titles", "show alert counts".
- **Account connection**: whether a token is stored, the account it belongs to, its expiry and its state
  (working, invalid, expired, revoked).
- **Repository**: owner, name, visibility, archived flag, whether it uses GitHub Actions, whether the user
  excluded it, default branch, alias, last push.
- **CI status**: state (pass, fail, running, none), the run to open, when it finished.
- **Count reading**: a number with its mode and freshness (fresh, stale, offline, rate-limited).
- **Contribution calendar**: days with counts in the account's time zone, the streak, today's count.
- **Alert summary**: open alerts by severity per repository.
- **Release summary**: downloads per matching asset.
- **Platform status**: overall indicator and the most affected component.
- **Rate budget**: remaining share of each hourly budget and the reset time.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: A CI run that finishes on a watched repository shows on its key within 90 seconds in at least 95 %
  of tries while the key is visible.
- **SC-002**: With one of each control placed plus two extra CI keys, the plugin uses under 10 % of the user's
  hourly API budget in typical use and never more than 25 %.
- **SC-003**: A test token planted in every test run never appears in settings files, logs, images, crash output or
  the repository.
- **SC-004**: With default settings, no private repository name, title or login appears on any key or control bar
  (checked against private fixtures and in the screenshots).
- **SC-005**: The plugin runs 24 hours on the user's device without errors in its log.
- **SC-006**: Every state of every control has a picture the user approved, recorded in `design.md`.
- **SC-007**: Following the README, a user goes from creating a token to the first CI key showing a result in under
  5 minutes.
- **SC-008**: After the network drops, controls show "offline" within one polling interval and recover within one
  interval of the network returning, with no user action.

## Assumptions

- Device: N4 Pro E with keys (144x144 pictures) and knobs with a control-bar segment each (176x112), MiraBox Stream
  Dock 3.10.206 on Windows 11. macOS 11 or later is built and smoke-tested by CI only, with a test procedure for the
  user. Stream Dock has no Linux version.
- Account: a personal GitHub account with dozens of owned repositories, public and private, that also belongs to
  several organizations (whose repositories v1 does not cover).
- v1 authenticates with one fine-grained, read-only personal access token the user creates. Signing in through a
  registered GitHub App (device flow) is an undecided later option for a public release; see `research.md`.
- Updates are polled; there is no push from GitHub without a server reachable from the internet.
- Behaviour defaults (the user can change them): act on key release and knob release; knob lists stop at their
  ends; a press opens a page and never changes anything; private names, titles and the login hidden; mono theme;
  intervals of about 10 to 30 seconds for watched CI, minutes for counts, half an hour for alerts and releases.
- Opening a page uses Stream Dock's "open URL" request or the system browser (Stream Dock's request is documented
  upstream but not yet verified on the device).

### Out of scope (v1)

- Any write to GitHub: re-running jobs, merging, approving, commenting, marking notifications read (excluded by the
  constitution, not by feasibility).
- Live push through webhooks (needs a server reachable from GitHub).
- Repository traffic (clones and views) and Actions minutes or billing (need broader permissions; billing was not
  reachable in the feasibility probe).
- The unread notifications key (story 9): needs a classic token (decided 2026-12-23).
- Repositories of the user's organizations (decided 2026-12-23: later; one fine-grained token per organization or
  a GitHub App).
- GitHub Enterprise Server and other hosts than github.com.
- Projects, packages, discussions, gists and code search.
