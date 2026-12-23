"""Fill design/final/ with the chosen icons (filled family, colour round 2 column 6 "neon") and the glyph masks.

Usage: python3 design/tools/make_final.py <svg-tools.mjs>   (run from the repository root)

- plugin.svg, icon-<action>.svg, key-<action>.svg, knob-<action>.svg: the neon treatment chosen on 2026-12-23
  (#60a5fa with #a78bfa accent parts; CI icons in their status hues: pass #34d399/#4ade80, fail #ef4444/#f43f5e,
  running #f5a623/#facc15);
- category.svg: the plugin symbol in mono (white on a transparent background);
- glyph-<name>.svg: single-colour masks (currentColor) the plugin's renderer tints with the theme's state colour.
"""

import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

TOOLS = sys.argv[1]
ICONS = Path("design/icons")
FINAL = Path("design/final")

NEUTRAL = ("#60a5fa", "#a78bfa")
CI = {"ci-pass": ("#34d399", "#4ade80"), "ci-fail": ("#ef4444", "#f43f5e"), "ci-running": ("#f5a623", "#facc15")}

# The token / set-up key symbol of the approved key-face and control-bar mockups, in the filled style.
KEY_SVG = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 144 144" width="144" height="144">
<path fill="currentColor" fill-rule="evenodd" d="M24 72 A24 24 0 1 0 72 72 A24 24 0 1 0 24 72 Z M38 72 A10 10 0 1 0 58 72 A10 10 0 1 0 38 72 Z"/>
<path fill="currentColor" d="M66 64 H124 V80 H114 V96 H100 V80 H92 V90 H80 V80 H66 Z"/>
</svg>
"""
# "No CI" / loading: a dotted ring with a dash, as in the mockups.
NONE_SVG = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 144 144" width="144" height="144">
<g fill="none" stroke="currentColor" stroke-width="10" stroke-linecap="round"><circle cx="72" cy="72" r="50" stroke-dasharray="2 18"/><path d="M54 72 H90"/></g>
</svg>
"""

# action -> the glyph its action-list icon and default picture use
ACTION_ICONS = {
    "ci": "ci-pass",
    "overview": "ci-running",
    "counts": "prs",
    "repos": "plugin",
    "queue": "prs",
    "contributions": "contributions",
    "alerts": "alerts",
    "releases": "releases",
    "status": "plugin",
    "budget": "key",
}
KNOB_ONLY = {"repos", "queue"}
GLYPHS = ["ci-pass", "ci-fail", "ci-running", "ci-none", "prs", "contributions", "alerts", "releases", "plugin", "key"]


def source(key: str) -> Path:
    if key == "key":
        return ICONS / "key" / "filled-key.svg"
    if key == "ci-none":
        return ICONS / "ci" / "filled-ci-none.svg"
    return ICONS / key.partition("-")[0] / f"filled-{key}.svg"


def neon(key: str, out: Path, size: str = "key") -> None:
    colours = CI.get(key, NEUTRAL)
    with tempfile.TemporaryDirectory() as tmp:
        subprocess.run(
            ["node", TOOLS, "treat", str(source(key)), "--treatment", "neon", "--accent", colours[0],
             "--accent2", colours[1], "--size", size, "--out", tmp],
            check=True, capture_output=True,
        )  # fmt: skip
        shutil.copy(Path(tmp) / f"{source(key).stem}-neon.svg", out)


def main() -> None:
    (ICONS / "key").mkdir(parents=True, exist_ok=True)
    (ICONS / "key" / "filled-key.svg").write_text(KEY_SVG)
    (ICONS / "ci" / "filled-ci-none.svg").write_text(NONE_SVG)
    if FINAL.exists():
        shutil.rmtree(FINAL)
    FINAL.mkdir(parents=True)
    neon("plugin", FINAL / "plugin.svg")
    category = source("plugin").read_text()
    (FINAL / "category.svg").write_text(category)
    for action, key in ACTION_ICONS.items():
        neon(key, FINAL / f"icon-{action}.svg")
        if action in KNOB_ONLY:
            neon(key, FINAL / f"knob-{action}.svg", size="knob")
        else:
            neon(key, FINAL / f"key-{action}.svg")
    for key in GLYPHS:
        text = source(key).read_text()
        (FINAL / f"glyph-{key}.svg").write_text(re.sub(r"\s+class=\"accent\"", "", text))
    print("\n".join(sorted(p.name for p in FINAL.iterdir())))


if __name__ == "__main__":
    main()
