# Design: GitHub Monitor

<!-- specs/001-github-monitor/design.md: the icon, colour, control-bar and key-face rounds (steps 3 and 4 of the
     Stream Dock skill) and the user's picks. Sheets live next to it in design/; plan.md will link this file; the
     state names here become the states of data-model.md. -->

Status: **round 1 decided on 2026-12-23** (table below); colour round 2 for the chosen family is prepared and
waits for the user's pick. No GitHub logo,
Octocat or GitHub mark is used anywhere; the symbols are generic (check, cross, bell, tag, shield, branch arrows,
a heartbeat line with a commit node, a grid of squares). All sample values are invented.

The PNGs were rendered from each sheet's `sheet.svg` with headless Chrome on Windows (the optional resvg renderer
of `svg-tools.mjs` is not installed); text in the mockups uses the system font (Segoe UI), while the device
pictures will be drawn by the plugin's renderer, so letter shapes and widths will differ slightly.

## Decisions

| Date | Decision | Chosen | From |
|---|---|---|---|
| 2026-12-23 | Icon family | **filled** (S-AA of icons round 1) | outline, rounded, filled, pixel |
| 2026-12-23 | Repository browser knob (US4) | **layout A**, CI status first | A, B |
| 2026-12-23 | Further knobs | **C** pull request queue (US5) and **D** contribution heatmap (US6), both built | C, D |
| 2026-12-23 | Key face | **layout B**, big value first | A, B, C |
| 2026-12-23 | Default theme | **mono** (white on black), as the constitution requires | - |
| open | Colour treatment for the keys, colour themes besides mono | colour round 2 below | - |

The notifications icon and key rows are no longer needed in v1 (story 9 moved out of v1 on 2026-12-23); they stay
in the sheets for a later feature.

## Icons

Round 1 (monochrome, 2026-12-22): [design/icons-round-1/sheet.png](design/icons-round-1/sheet.png) (letters in
`design/icons-round-1/labels.json`). One row per family, one column per subject: plugin, CI pass, CI fail,
CI running, pull requests, notifications, releases, alerts, contributions.

| Letters | Family | Description |
|---|---|---|
| A-I | outline | 6 px strokes, sharp (miter) corners, square ends; technical and light |
| J-R | rounded | 10 px strokes, round corners and ends; contributions as squares of four opacities |
| S-AA | filled | solid shapes with knocked-out details (check, cross, exclamation, tag hole); heaviest at 72x72 |
| AB-AJ | pixel | drawn on a 10x10 grid of 12 px cells, like the contribution graph; blocky, retro |

Subjects (column order): 1 plugin (a heartbeat line through a commit node: "monitor" + "git"), 2 CI pass
(ring + check), 3 CI fail (ring + cross), 4 CI running (open ring + three dots), 5 pull requests (two branches, an
arrow merging), 6 notifications (bell with an unread dot), 7 releases (tag), 8 alerts (shield with exclamation),
9 contributions (grid of squares at several intensities). Parts that take the second colour (`class="accent"`):
the commit node, the CI glyph (the whole badge in the filled family), the merging branch, the unread dot, the tag
hole, the exclamation, the most intense squares.

Chosen (2026-12-23): **filled (S-AA)**, no changes asked for. Round 1's colour sheet and mockups below used the
provisional rounded family (J-R); round 2 uses the filled family.

Round 2 (colour, 2026-12-22): [design/colour-round-1/sheet.png](design/colour-round-1/sheet.png), every
treatment of the provisional rounded family. One row per subject (same order as above), one column per treatment:
mono, flat, duotone, gradient, pastel, neon, off.

| Letters (row) | Subject | Accent, accent 2 |
|---|---|---|
| A-G | plugin | #60a5fa, #a78bfa |
| H-N | CI pass | #34d399, #22d3ee |
| O-U | CI fail | #ef4444, #f97316 |
| V-AB | CI running | #f5a623, #facc15 |
| AC-AI | pull requests | #a78bfa, #60a5fa |
| AJ-AP | notifications | #60a5fa, #22d3ee |
| AQ-AW | releases | #22d3ee, #34d399 |
| AX-BD | alerts | #f97316, #ef4444 |
| BE-BK | contributions | #34d399, #a3e635 |

| Column | Treatment | Look |
|---|---|---|
| 1 | mono | white on black |
| 2 | flat | accent lines on a dark tile (#111418) |
| 3 | duotone | white with the accent parts in the accent |
| 4 | gradient | lines painted from accent to accent 2 |
| 5 | pastel | pale tile, dark lines of the accent hue |
| 6 | neon | glowing accent lines on black |
| 7 | off | dim grey (#5a5a5a), for a disabled or stale state |

Superseded: the user chose the filled family, so the colour choice is made from colour round 2 below.

## Control bar

Mockups (2026-12-22), one sheet per layout; each row is one state, the three columns are the themes **mono**
(default), **status** and **blue** side by side (letters in each sheet's `labels.json`):

| Layout | For | Sheet | Description |
|---|---|---|---|
| A | repository browser (US4) | [design/control-bar-round-1-a/sheet.png](design/control-bar-round-1-a/sheet.png) | status first: label and position on top; the CI symbol and a word ("passing") large; a note (branch, workflow or the problem); PR / issue / alert counts and the age at the bottom |
| B | repository browser (US4) | [design/control-bar-round-1-b/sheet.png](design/control-bar-round-1-b/sheet.png) | counts first: label and a small CI symbol on top (the problem as a short note beside it); three large counts (PRS, ISSUES, ALERTS); a position bar |
| C | pull request queue (US5) | [design/control-bar-round-1-c/sheet.png](design/control-bar-round-1-c/sheet.png) | number, DRAFT badge and position; repository (or the title when allowed); checks as a symbol and words; review decision; a position bar |
| D | contribution heatmap (US6) | [design/control-bar-round-1-d/sheet.png](design/control-bar-round-1-d/sheet.png) | streak and today on top; 16 weeks x 7 days below; dimmed when stale |

Rows (states) and their letters (mono, status, blue):

| Row | A and B | C | D |
|---|---|---|---|
| 1 | passing: A-C | checks-passing: A-C | normal: A-C |
| 2 | failing: D-F | checks-failing: D-F | none-today: D-F |
| 3 | running: G-I | checks-running + draft: G-I | scrolled (12 weeks back): G-I |
| 4 | no-ci: J-L | approved: J-L | loading: J-L |
| 5 | loading: M-O | titles-on: M-O | setup: M-O |
| 6 | setup (no token): P-R | private-hidden (+ token expiring marker): P-R | rate-limited: P-R |
| 7 | token (expired or revoked): S-U | empty: S-U | offline: S-U |
| 8 | rate-limited: V-X | setup: V-X | |
| 9 | offline: Y-AA | rate-limited: Y-AA | |
| 10 | private-hidden (+ token expiring marker): AB-AD | offline: AB-AD | |

Not mocked yet: the token state of C and D (drawn like set up, with "TOKEN" and "expired or revoked"), "no
access" (a repository the token cannot see; like no-ci with "no access"); D has no private-hidden state (it shows
no repository names; its counts include private contributions for the viewer).

Chosen (2026-12-23): **layout A** for the repository browser, and **C** (PR queue) and **D** (heatmap) are built
too. Default theme: **mono** (white on black, like Stream Dock's built-in knobs). Colour themes offered through the
`theme` setting: **not yet**; round 2 below shows the chosen layouts with the filled symbols in mono, status and two
fluorescent themes.

| State colour | mono | status | blue |
|---|---|---|---|
| pass | white | #34d399 | #60a5fa |
| fail | white | #ef4444 | #f87171 |
| running | white | #f5a623 | #a5b4fc |
| count (PRs, notifications, releases) | white | #60a5fa | #60a5fa |
| warn (set up, rate limit, expiry marker, alerts) | white | #f5a623 | #fbbf24 |
| alerts value (layout B) | white | #f97316 | #93c5fd |
| offline note | #6e6e6e | #6e6e6e | #6e7685 |
| faded (stale value and symbol) | #5a5a5a | #5a5a5a | #4b5262 |
| heatmap, 5 levels | #1c1c1c to #ffffff (greys) | #1a2420 to #86efac (greens) | #161c2a to #bfdbfe (blues) |

Stale values (offline, rate-limited) keep the last reading in the faded colour; the note takes the state's
colour. Private repositories show "private" (or the user's alias); a long label is shortened with ".." to make
room for a note (layout B, rate-limited row).

## Key faces

Mockups (2026-12-22), one sheet per layout, 144x144, themes mono / status / blue in the columns:

| Layout | Sheet | Description |
|---|---|---|
| A | [design/key-faces-round-1-a/sheet.png](design/key-faces-round-1-a/sheet.png) | symbol first: a 68 px symbol, the value ("passing", "7", "999+"), a caption |
| B | [design/key-faces-round-1-b/sheet.png](design/key-faces-round-1-b/sheet.png) | value first: a small symbol top left, a short problem tag top right, the value in 40 px type ("PASS", "12d"), a caption |
| C | [design/key-faces-round-1-c/sheet.png](design/key-faces-round-1-c/sheet.png) | status frame: a rounded frame in the state's colour, the symbol, the value and a caption inside |

Rows (each sheet): ci-pass A-C, ci-fail D-F, ci-running G-I, ci-none J-L, prs (7 to review) M-O, notifications
(999+) P-R, contributions (12 days) S-U, alerts-hidden (worst severity, no count) V-X, releases (1.2k downloads)
Y-AA, platform-minor (Actions) AB-AD, budget (64 % left, token 9 days, expiry marker) AE-AG, setup AH-AJ,
token-expired AK-AM, rate-limited AN-AP, offline AQ-AS, private-hidden AT-AV.

Chosen (2026-12-23): **layout B** (value first).

## Questions for the user

Answered on 2026-12-23 (see "Decisions"). Open questions are listed under "Colour round 2".

## Regenerating

- Source SVGs (repository root): `design/icons/<subject>/<family>-<subject>[-state].svg`, the colour treatments in
  `design/colour/<subject>/`, control-bar layouts `design/control-bar-{a,b,c,d}.svg` with
  `design/states-repo-a.json`, `states-repo-b.json`, `states-prs.json`, `states-heatmap.json`; key layouts
  `design/key-{a,b,c}.svg` with `design/states-key.json`; mockups in `design/knob/mockups-*` and
  `design/key/mockups-*`. The chosen icons will go to `design/final/` (step 3, stage C).
- The icon candidates and the layout templates were generated by `design/tools/make_icons.py` and
  `design/tools/make_layouts.py` (the layouts embed the rounded glyphs: run it again after the family is chosen,
  with the chosen family's files). Edit the SVGs by hand for small changes.
- Sheets (`$SKILL_DIR` = the Stream Dock skill's folder):
  ```bash
  node $SKILL_DIR/scripts/svg-tools.mjs check design/icons
  node $SKILL_DIR/scripts/svg-tools.mjs sheet --size key --columns 9 --title "Icons round 1" --out specs/001-github-monitor/design/icons-round-1 $(cat design/tools/icons-order.txt)
  node $SKILL_DIR/scripts/svg-tools.mjs treat design/icons/ci/rounded-ci-pass.svg --treatment all --accent "#34d399" --accent2 "#22d3ee" --out design/colour/ci
  node $SKILL_DIR/scripts/svg-tools.mjs sheet --size key --columns 7 --title "Colour round 1" --out specs/001-github-monitor/design/colour-round-1 $(cat design/tools/colour-order.txt)
  node $SKILL_DIR/scripts/svg-tools.mjs mockup design/control-bar-a.svg --states design/states-repo-a.json --out design/knob/mockups-a
  node $SKILL_DIR/scripts/svg-tools.mjs sheet --size knob --columns 3 --title "Bar A - repo status" --out specs/001-github-monitor/design/control-bar-round-1-a design/knob/mockups-a
  node $SKILL_DIR/scripts/svg-tools.mjs mockup design/key-a.svg --states design/states-key.json --out design/key/mockups-a
  node $SKILL_DIR/scripts/svg-tools.mjs sheet --size key --columns 3 --title "Keys A" --out specs/001-github-monitor/design/key-faces-round-1-a design/key/mockups-a
  ```
  (likewise B, C and D with their states files). The treat calls for every subject and its accents are in the
  colour table above.
- PNGs without the resvg renderer: copy the sheet folder to a Windows folder and run headless Chrome on
  `sheet.svg` at the sheet's exact size, for example
  `chrome.exe --headless=new --disable-gpu --hide-scrollbars --user-data-dir=<profile> --window-size=<width>,<height> --screenshot=<folder>\sheet.png file:///<folder>/sheet.svg`.
- Device pictures will be rendered by the plugin's renderer (step 12) to match the chosen mockups; screenshots for
  the README by a script written in step 17.
