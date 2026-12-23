# Design: GitHub Monitor

<!-- specs/001-github-monitor/design.md: the icon, colour, control-bar and key-face rounds (steps 3 and 4 of the
     Stream Dock skill) and the user's picks. Sheets live next to it in design/; plan.md will link this file; the
     state names here become the states of data-model.md. -->

Status: **decided on 2026-12-23** (table below); the final icons are in `design/final/` and exported into the
plugin folder. No GitHub logo,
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
| 2026-12-23 | Icon colour | **column 6 "neon"** of colour round 2 (F, P, Z...: glowing #60a5fa with #a78bfa accent parts; CI icons in status hues) | columns 1-10 |
| 2026-12-23 | Themes for the control bar and key faces | **mono** (default), **neon** and **status** | mono, status, neon-cm, neon-lv |
| 2026-12-23 | Stale or disabled | the "off" grey of column 7 (#5a5a5a); the neon theme uses its own faded #4b5262 | column 7, theme colours |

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

## Colour round 2 (filled family)

Prepared 2026-12-23 for the chosen filled family. Round 1's sheets above stay as the record of round 1 (their
source files were replaced; they are in git history at commit `bca3012`).

### Icon treatments

[design/colour-round-2/sheet.png](design/colour-round-2/sheet.png): one row per subject, one column per treatment
(letters in `design/colour-round-2/labels.json`).

| Letters (row) | Subject |
|---|---|
| A-J | plugin |
| K-T | CI pass |
| U-AD | CI fail |
| AE-AN | CI running |
| AO-AX | pull requests |
| AY-BH | notifications (not in v1; for a later feature) |
| BI-BR | releases |
| BS-CB | alerts |
| CC-CL | contributions |

| Column | Treatment | Colours |
|---|---|---|
| 1 | mono | white on black |
| 2 | flat | neutral accent on a dark tile: #60a5fa (CI: status hues) |
| 3 | duotone | white, accent parts #60a5fa (CI: the badge in its status hue) |
| 4 | gradient | #60a5fa to #a78bfa |
| 5 | pastel | pale tile of the accent hue |
| 6 | neon | glowing #60a5fa with #a78bfa accent parts |
| 7 | off | dim grey (#5a5a5a), for a stale or disabled key |
| 8 | neon cyan + magenta | glowing #00f0ff lines, #ff2bd6 accent parts |
| 9 | neon violet + lime | glowing #b026ff lines, #c6ff00 accent parts |
| 10 | neon gradient | glowing gradient #00f0ff to #ff2bd6 |

The neutral accent is a soft blue, not one of GitHub's brand colours. CI icons keep their status hues in every
column so the state stays readable: neutral pass #34d399 / #4ade80, fail #ef4444 / #f43f5e, running #f5a623 /
#facc15. Fluorescent pass is #39ff88 (column 8) or #c6ff00 (column 9); fail is #ff2b5e; running is #ffd60a. In the
neon gradient, pass runs #39ff88 to #00f0ff, fail #ff2b5e to #ff2bd6 and running #ffd60a to #ff8a00. Filled CI
badges are accent parts, so in columns 8 and 9 the badge takes the status colour and the running ring takes the
palette colour.

### Control bar and key face themes

The chosen layouts with the filled symbols. The four columns are the themes **mono** (default), **status**,
**neon-cm** (fluorescent cyan + magenta) and **neon-lv** (fluorescent violet + lime). The fluorescent themes add a
soft glow to the symbol and the value. Their value text follows the state's colour (pass, fail, running, warn), so a
failure never reads cyan or lime. Round 1's "blue" theme is left out of round 2; round 1's sheets still show it.

| Sheet | Rows (states) and letters (mono, status, neon-cm, neon-lv) |
|---|---|
| [design/control-bar-round-2-a/sheet.png](design/control-bar-round-2-a/sheet.png) (repository browser, layout A) | passing A-D, failing E-H, running I-L, no-ci M-P, loading Q-T, setup U-X, token Y-AB, rate-limited AC-AF, offline AG-AJ, private-hidden AK-AN |
| [design/control-bar-round-2-c/sheet.png](design/control-bar-round-2-c/sheet.png) (PR queue, layout C) | checks-passing A-D, checks-failing E-H, checks-running + draft I-L, approved M-P, titles-on Q-T, private-hidden U-X, empty Y-AB, setup AC-AF, rate-limited AG-AJ, offline AK-AN |
| [design/control-bar-round-2-d/sheet.png](design/control-bar-round-2-d/sheet.png) (heatmap, layout D) | normal A-D, none-today E-H, scrolled I-L, loading M-P, setup Q-T, rate-limited U-X, offline Y-AB |
| [design/key-faces-round-2-b/sheet.png](design/key-faces-round-2-b/sheet.png) (key face, layout B) | ci-pass A-D, ci-fail E-H, ci-running I-L, ci-none M-P, prs Q-T, contributions U-X, alerts-hidden Y-AB, releases AC-AF, platform-minor AG-AJ, budget AK-AN, setup AO-AR, token-expired AS-AV, rate-limited AW-AZ, offline BA-BD, private-hidden BE-BH |

The notifications row was dropped from the key states (story 9 is out of v1).

| State colour | mono | status | neon-cm | neon-lv |
|---|---|---|---|---|
| pass (symbol / value) | white / white | #34d399 / white | #39ff88 / #39ff88 | #c6ff00 / #c6ff00 |
| fail | white / white | #ef4444 / white | #ff2b5e / #ff2b5e | #ff2b5e / #ff2b5e |
| running | white / white | #f5a623 / white | #ffd60a / #ffd60a | #ffd60a / #ffd60a |
| count (PRs, releases) | white | #60a5fa | #ff2bd6 symbol, #00f0ff value | #c77dff symbol, #c6ff00 value |
| warn (set up, rate limit, expiry marker, alerts) | white | #f5a623 | #ffd60a | #ffd60a |
| faded (stale value and symbol) | #5a5a5a | #5a5a5a | #4a4f5a | #4f4a5a |
| heatmap, 5 levels | greys | #1a2420 to #86efac | #0d1418, #06465a, #0098b8, #00f0ff, #ff2bd6 | #130e1c, #3b1a66, #7e22ce, #b026ff, #c6ff00 |
| glow | none | none | blur 1.6 px | blur 1.6 px |

Chosen (2026-12-23): column **6** (neon) for the icons; themes **mono** (default), **neon** and **status**; stale and
disabled pictures in the "off" grey. The neon theme for the control bar and keys was derived from column 6 (it was
not one of the round-2 theme columns): see "Final" below.

## Final

Final mockups (2026-12-23) with the three themes in the columns, **mono** (default), **status** and **neon**; the
rows and letters are those of the round-2 sheets with three columns instead of four:

| Sheet | Rows (states) and letters (mono, status, neon) |
|---|---|
| [design/control-bar-final-a/sheet.png](design/control-bar-final-a/sheet.png) | passing A-C, failing D-F, running G-I, no-ci J-L, loading M-O, setup P-R, token S-U, rate-limited V-X, offline Y-AA, private-hidden AB-AD |
| [design/control-bar-final-c/sheet.png](design/control-bar-final-c/sheet.png) | checks-passing A-C, checks-failing D-F, checks-running + draft G-I, approved J-L, titles-on M-O, private-hidden P-R, empty S-U, setup V-X, rate-limited Y-AA, offline AB-AD |
| [design/control-bar-final-d/sheet.png](design/control-bar-final-d/sheet.png) | normal A-C, none-today D-F, scrolled G-I, loading J-L, setup M-O, rate-limited P-R, offline S-U |
| [design/key-faces-final-b/sheet.png](design/key-faces-final-b/sheet.png) | ci-pass A-C, ci-fail D-F, ci-running G-I, ci-none J-L, prs M-O, contributions P-R, alerts-hidden S-U, releases V-X, platform-minor Y-AA, budget AB-AD, setup AE-AG, token-expired AH-AJ, rate-limited AK-AM, offline AN-AP, private-hidden AQ-AS |

The **neon** theme (from column 6): black background, values and counts #60a5fa, accent #a78bfa, pass #4ade80,
fail #f43f5e, running and warnings #facc15, faded #4b5262, heatmap #111522, #1e3a8a, #3b5bdb, #60a5fa, #a78bfa,
and a soft glow (1.6 px blur in the mockups) on the symbol and the value. The value follows the state's colour.
**status** and **mono** are as in the colour tables above.

Final icons (`design/final/`, made by `design/tools/make_final.py`, exported by `scripts/export_icons.py`):

| File | Becomes | From |
|---|---|---|
| `plugin.svg` | plugin icon 144x144 | plugin symbol, neon |
| `category.svg` | category icon 56x56 | plugin symbol, mono (white on transparent) |
| `icon-<action>.svg`, `key-<action>.svg`, `knob-<action>.svg` | action-list icon 72x72 and the action's default picture (144x144, or 176x112 for knob-only actions) | neon: ci = CI pass, overview = CI running, counts and queue = pull requests, repos and status = plugin symbol, contributions, alerts, releases, budget = key |
| `glyph-<name>.svg` | `static/img/glyph-<name>.png`, 144x144 masks the renderer tints with the theme's state colour | ci-pass, ci-fail, ci-running, ci-none, prs, contributions, alerts, releases, plugin, key (single colour) |

Two pairs of actions share a symbol (counts and queue; repos and status); the action names tell them apart. The key
symbol and the "no CI" dotted ring were drawn for the round-1 mockups and approved with them.

## Questions for the user

All answered on 2026-12-23 (see "Decisions"). To confirm on the device (step 16): the neon theme derived from
column 6, and the shared symbols above.

## Regenerating

- Source SVGs (repository root): `design/icons/<subject>/<family>-<subject>[-state].svg`; colour treatments in
  `design/colour/<subject>/` (`rounded-*` from round 1, `filled-*` from round 2); control-bar layouts
  `design/control-bar-{a,b,c,d}.svg` with `design/states-repo-a.json`, `states-repo-b.json`, `states-prs.json`,
  `states-heatmap.json`; key layouts `design/key-{a,b,c}.svg` with `design/states-key.json`. All of them now use
  the filled glyphs and the round-2 themes. Mockups of the chosen layouts are in `design/knob/mockups-{a,c,d}` and
  `design/key/mockups-b`. The chosen icons will go to `design/final/` (step 3, stage C).
- Generators: `design/tools/make_icons.py` (icon candidates), `design/tools/make_layouts.py design filled`
  (layout templates and states files with the filled glyphs; round 1 ran it with `rounded`), and
  `design/tools/make_colour_round2.py <svg-tools.mjs>` (colour round 2 and `design/tools/colour-round-2-order.txt`).
  Edit the SVGs by hand for small changes.
- Sheets (`$SKILL_DIR` = the Stream Dock skill's folder):
  ```bash
  node $SKILL_DIR/scripts/svg-tools.mjs check design/icons
  node $SKILL_DIR/scripts/svg-tools.mjs sheet --size key --columns 9 --title "Icons round 1" --out specs/001-github-monitor/design/icons-round-1 $(cat design/tools/icons-order.txt)
  python3 design/tools/make_colour_round2.py $SKILL_DIR/scripts/svg-tools.mjs
  node $SKILL_DIR/scripts/svg-tools.mjs sheet --size key --columns 10 --title "Colour round 2 - filled" --out specs/001-github-monitor/design/colour-round-2 $(cat design/tools/colour-round-2-order.txt)
  python3 design/tools/make_layouts.py design filled
  node $SKILL_DIR/scripts/svg-tools.mjs mockup design/control-bar-a.svg --states design/states-repo-a.json --out design/knob/mockups-a
  node $SKILL_DIR/scripts/svg-tools.mjs sheet --size knob --columns 4 --title "Bar A round 2" --out specs/001-github-monitor/design/control-bar-round-2-a design/knob/mockups-a
  node $SKILL_DIR/scripts/svg-tools.mjs mockup design/key-b.svg --states design/states-key.json --out design/key/mockups-b
  node $SKILL_DIR/scripts/svg-tools.mjs sheet --size key --columns 4 --title "Keys B round 2" --out specs/001-github-monitor/design/key-faces-round-2-b design/key/mockups-b
  ```
  (likewise C with `states-prs.json` and D with `states-heatmap.json`). Round 1's colour sheet used `treat` with
  the accents in its table and `design/tools/colour-order.txt`.
- PNGs without the resvg renderer: copy the sheet folder to a Windows folder and run headless Chrome on
  `sheet.svg` at the sheet's exact size, for example
  `chrome.exe --headless=new --disable-gpu --hide-scrollbars --user-data-dir=<profile> --window-size=<width>,<height> --screenshot=<folder>\sheet.png file:///<folder>/sheet.svg`.
- Device pictures will be rendered by the plugin's renderer (step 12) to match the chosen mockups; screenshots for
  the README by a script written in step 17.
