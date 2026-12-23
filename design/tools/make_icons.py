"""Write the round-1 monochrome icon candidates for the GitHub Monitor plugin.

Usage: python3 make_icons.py <repo>/design/icons
Families: outline, rounded, filled, pixel. Subjects: plugin, ci (pass, fail, running), prs, notifications,
releases, alerts, contributions. Every file: viewBox 0 0 144 144, currentColor only, accent parts class="accent".
"""

import math
import sys
from pathlib import Path

OUT = Path(sys.argv[1])


def svg(inner: str) -> str:
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 144 144" width="144" height="144">\n'
        f"{inner.strip()}\n</svg>\n"
    )


def f(n: float) -> str:
    return f"{round(n, 2):g}"


def poly(points) -> str:
    return "M" + " L".join(f"{f(x)} {f(y)}" for x, y in points) + " Z"


def circle_path(cx, cy, r) -> str:
    return f"M{f(cx - r)} {f(cy)} A{f(r)} {f(r)} 0 1 0 {f(cx + r)} {f(cy)} A{f(r)} {f(r)} 0 1 0 {f(cx - r)} {f(cy)} Z"


def thick_polyline(points, w):
    """Outline polygon of a polyline of width w with miter joins and square caps (2 or more points)."""
    h = w / 2

    def norm(dx, dy):
        n = math.hypot(dx, dy)
        return dx / n, dy / n

    dirs = [norm(b[0] - a[0], b[1] - a[1]) for a, b in zip(points, points[1:])]
    normals = [(-dy, dx) for dx, dy in dirs]
    pts = list(points)
    pts[0] = (pts[0][0] - dirs[0][0] * h, pts[0][1] - dirs[0][1] * h)
    pts[-1] = (pts[-1][0] + dirs[-1][0] * h, pts[-1][1] + dirs[-1][1] * h)

    def side(sign):
        out = [(pts[0][0] + sign * normals[0][0] * h, pts[0][1] + sign * normals[0][1] * h)]
        for i in range(1, len(pts) - 1):
            n1, n2 = normals[i - 1], normals[i]
            mx, my = n1[0] + n2[0], n1[1] + n2[1]
            m = math.hypot(mx, my)
            mx, my = mx / m, my / m
            cos_half = mx * n1[0] + my * n1[1]
            length = h / cos_half
            out.append((pts[i][0] + sign * mx * length, pts[i][1] + sign * my * length))
        out.append((pts[-1][0] + sign * normals[-1][0] * h, pts[-1][1] + sign * normals[-1][1] * h))
        return out

    left = side(1)
    right = side(-1)
    return left + right[::-1]


def x_polygon(cx, cy, a, h):
    plus = [(h, a), (h, h), (a, h), (a, -h), (h, -h), (h, -a), (-h, -a), (-h, -h), (-a, -h), (-a, h), (-h, h), (-h, a)]
    c = s = math.sqrt(0.5)
    return [(cx + x * c - y * s, cy + x * s + y * c) for x, y in plus]


ORDER = ["plugin", "ci-pass", "ci-fail", "ci-running", "prs", "notifications", "releases", "alerts", "contributions"]
CONTRIB = [[1, 0, 2, 1], [2, 1, 0, 2], [0, 2, 2, 1], [1, 2, 1, 2]]
CONTRIB4 = [[1, 0, 3, 2], [3, 2, 0, 3], [0, 3, 2, 1], [2, 3, 1, 3]]


# ------------------------------------------------------------------------------------------------- outline
def outline():
    g = '<g fill="none" stroke="currentColor" stroke-width="6" stroke-linejoin="miter" stroke-linecap="square">'
    e = "</g>"
    icons = {}
    icons["plugin"] = f"""{g}
  <path d="M18 72 H36 L48 46 L62 100 L72 72 H80"/>
  <path d="M112 72 H126"/>
  <circle class="accent" stroke="currentColor" cx="96" cy="72" r="14"/>
{e}"""
    icons["ci-pass"] = f"""{g}
  <circle cx="72" cy="72" r="54"/>
  <path class="accent" stroke="currentColor" d="M47 74 L64 91 L97 57"/>
{e}"""
    icons["ci-fail"] = f"""{g}
  <circle cx="72" cy="72" r="54"/>
  <path class="accent" stroke="currentColor" d="M54 54 L90 90 M90 54 L54 90"/>
{e}"""
    icons["ci-running"] = f"""{g}
  <path d="M72 18 A54 54 0 1 1 18 72"/>
{e}
<g class="accent" fill="currentColor"><circle cx="50" cy="72" r="6"/><circle cx="72" cy="72" r="6"/><circle cx="94" cy="72" r="6"/></g>"""
    icons["prs"] = f"""{g}
  <circle cx="42" cy="32" r="11"/>
  <circle cx="42" cy="112" r="11"/>
  <path d="M42 43 V101"/>
  <g class="accent" stroke="currentColor">
    <circle cx="102" cy="112" r="11"/>
    <path d="M102 101 V62 Q102 40 80 40 H66"/>
    <path d="M78 28 L66 40 L78 52"/>
  </g>
{e}"""
    icons["notifications"] = f"""{g}
  <path d="M38 100 C48 92 50 84 50 72 V64 A22 22 0 0 1 94 64 V72 C94 84 96 92 106 100 Z"/>
  <path d="M62 110 A10 10 0 0 0 82 110"/>
  <path d="M72 30 V42"/>
{e}
<circle class="accent" fill="currentColor" cx="106" cy="34" r="10"/>"""
    icons["releases"] = f"""{g}
  <path d="M24 24 H70 L122 76 L76 122 L24 70 Z"/>
  <circle class="accent" stroke="currentColor" cx="50" cy="50" r="9"/>
{e}"""
    icons["alerts"] = f"""{g}
  <path d="M72 18 L116 32 V68 C116 96 98 114 72 126 C46 114 28 96 28 68 V32 Z"/>
  <path class="accent" stroke="currentColor" d="M72 47 V80"/>
{e}
<circle class="accent" fill="currentColor" cx="72" cy="97" r="6"/>"""
    cells_main, cells_accent = [], []
    for r, row in enumerate(CONTRIB):
        for c, level in enumerate(row):
            x, y = 17 + c * 30, 17 + r * 30
            if level == 0:
                cells_main.append(
                    f'<rect x="{x + 7}" y="{y + 7}" width="6" height="6" fill="currentColor" stroke="none"/>'
                )
            elif level == 1:
                cells_main.append(f'<rect x="{x + 3}" y="{y + 3}" width="14" height="14"/>')
            else:
                cells_accent.append(f'<rect x="{x}" y="{y}" width="20" height="20"/>')
    icons["contributions"] = (
        f"{g}\n  "
        + "\n  ".join(cells_main)
        + f"\n{e}\n"
        + '<g class="accent" fill="currentColor">'
        + "".join(cells_accent)
        + "</g>"
    )
    return icons


# ------------------------------------------------------------------------------------------------- rounded
def rounded():
    g = '<g fill="none" stroke="currentColor" stroke-width="10" stroke-linejoin="round" stroke-linecap="round">'
    e = "</g>"
    icons = {}
    icons["plugin"] = f"""{g}
  <path d="M20 72 H36 L48 46 L62 100 L72 72 H79"/>
  <path d="M113 72 H124"/>
  <circle class="accent" stroke="currentColor" cx="96" cy="72" r="15"/>
{e}"""
    icons["ci-pass"] = f"""{g}
  <circle cx="72" cy="72" r="50"/>
  <path class="accent" stroke="currentColor" stroke-width="12" d="M49 74 L64 89 L95 58"/>
{e}"""
    icons["ci-fail"] = f"""{g}
  <circle cx="72" cy="72" r="50"/>
  <path class="accent" stroke="currentColor" stroke-width="12" d="M55 55 L89 89 M89 55 L55 89"/>
{e}"""
    icons["ci-running"] = f"""{g}
  <path d="M72 22 A50 50 0 1 1 22 72"/>
{e}
<g class="accent" fill="currentColor"><circle cx="50" cy="72" r="7"/><circle cx="72" cy="72" r="7"/><circle cx="94" cy="72" r="7"/></g>"""
    icons["prs"] = f"""{g}
  <circle cx="42" cy="33" r="11"/>
  <circle cx="42" cy="111" r="11"/>
  <path d="M42 44 V100"/>
  <g class="accent" stroke="currentColor">
    <circle cx="102" cy="111" r="11"/>
    <path d="M102 100 V62 Q102 40 80 40 H67"/>
    <path d="M79 27 L66 40 L79 53"/>
  </g>
{e}"""
    icons["notifications"] = f"""{g}
  <path d="M38 100 C48 92 50 84 50 72 V64 A22 22 0 0 1 94 64 V72 C94 84 96 92 106 100 Z"/>
  <path d="M62 111 A10 10 0 0 0 82 111"/>
  <path d="M72 30 V42"/>
{e}
<circle class="accent" fill="currentColor" cx="107" cy="33" r="11"/>"""
    icons["releases"] = f"""{g}
  <path d="M26 26 H70 L120 76 L76 120 L26 70 Z"/>
  <circle class="accent" stroke="currentColor" cx="51" cy="51" r="8"/>
{e}"""
    icons["alerts"] = f"""{g}
  <path d="M72 20 L114 33 V68 C114 95 97 112 72 124 C47 112 30 95 30 68 V33 Z"/>
  <path class="accent" stroke="currentColor" stroke-width="12" d="M72 48 V78"/>
{e}
<circle class="accent" fill="currentColor" cx="72" cy="97" r="7"/>"""
    opacity = {0: 0.2, 1: 0.45, 2: 0.7}
    cells_main, cells_accent = [], []
    for r, row in enumerate(CONTRIB4):
        for c, level in enumerate(row):
            x, y = 16 + c * 30, 16 + r * 30
            if level == 3:
                cells_accent.append(f'<rect x="{x}" y="{y}" width="22" height="22" rx="6"/>')
            else:
                cells_main.append(
                    f'<rect x="{x}" y="{y}" width="22" height="22" rx="6" fill-opacity="{opacity[level]}"/>'
                )
    icons["contributions"] = (
        '<g fill="currentColor">'
        + "".join(cells_main)
        + "</g>\n"
        + '<g class="accent" fill="currentColor">'
        + "".join(cells_accent)
        + "</g>"
    )
    return icons


# ------------------------------------------------------------------------------------------------- filled
def filled():
    icons = {}
    icons[
        "plugin"
    ] = """<path d="M16 72 H34 L46 44 L60 100 L70 72 H78 M114 72 H128" fill="none" stroke="currentColor" stroke-width="12" stroke-linejoin="round"/>
<circle class="accent" fill="currentColor" cx="96" cy="72" r="19"/>"""
    disc = circle_path(72, 72, 56)
    check = poly(thick_polyline([(45, 73), (63, 91), (99, 55)], 16))
    icons["ci-pass"] = f'<path class="accent" fill="currentColor" fill-rule="evenodd" d="{disc} {check}"/>'
    cross = poly(x_polygon(72, 72, 30, 8))
    icons["ci-fail"] = f'<path class="accent" fill="currentColor" fill-rule="evenodd" d="{disc} {cross}"/>'
    icons["ci-running"] = """<circle cx="72" cy="72" r="50" fill="none" stroke="currentColor" stroke-width="12"/>
<path class="accent" fill="currentColor" d="M72 34 A38 38 0 0 1 72 110 Z"/>"""
    arrow = poly([(86, 20), (62, 42), (86, 64)])
    icons["prs"] = f"""<path d="M40 32 V112" fill="none" stroke="currentColor" stroke-width="14"/>
<g fill="currentColor"><circle cx="40" cy="30" r="15"/><circle cx="40" cy="114" r="15"/></g>
<g class="accent" fill="currentColor">
  <path d="M104 112 V66 Q104 42 80 42 H74" fill="none" stroke="currentColor" stroke-width="14"/>
  <circle cx="104" cy="114" r="15"/>
  <path d="{arrow}"/>
</g>"""
    icons["notifications"] = """<g fill="currentColor">
  <path d="M36 102 C47 94 49 86 49 74 V64 A23 23 0 0 1 95 64 V74 C95 86 97 94 108 102 Z"/>
  <path d="M60 109 A12 12 0 0 0 84 109 Z"/>
  <circle cx="72" cy="36" r="7"/>
</g>
<circle class="accent" fill="currentColor" cx="108" cy="32" r="13"/>"""
    tag = "M22 22 H70 L124 76 L76 124 L22 70 Z"
    icons["releases"] = (
        f'<path class="accent" fill="currentColor" fill-rule="evenodd" d="{tag} {circle_path(48, 48, 10)}"/>'
    )
    shield = "M72 16 L118 31 V68 C118 97 99 116 72 128 C45 116 26 97 26 68 V31 Z"
    bar = poly([(65, 44), (79, 44), (77, 82), (67, 82)])
    icons["alerts"] = (
        f'<path class="accent" fill="currentColor" fill-rule="evenodd" d="{shield} {bar} {circle_path(72, 99, 8)}"/>'
    )
    sizes = {0: 8, 1: 14, 2: 20, 3: 26}
    main, accent = [], []
    for r, row in enumerate(CONTRIB4):
        for c, level in enumerate(row):
            cx, cy = 27 + c * 30, 27 + r * 30
            s = sizes[level]
            rect = f'<rect x="{f(cx - s / 2)}" y="{f(cy - s / 2)}" width="{s}" height="{s}"/>'
            (accent if level == 3 else main).append(rect)
    icons["contributions"] = (
        '<g fill="currentColor">'
        + "".join(main)
        + "</g>\n"
        + '<g class="accent" fill="currentColor">'
        + "".join(accent)
        + "</g>"
    )
    return icons


# ------------------------------------------------------------------------------------------------- pixel
PIXEL = {
    "plugin": """
..........
..........
...#......
...#......
..#.#.....
..#.#.aaa.
##...#a.a#
.....#aaa.
..........
..........""",
    "ci-pass": """
...####...
.##....##.
.#......#.
#......a.#
#.....a..#
#.a..a...#
#..aa....#
.#......#.
.##....##.
...####...""",
    "ci-fail": """
...####...
.##....##.
.#......#.
#..a..a..#
#...aa...#
#...aa...#
#..a..a..#
.#......#.
.##....##.
...####...""",
    "ci-running": """
.....##...
.......##.
........#.
.........#
#...aa...#
#...aa...#
#........#
.#......#.
.##....##.
...####...""",
    "prs": """
.###..a...
.#.#.aaaa.
.###..a.a.
..#.....a.
..#.....a.
..#.....a.
..#.....a.
.###...aaa
.#.#...a.a
.###...aaa""",
    "notifications": """
....#...aa
...###..aa
..#...#...
..#...#...
..#...#...
.#.....#..
#.......#.
#########.
..........
...###....""",
    "releases": """
..........
...#######
..#......#
.#.......#
#...aa...#
#...aa...#
.#.......#
..#......#
...#######
..........""",
    "alerts": """
.########.
.#......#.
.#..aa..#.
.#..aa..#.
.#..aa..#.
.#......#.
..#.aa.#..
..#....#..
...#..#...
....##....""",
}
PIXEL_CONTRIB = ["#sa#a", "s#aas", "a#s#a", "#aas#", "s#a#a"]


def pixel_rects(grid: str, origin=12, unit=12):
    rows = [r for r in grid.strip("\n").split("\n")]
    out = {"#": [], "a": []}
    for r, row in enumerate(rows):
        c = 0
        while c < len(row):
            ch = row[c]
            if ch in out:
                start = c
                while c < len(row) and row[c] == ch:
                    c += 1
                out[ch].append(
                    f'<rect x="{origin + start * unit}" y="{origin + r * unit}" width="{(c - start) * unit}" height="{unit}"/>'
                )
            else:
                c += 1
    return out


def pixel():
    icons = {}
    for name, grid in PIXEL.items():
        rects = pixel_rects(grid)
        parts = []
        if rects["#"]:
            parts.append('<g fill="currentColor">' + "".join(rects["#"]) + "</g>")
        if rects["a"]:
            parts.append('<g class="accent" fill="currentColor">' + "".join(rects["a"]) + "</g>")
        icons[name] = "\n".join(parts)
    main, accent = [], []
    for r, row in enumerate(PIXEL_CONTRIB):
        for c, ch in enumerate(row):
            x, y = 18 + c * 24, 18 + r * 24
            if ch == "s":
                main.append(f'<rect x="{x + 3}" y="{y + 3}" width="6" height="6"/>')
            elif ch == "#":
                main.append(f'<rect x="{x}" y="{y}" width="12" height="12"/>')
            else:
                accent.append(f'<rect x="{x}" y="{y}" width="12" height="12"/>')
    icons["contributions"] = (
        '<g fill="currentColor">'
        + "".join(main)
        + '</g>\n<g class="accent" fill="currentColor">'
        + "".join(accent)
        + "</g>"
    )
    return icons


FAMILIES = {"outline": outline, "rounded": rounded, "filled": filled, "pixel": pixel}

for family, make in FAMILIES.items():
    icons = make()
    for key in ORDER:
        subject, _, state = key.partition("-")
        folder = OUT / subject
        folder.mkdir(parents=True, exist_ok=True)
        name = f"{family}-{key}.svg"
        (folder / name).write_text(svg(icons[key]))

print("\n".join(str(OUT / k.partition("-")[0] / f"{fam}-{k}.svg") for fam in FAMILIES for k in ORDER))
