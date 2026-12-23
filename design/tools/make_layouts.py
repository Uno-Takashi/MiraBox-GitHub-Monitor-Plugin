"""Write control-bar (176x112) and key-face (144x144) layout templates plus their states files.

Usage: python3 make_layouts.py <repo>/design [family]   (family: rounded in round 1, filled from round 2)
Reads the glyphs from design/icons/<subject>/<family>-<key>.svg. The templates use svg-tools.mjs mockup
placeholders: {{key}}, {{#flag}}..{{/flag}}, {{^flag}}..{{/flag}}.
"""

import json
import random
import re
import sys
from pathlib import Path

DESIGN = Path(sys.argv[1])
FAMILY = sys.argv[2] if len(sys.argv) > 2 else "rounded"
FONT = "Segoe UI, Helvetica, Arial, DejaVu Sans, sans-serif"


def glyph(key: str) -> str:
    subject = key.partition("-")[0]
    text = (DESIGN / "icons" / subject / f"{FAMILY}-{key}.svg").read_text()
    inner = re.search(r"<svg[^>]*>([\s\S]*)</svg>", text).group(1).strip()
    return inner


# A small key glyph (token / set-up), drawn like the rounded family, or solid for the filled family.
KEY_GLYPH_FILLED = """<path fill="currentColor" fill-rule="evenodd" d="M24 72 A24 24 0 1 0 72 72 A24 24 0 1 0 24 72 Z M38 72 A10 10 0 1 0 58 72 A10 10 0 1 0 38 72 Z"/>
<path fill="currentColor" d="M66 64 H124 V80 H114 V96 H100 V80 H92 V90 H80 V80 H66 Z"/>"""
KEY_GLYPH = """<g fill="none" stroke="currentColor" stroke-width="10" stroke-linecap="round" stroke-linejoin="round">
  <circle cx="48" cy="72" r="22"/>
  <path d="M70 72 H122 M106 72 V92 M90 72 V86"/>
</g>"""

GLYPHS = {
    "g_pass": glyph("ci-pass"),
    "g_fail": glyph("ci-fail"),
    "g_run": glyph("ci-running"),
    "g_none": """<g fill="none" stroke="currentColor" stroke-width="10" stroke-linecap="round"><circle cx="72" cy="72" r="50" stroke-dasharray="2 18"/><path d="M54 72 H90"/></g>""",
    "g_prs": glyph("prs"),
    "g_bell": glyph("notifications"),
    "g_contrib": glyph("contributions"),
    "g_alert": glyph("alerts"),
    "g_tag": glyph("releases"),
    "g_pulse": glyph("plugin"),
    "g_key": KEY_GLYPH_FILLED if FAMILY == "filled" else KEY_GLYPH,
}


def glyph_blocks(x, y, scale, colour):
    body = "".join(f"{{{{#{flag}}}}}{markup}{{{{/{flag}}}}}" for flag, markup in GLYPHS.items())
    return f'<g color="{colour}" filter="{{{{glow}}}}" transform="translate({x} {y}) scale({scale})">{body}</g>'


STALE_COLOUR = "{{#stale}}{{faded}}{{/stale}}{{^stale}}{{tone}}{{/stale}}"
NOTE_COLOUR = "{{#stale}}{{tone}}{{/stale}}{{^stale}}{{dim}}{{/stale}}"


def text(x, y, size, fill, content, anchor="start", weight=None, glow=False):
    w = f' font-weight="{weight}"' if weight else ""
    a = f' text-anchor="{anchor}"' if anchor != "start" else ""
    g = ' filter="{{glow}}"' if glow else ""
    return f'<text x="{x}" y="{y}"{a} font-family="{FONT}" font-size="{size}"{w} fill="{fill}"{g}>{content}</text>'


def svg(w, h, parts, comment):
    body = "\n  ".join(parts)
    defs = (
        '<defs><filter id="glow" x="-30%" y="-30%" width="160%" height="160%"><feGaussianBlur stdDeviation="1.6" '
        'result="b"/><feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge></filter></defs>'
    )
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}">\n  <!-- {comment} -->\n  {defs}\n  {body}\n</svg>\n'


EXPIRY = '{{#expiring}}<circle cx="168" cy="8" r="3.5" fill="{{warn}}"/>{{/expiring}}'

# ------------------------------------------------------------------------------------------- control bar A
cb_a = svg(
    176,
    112,
    [
        '<rect width="176" height="112" fill="{{bg}}"/>',
        text(12, 24, 15, "{{fg}}", "{{label}}"),
        text(164, 24, 13, "{{dim}}", "{{pos}}", "end"),
        EXPIRY,
        glyph_blocks(10, 34, 0.32, STALE_COLOUR),
        text(64, 62, 24, "{{valueColor}}", "{{value}}", glow=True),
        text(64, 80, 12, NOTE_COLOUR, "{{note}}"),
        text(12, 102, 13, "{{fg}}", "PR {{prs}}"),
        text(54, 102, 13, "{{fg}}", "IS {{issues}}"),
        text(96, 102, 13, "{{fg}}", "AL {{alerts}}"),
        text(164, 102, 12, "{{dim}}", "{{age}}", "end"),
    ],
    "Control-bar layout A (repository browser, status first): label and position on top, the CI state as a symbol and a word, a note (branch or problem), counts and age at the bottom.",
)

# ------------------------------------------------------------------------------------------- control bar B
cb_b = svg(
    176,
    112,
    [
        '<rect width="176" height="112" fill="{{bg}}"/>',
        text(12, 24, 15, "{{fg}}", "{{label}}"),
        text(140, 24, 12, NOTE_COLOUR, "{{note}}", "end"),
        glyph_blocks(146, 8, 0.15, STALE_COLOUR),
        EXPIRY,
        text(32, 68, 28, "{{valueColor}}", "{{prs}}", "middle"),
        text(88, 68, 28, "{{valueColor}}", "{{issues}}", "middle"),
        text(
            144, 68, 28, "{{#plain}}{{valueColor}}{{/plain}}{{^plain}}{{alertColor}}{{/plain}}", "{{alerts}}", "middle"
        ),
        text(32, 86, 12, "{{dim}}", "PRS", "middle"),
        text(88, 86, 12, "{{dim}}", "ISSUES", "middle"),
        text(144, 86, 12, "{{dim}}", "ALERTS", "middle"),
        '<rect x="12" y="99" width="152" height="4" rx="2" fill="{{track}}"/>',
        '<rect x="{{thumb}}" y="99" width="24" height="4" rx="2" fill="{{fg}}"/>',
    ],
    "Control-bar layout B (repository browser, counts first): label and a small CI symbol on top, three counts in large type, a position bar at the bottom.",
)

# ------------------------------------------------------------------------------------------- control bar C
cb_c = svg(
    176,
    112,
    [
        '<rect width="176" height="112" fill="{{bg}}"/>',
        text(12, 27, 22, "{{fg}}", "{{num}}"),
        text(164, 24, 13, "{{dim}}", "{{pos}}", "end"),
        EXPIRY,
        text(12, 45, 13, "{{dim}}", "{{line2}}"),
        glyph_blocks(10, 53, 0.21, STALE_COLOUR),
        text(48, 69, 15, "{{valueColor}}", "{{checks}}", glow=True),
        text(48, 87, 13, NOTE_COLOUR, "{{review}}"),
        '{{#draft}}<rect x="82" y="11" width="42" height="18" rx="4" fill="none" stroke="{{dim}}" stroke-width="1.5"/>'
        + text(103, 24, 12, "{{dim}}", "DRAFT", "middle")
        + "{{/draft}}",
        '<rect x="12" y="100" width="152" height="4" rx="2" fill="{{track}}"/>',
        '<rect x="{{thumb}}" y="100" width="24" height="4" rx="2" fill="{{fg}}"/>',
    ],
    "Control-bar layout C (pull request queue): number and position, repository (or title when allowed), the checks as a symbol and words, the review decision, a draft badge, a position bar.",
)

# ------------------------------------------------------------------------------------------- control bar D
random.seed(7)
cells = []
for week in range(16):
    for day in range(7):
        weekend = day in (0, 6)
        r = random.random()
        level = 0 if r < (0.55 if weekend else 0.25) else 1 if r < 0.6 else 2 if r < 0.8 else 3 if r < 0.93 else 4
        if week == 15 and day > 1:  # the current week: only Sunday and Monday so far
            continue
        cells.append(
            f'<rect x="{9 + week * 10}" y="{32 + day * 10}" width="8" height="8" rx="1.5" fill="{{{{heat{level}}}}}"/>'
        )
cb_d = svg(
    176,
    112,
    [
        '<rect width="176" height="112" fill="{{bg}}"/>',
        text(12, 22, 15, "{{fg}}", "{{streak}}"),
        text(164, 22, 13, "{{tone}}", "{{today}}", "end"),
        EXPIRY,
        '{{#grid}}<g opacity="{{gridOpacity}}" filter="{{glow}}">' + "".join(cells) + "</g>{{/grid}}",
        "{{^grid}}"
        + text(12, 70, 24, "{{valueColor}}", "{{value}}")
        + text(12, 90, 12, "{{tone}}", "{{note}}")
        + "{{/grid}}",
    ],
    "Control-bar layout D (contribution heatmap): streak and today on top, 16 weeks x 7 days below; turning scrolls weeks.",
)

# ------------------------------------------------------------------------------------------- key faces
key_a = svg(
    144,
    144,
    [
        '<rect width="144" height="144" fill="{{bg}}"/>',
        glyph_blocks(38, 12, 0.47, STALE_COLOUR),
        text(72, 108, 22, "{{valueColor}}", "{{value}}", "middle"),
        text(72, 130, 13, NOTE_COLOUR, "{{caption}}", "middle"),
        '{{#expiring}}<circle cx="134" cy="10" r="4" fill="{{warn}}"/>{{/expiring}}',
    ],
    "Key layout A (symbol first): a 68 px symbol, the value, a caption.",
)
key_b = svg(
    144,
    144,
    [
        '<rect width="144" height="144" fill="{{bg}}"/>',
        glyph_blocks(10, 10, 0.24, STALE_COLOUR),
        text(134, 32, 13, NOTE_COLOUR, "{{tag}}", "end"),
        text(72, 92, 40, "{{valueColor}}", "{{big}}", "middle", glow=True),
        text(72, 126, 13, "{{dim}}", "{{caption}}", "middle"),
        '{{#expiring}}<circle cx="134" cy="10" r="4" fill="{{warn}}"/>{{/expiring}}',
    ],
    "Key layout B (value first): a small symbol top left, a short state or problem top right, the value in large type, a caption.",
)
key_c = svg(
    144,
    144,
    [
        '<rect width="144" height="144" fill="{{bg}}"/>',
        f'<rect x="7" y="7" width="130" height="130" rx="22" fill="none" stroke="{STALE_COLOUR}" stroke-width="5"/>',
        glyph_blocks(38, 16, 0.47, STALE_COLOUR),
        text(72, 106, 17, "{{valueColor}}", "{{value}}", "middle"),
        text(72, 124, 12, NOTE_COLOUR, "{{caption}}", "middle"),
        '{{#expiring}}<circle cx="124" cy="20" r="4" fill="{{warn}}"/>{{/expiring}}',
    ],
    "Key layout C (status frame): a frame in the state's colour, a symbol, the value and a caption inside the frame.",
)

for name, content in {
    "control-bar-a.svg": cb_a,
    "control-bar-b.svg": cb_b,
    "control-bar-c.svg": cb_c,
    "control-bar-d.svg": cb_d,
    "key-a.svg": key_a,
    "key-b.svg": key_b,
    "key-c.svg": key_c,
}.items():
    (DESIGN / name).write_text(content)

# ------------------------------------------------------------------------------------------- themes
GREYS = ["#1c1c1c", "#4a4a4a", "#7c7c7c", "#b4b4b4", "#ffffff"]
THEMES = {
    "mono": {
        "bg": "#000000",
        "fg": "#ffffff",
        "dim": "#8c8c8c",
        "track": "#3c3c3c",
        "value": "#ffffff",
        "accent": "#ffffff",
        "pass": "#ffffff",
        "fail": "#ffffff",
        "running": "#ffffff",
        "count": "#ffffff",
        "warn": "#ffffff",
        "offline": "#6e6e6e",
        "faded": "#5a5a5a",
        "alertColor": "#ffffff",
        "glow": "none",
        "vpass": "#ffffff",
        "vfail": "#ffffff",
        "vrunning": "#ffffff",
        "vwarn": "#ffffff",
        **{f"heat{i}": c for i, c in enumerate(GREYS)},
    },
    "status": {
        "bg": "#000000",
        "fg": "#ffffff",
        "dim": "#8c8c8c",
        "track": "#3c3c3c",
        "value": "#ffffff",
        "accent": "#60a5fa",
        "pass": "#34d399",
        "fail": "#ef4444",
        "running": "#f5a623",
        "count": "#60a5fa",
        "warn": "#f5a623",
        "offline": "#6e6e6e",
        "faded": "#5a5a5a",
        "alertColor": "#f97316",
        "glow": "none",
        "vpass": "#ffffff",
        "vfail": "#ffffff",
        "vrunning": "#ffffff",
        "vwarn": "#ffffff",
        **{f"heat{i}": c for i, c in enumerate(["#1a2420", "#0f4d2e", "#15803d", "#22c55e", "#86efac"])},
    },
    "neon": {
        "bg": "#000000",
        "fg": "#ffffff",
        "dim": "#8c9bb5",
        "track": "#1e2a44",
        "value": "#60a5fa",
        "accent": "#a78bfa",
        "pass": "#4ade80",
        "fail": "#f43f5e",
        "running": "#facc15",
        "count": "#60a5fa",
        "warn": "#facc15",
        "offline": "#6e6e6e",
        "faded": "#4b5262",
        "alertColor": "#a78bfa",
        "glow": "url(#glow)",
        "vpass": "#4ade80",
        "vfail": "#f43f5e",
        "vrunning": "#facc15",
        "vwarn": "#facc15",
        **{f"heat{i}": c for i, c in enumerate(["#111522", "#1e3a8a", "#3b5bdb", "#60a5fa", "#a78bfa"])},
    },
}
DESC = (
    "States and themes for svg-tools.mjs mockup. Sample values are invented (no real account data). Theme keys are "
    "colours; a state's tone picks the colour of status parts, valueTone the colour of the value; flags switch "
    "template blocks (glyph flags g_*, stale, expiring, draft, grid)."
)


def write_states(name, states):
    # The value follows the state's colour in themes that set v<tone> to a colour (fluorescent themes); mono and
    # status keep it white.
    for state in states:
        if "valueTone" not in state and state.get("tone") in ("pass", "fail", "running", "warn"):
            state["valueTone"] = "v" + state["tone"]
    (DESIGN / name).write_text(json.dumps({"description": DESC, "themes": THEMES, "states": states}, indent=2) + "\n")


repo_states = [
    {
        "name": "passing",
        "tone": "pass",
        "flags": {"g_pass": True},
        "values": {
            "label": "my-plugin",
            "pos": "3/12",
            "value": "passing",
            "note": "main",
            "counts": "PR 3   IS 1   AL !",
            "age": "2m ago",
            "prs": "3",
            "issues": "1",
            "alerts": "!",
            "thumb": 40,
        },
    },
    {
        "name": "failing",
        "tone": "fail",
        "flags": {"g_fail": True},
        "values": {
            "label": "my-plugin",
            "pos": "3/12",
            "value": "failing",
            "note": "main  test.yml",
            "counts": "PR 3   IS 1   AL !",
            "age": "5m ago",
            "prs": "3",
            "issues": "1",
            "alerts": "!",
            "thumb": 40,
        },
    },
    {
        "name": "running",
        "tone": "running",
        "flags": {"g_run": True},
        "values": {
            "label": "my-plugin",
            "pos": "3/12",
            "value": "running",
            "note": "main  build.yml",
            "counts": "PR 3   IS 1   AL !",
            "age": "now",
            "prs": "3",
            "issues": "1",
            "alerts": "!",
            "thumb": 40,
        },
    },
    {
        "name": "no-ci",
        "tone": "faded",
        "valueTone": "faded",
        "flags": {"g_none": True},
        "values": {
            "label": "notes",
            "pos": "4/12",
            "value": "no CI",
            "note": "no workflow runs",
            "counts": "PR 0   IS 2   AL 0",
            "age": "",
            "prs": "0",
            "issues": "2",
            "alerts": "0",
            "thumb": 54,
        },
    },
    {
        "name": "loading",
        "tone": "faded",
        "valueTone": "faded",
        "flags": {"g_none": True},
        "values": {
            "label": "my-plugin",
            "pos": "--",
            "value": "--",
            "note": "",
            "counts": "PR --   IS --   AL --",
            "age": "",
            "prs": "--",
            "issues": "--",
            "alerts": "--",
            "thumb": 12,
        },
    },
    {
        "name": "setup",
        "tone": "warn",
        "valueTone": "faded",
        "flags": {"g_key": True},
        "values": {
            "label": "GitHub",
            "pos": "",
            "value": "SET UP",
            "note": "add a token",
            "counts": "",
            "age": "",
            "prs": "--",
            "issues": "--",
            "alerts": "--",
            "thumb": 12,
        },
    },
    {
        "name": "token",
        "tone": "fail",
        "valueTone": "faded",
        "flags": {"g_key": True},
        "values": {
            "label": "GitHub",
            "pos": "",
            "value": "TOKEN",
            "note": "expired or revoked",
            "counts": "",
            "age": "",
            "prs": "--",
            "issues": "--",
            "alerts": "--",
            "thumb": 12,
        },
    },
    {
        "name": "rate-limited",
        "tone": "warn",
        "valueTone": "faded",
        "flags": {"g_pass": True, "stale": True},
        "values": {
            "label": "my-plugin",
            "pos": "3/12",
            "value": "passing",
            "note": "RATE LIMIT  14:05",
            "counts": "PR 3   IS 1   AL !",
            "age": "12m ago",
            "prs": "3",
            "issues": "1",
            "alerts": "!",
            "thumb": 40,
        },
    },
    {
        "name": "offline",
        "tone": "offline",
        "valueTone": "faded",
        "flags": {"g_pass": True, "stale": True},
        "values": {
            "label": "my-plugin",
            "pos": "3/12",
            "value": "passing",
            "note": "OFFLINE",
            "counts": "PR 3   IS 1   AL !",
            "age": "20m ago",
            "prs": "3",
            "issues": "1",
            "alerts": "!",
            "thumb": 40,
        },
    },
    {
        "name": "private-hidden",
        "tone": "pass",
        "flags": {"g_pass": True, "expiring": True},
        "values": {
            "label": "private",
            "pos": "5/12",
            "value": "passing",
            "note": "main",
            "counts": "PR 1   IS 0   AL !",
            "age": "1h ago",
            "prs": "1",
            "issues": "0",
            "alerts": "!",
            "thumb": 68,
        },
    },
]
# Layout B shows the problem in the note slot on top; keep it short there.
repo_states_b = json.loads(json.dumps(repo_states))
for s in repo_states_b:
    s["values"]["note"] = {
        "passing": "",
        "failing": "",
        "running": "",
        "no-ci": "no CI",
        "loading": "",
        "setup": "SET UP",
        "token": "TOKEN",
        "rate-limited": "LIMIT 14:05",
        "offline": "OFFLINE",
        "private-hidden": "",
    }[s["name"]]
    if s["name"] in ("setup", "token"):
        s["values"]["label"] = "GitHub"
    if s["name"] == "rate-limited":
        s["values"]["label"] = "my-plu.."  # the renderer shortens the label to leave room for the note
for s in repo_states_b:
    if s["name"] in ("no-ci", "loading", "setup", "token", "rate-limited", "offline"):
        s["flags"]["plain"] = True
AGES = {"2m ago": "2m", "5m ago": "5m", "12m ago": "12m", "20m ago": "20m", "1h ago": "1h"}
for s in repo_states:
    s["values"]["age"] = AGES.get(s["values"]["age"], s["values"]["age"])
    s["values"].pop("counts", None)
for s in repo_states_b:
    s["values"].pop("counts", None)
    s["values"].pop("age", None)
write_states("states-repo-a.json", repo_states)
write_states("states-repo-b.json", repo_states_b)

pr_states = [
    {
        "name": "checks-passing",
        "tone": "pass",
        "flags": {"g_pass": True},
        "values": {
            "num": "#128",
            "pos": "2/7",
            "line2": "my-plugin",
            "checks": "checks passing",
            "review": "review required",
            "thumb": 34,
        },
    },
    {
        "name": "checks-failing",
        "tone": "fail",
        "flags": {"g_fail": True},
        "values": {
            "num": "#131",
            "pos": "3/7",
            "line2": "my-plugin",
            "checks": "checks failing",
            "review": "changes requested",
            "thumb": 56,
        },
    },
    {
        "name": "checks-running",
        "tone": "running",
        "flags": {"g_run": True, "draft": True},
        "values": {
            "num": "#133",
            "pos": "4/7",
            "line2": "notes",
            "checks": "checks running",
            "review": "no review yet",
            "thumb": 78,
        },
    },
    {
        "name": "approved",
        "tone": "pass",
        "flags": {"g_pass": True},
        "values": {
            "num": "#127",
            "pos": "1/7",
            "line2": "my-plugin",
            "checks": "checks passing",
            "review": "approved",
            "thumb": 12,
        },
    },
    {
        "name": "titles-on",
        "tone": "pass",
        "flags": {"g_pass": True},
        "values": {
            "num": "#128",
            "pos": "2/7",
            "line2": "Coalesce fast knob turns",
            "checks": "checks passing",
            "review": "review required",
            "thumb": 34,
        },
    },
    {
        "name": "private-hidden",
        "tone": "running",
        "flags": {"g_run": True, "expiring": True},
        "values": {
            "num": "#42",
            "pos": "5/7",
            "line2": "private",
            "checks": "checks running",
            "review": "review required",
            "thumb": 100,
        },
    },
    {
        "name": "empty",
        "tone": "faded",
        "valueTone": "faded",
        "flags": {"g_prs": True},
        "values": {
            "num": "0",
            "pos": "",
            "line2": "awaiting my review",
            "checks": "queue empty",
            "review": "",
            "thumb": 12,
        },
    },
    {
        "name": "setup",
        "tone": "warn",
        "valueTone": "faded",
        "flags": {"g_key": True},
        "values": {
            "num": "--",
            "pos": "",
            "line2": "pull request queue",
            "checks": "SET UP",
            "review": "add a token",
            "thumb": 12,
        },
    },
    {
        "name": "rate-limited",
        "tone": "warn",
        "valueTone": "faded",
        "flags": {"g_pass": True, "stale": True},
        "values": {
            "num": "#128",
            "pos": "2/7",
            "line2": "my-plugin",
            "checks": "checks passing",
            "review": "RATE LIMIT  14:05",
            "thumb": 34,
        },
    },
    {
        "name": "offline",
        "tone": "offline",
        "valueTone": "faded",
        "flags": {"g_pass": True, "stale": True},
        "values": {
            "num": "#128",
            "pos": "2/7",
            "line2": "my-plugin",
            "checks": "checks passing",
            "review": "OFFLINE",
            "thumb": 34,
        },
    },
]
write_states("states-prs.json", pr_states)

heat_states = [
    {
        "name": "normal",
        "tone": "pass",
        "flags": {"grid": True},
        "values": {"streak": "streak 12d", "today": "today 3", "gridOpacity": "1", "value": "", "note": ""},
    },
    {
        "name": "none-today",
        "tone": "warn",
        "flags": {"grid": True},
        "values": {"streak": "streak 11d", "today": "today 0", "gridOpacity": "1", "value": "", "note": ""},
    },
    {
        "name": "scrolled",
        "tone": "faded",
        "flags": {"grid": True},
        "values": {"streak": "Jun 2 - Sep 20", "today": "-12w", "gridOpacity": "1", "value": "", "note": ""},
    },
    {
        "name": "loading",
        "tone": "faded",
        "valueTone": "faded",
        "flags": {},
        "values": {"streak": "streak --", "today": "today --", "gridOpacity": "1", "value": "--", "note": ""},
    },
    {
        "name": "setup",
        "tone": "warn",
        "valueTone": "faded",
        "flags": {},
        "values": {
            "streak": "Contributions",
            "today": "",
            "gridOpacity": "1",
            "value": "SET UP",
            "note": "add a token",
        },
    },
    {
        "name": "rate-limited",
        "tone": "warn",
        "flags": {"grid": True, "stale": True},
        "values": {"streak": "streak 12d", "today": "LIMIT 14:05", "gridOpacity": "0.35", "value": "", "note": ""},
    },
    {
        "name": "offline",
        "tone": "offline",
        "flags": {"grid": True, "stale": True},
        "values": {"streak": "streak 12d", "today": "OFFLINE", "gridOpacity": "0.35", "value": "", "note": ""},
    },
]
write_states("states-heatmap.json", heat_states)

key_states = [
    {
        "name": "ci-pass",
        "tone": "pass",
        "flags": {"g_pass": True},
        "values": {"value": "passing", "big": "PASS", "tag": "", "caption": "my-plugin"},
    },
    {
        "name": "ci-fail",
        "tone": "fail",
        "flags": {"g_fail": True},
        "values": {"value": "failing", "big": "FAIL", "tag": "", "caption": "my-plugin"},
    },
    {
        "name": "ci-running",
        "tone": "running",
        "flags": {"g_run": True},
        "values": {"value": "running", "big": "RUN", "tag": "", "caption": "my-plugin"},
    },
    {
        "name": "ci-none",
        "tone": "faded",
        "valueTone": "faded",
        "flags": {"g_none": True},
        "values": {"value": "no CI", "big": "--", "tag": "", "caption": "notes"},
    },
    {
        "name": "prs",
        "tone": "count",
        "flags": {"g_prs": True},
        "values": {"value": "7", "big": "7", "tag": "", "caption": "to review"},
    },
    {
        "name": "contributions",
        "tone": "pass",
        "flags": {"g_contrib": True},
        "values": {"value": "12 days", "big": "12d", "tag": "", "caption": "today 3"},
    },
    {
        "name": "alerts-hidden",
        "tone": "warn",
        "flags": {"g_alert": True},
        "values": {"value": "high", "big": "HIGH", "tag": "", "caption": "alerts"},
    },
    {
        "name": "releases",
        "tone": "count",
        "flags": {"g_tag": True},
        "values": {"value": "1.2k", "big": "1.2k", "tag": "", "caption": "downloads"},
    },
    {
        "name": "platform-minor",
        "tone": "warn",
        "flags": {"g_pulse": True},
        "values": {"value": "minor", "big": "MINOR", "tag": "", "caption": "Actions"},
    },
    {
        "name": "budget",
        "tone": "pass",
        "flags": {"g_key": True, "expiring": True},
        "values": {"value": "64%", "big": "64%", "tag": "9d", "caption": "token 9 days"},
    },
    {
        "name": "setup",
        "tone": "warn",
        "valueTone": "faded",
        "flags": {"g_key": True},
        "values": {"value": "SET UP", "big": "--", "tag": "SET UP", "caption": "add a token"},
    },
    {
        "name": "token-expired",
        "tone": "fail",
        "valueTone": "faded",
        "flags": {"g_key": True},
        "values": {"value": "TOKEN", "big": "--", "tag": "TOKEN", "caption": "expired"},
    },
    {
        "name": "rate-limited",
        "tone": "warn",
        "valueTone": "faded",
        "flags": {"g_pass": True, "stale": True},
        "values": {"value": "passing", "big": "PASS", "tag": "LIMIT", "caption": "limit 14:05"},
    },
    {
        "name": "offline",
        "tone": "offline",
        "valueTone": "faded",
        "flags": {"g_pass": True, "stale": True},
        "values": {"value": "passing", "big": "PASS", "tag": "OFF", "caption": "offline"},
    },
    {
        "name": "private-hidden",
        "tone": "pass",
        "flags": {"g_pass": True},
        "values": {"value": "passing", "big": "PASS", "tag": "", "caption": "private"},
    },
]
write_states("states-key.json", key_states)
print("ok")
