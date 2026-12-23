"""Colour round 2: every treatment of the chosen filled family, plus fluorescent two-colour variants.

Usage: python3 design/tools/make_colour_round2.py <svg-tools.mjs>   (run from the repository root)
Writes design/colour/<subject>/filled-<key>-<treatment>.svg and design/tools/colour-round-2-order.txt (the sheet's
file order: one row per subject, one column per treatment).

Columns: mono, flat, duotone, gradient, pastel, neon, off (a neutral blue/violet accent; CI icons keep their status
hues), then neon-cm (fluorescent cyan + magenta), neon-lv (fluorescent violet + lime) and neon-gradient (a
cyan-to-magenta gradient with a glow). In the fluorescent columns the CI badges keep fluorescent status colours
(green pass, red fail, yellow running) so the state stays readable.
"""

import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

TOOLS = sys.argv[1]
ICONS = Path("design/icons")
OUT = Path("design/colour")
KEYS = ["plugin", "ci-pass", "ci-fail", "ci-running", "prs", "notifications", "releases", "alerts", "contributions"]

NEUTRAL = ("#60a5fa", "#a78bfa")
CI_NEUTRAL = {
    "ci-pass": ("#34d399", "#4ade80"),
    "ci-fail": ("#ef4444", "#f43f5e"),
    "ci-running": ("#f5a623", "#facc15"),
}
# Fluorescent palettes: (accent = the main lines, accent2 = the accent parts). Filled CI badges are accent parts.
CM = ("#00f0ff", "#ff2bd6")
CI_CM = {"ci-pass": ("#00f0ff", "#39ff88"), "ci-fail": ("#00f0ff", "#ff2b5e"), "ci-running": ("#00f0ff", "#ffd60a")}
LV = ("#b026ff", "#c6ff00")
CI_LV = {"ci-pass": ("#b026ff", "#c6ff00"), "ci-fail": ("#b026ff", "#ff2b5e"), "ci-running": ("#b026ff", "#ffd60a")}
GRAD = ("#00f0ff", "#ff2bd6")
CI_GRAD = {"ci-pass": ("#39ff88", "#00f0ff"), "ci-fail": ("#ff2b5e", "#ff2bd6"), "ci-running": ("#ffd60a", "#ff8a00")}

COLUMNS = ["mono", "flat", "duotone", "gradient", "pastel", "neon", "off", "neon-cm", "neon-lv", "neon-gradient"]
GLOW = (
    '<filter id="sdt-glow" x="-30%" y="-30%" width="160%" height="160%">'
    '<feGaussianBlur stdDeviation="3" result="blur"/><feMerge><feMergeNode in="blur"/>'
    '<feMergeNode in="SourceGraphic"/></feMerge></filter>'
)


def treat(icon: Path, treatment: str, colours, out_dir: Path) -> Path:
    args = ["node", TOOLS, "treat", str(icon), "--treatment", treatment, "--out", str(out_dir)]
    if colours:
        args += ["--accent", colours[0], "--accent2", colours[1]]
    subprocess.run(args, check=True, capture_output=True)
    return out_dir / f"{icon.stem}-{treatment}.svg"


def add_glow(text: str) -> str:
    text = text.replace("</defs>", GLOW + "</defs>", 1)
    return re.sub(r'(<g color="[^"]*")', r'\1 filter="url(#sdt-glow)"', text, count=1)


order = []
for key in KEYS:
    subject = key.partition("-")[0]
    icon = ICONS / subject / f"filled-{key}.svg"
    dest = OUT / subject
    dest.mkdir(parents=True, exist_ok=True)
    neutral = CI_NEUTRAL.get(key, NEUTRAL)
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        for column in COLUMNS:
            target = dest / f"filled-{key}-{column}.svg"
            if column in ("mono", "flat", "duotone", "gradient", "pastel", "neon"):
                shutil.copy(treat(icon, column, neutral, tmp), target)
            elif column == "off":
                shutil.copy(treat(icon, "off", None, tmp), target)
            elif column == "neon-cm":
                shutil.copy(treat(icon, "neon", CI_CM.get(key, CM), tmp), target)
            elif column == "neon-lv":
                shutil.copy(treat(icon, "neon", CI_LV.get(key, LV), tmp), target)
            else:
                path = treat(icon, "gradient", CI_GRAD.get(key, GRAD), tmp)
                target.write_text(add_glow(path.read_text()))
            order.append(str(target))

Path("design/tools/colour-round-2-order.txt").write_text("\n".join(order) + "\n")
print(f"{len(order)} files")
