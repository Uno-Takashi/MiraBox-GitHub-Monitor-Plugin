"""The pictures, drawn to match the designs the user chose (specs/001-github-monitor/design.md, "Final"):

- key face, 144 x 144: layout B "value first" (a small symbol top left, a short problem tag top right, the value in
  large type, a caption);
- knob segment, 176 x 112: layout A for the repository browser (`RepoBar`), C for the pull request queue
  (`QueueBar`), D for the contribution heatmap (`HeatmapBar`).

Themes: "mono" (white on black, the default, like MiraBox Stream Dock's own knobs), "neon" (from colour round 2
column 6: blue and violet with a soft glow; the value follows the state's colour) and "status" (white values, state
colours on the symbols). Stale values use the faded colour, the "off" grey (#5a5a5a) of the design.

Symbols are the exported glyph masks (`static/img/glyph-*.png`), tinted with the state's colour. Drawn at 4x and
scaled down, with Pillow's built-in font, so no system font is needed (ASCII text only). The input is a plain view
model: strings and numbers, no domain objects.
"""

from __future__ import annotations

import base64
import io
import os
import sys
import threading
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

S = 4  # supersampling
KEY_SIZE = (144, 144)
KNOB_SIZE = (176, 112)
THEMES = ("mono", "neon", "status")
DEFAULT_THEME = "mono"
GLYPHS = ("ci-pass", "ci-fail", "ci-running", "ci-none", "prs", "contributions", "alerts", "releases", "plugin", "key")
GLYPH_DIR_ENV = "GITHUB_MONITOR_IMAGES"

Colour = tuple[int, int, int]


def _hex(value: str) -> Colour:
    return int(value[1:3], 16), int(value[3:5], 16), int(value[5:7], 16)


@dataclass(frozen=True)
class Theme:
    name: str
    bg: Colour
    fg: Colour
    dim: Colour  # secondary text
    track: Colour  # empty bars
    value: Colour  # the value when no state colour applies
    faded: Colour  # stale values and symbols
    tones: dict[str, Colour]  # symbol and note colours per state tone
    values: dict[str, Colour]  # value colours per state tone
    heat: tuple[Colour, ...]  # heatmap levels 0 to 4
    glow: bool = False


def _theme(name, dim, track, value, faded, tones, values_follow, heat, glow=False) -> Theme:
    tones = {k: _hex(v) for k, v in tones.items()}
    white = _hex("#ffffff")
    values = {k: (c if values_follow else white) for k, c in tones.items()}
    values["faded"] = values["offline"] = _hex(faded)
    return Theme(name, _hex("#000000"), white, _hex(dim), _hex(track), _hex(value), _hex(faded), tones, values,
                 tuple(_hex(h) for h in heat), glow)  # fmt: skip


_MONO = {"pass": "#ffffff", "fail": "#ffffff", "running": "#ffffff", "count": "#ffffff", "warn": "#ffffff",
         "fg": "#ffffff", "offline": "#6e6e6e", "faded": "#5a5a5a"}  # fmt: skip
THEMES_BY_NAME: dict[str, Theme] = {
    "mono": _theme("mono", "#8c8c8c", "#3c3c3c", "#ffffff", "#5a5a5a", _MONO, False,
                   ("#1c1c1c", "#4a4a4a", "#7c7c7c", "#b4b4b4", "#ffffff")),
    "neon": _theme("neon", "#8c9bb5", "#1e2a44", "#60a5fa", "#4b5262",
                   {"pass": "#4ade80", "fail": "#f43f5e", "running": "#facc15", "count": "#60a5fa", "warn": "#facc15",
                    "fg": "#60a5fa", "offline": "#6e6e6e", "faded": "#4b5262"}, True,
                   ("#111522", "#1e3a8a", "#3b5bdb", "#60a5fa", "#a78bfa"), glow=True),
    "status": _theme("status", "#8c8c8c", "#3c3c3c", "#ffffff", "#5a5a5a",
                     {"pass": "#34d399", "fail": "#ef4444", "running": "#f5a623", "count": "#60a5fa",
                      "warn": "#f5a623", "fg": "#ffffff", "offline": "#6e6e6e", "faded": "#5a5a5a"}, False,
                     ("#1a2420", "#0f4d2e", "#15803d", "#22c55e", "#86efac")),
}  # fmt: skip


def theme(name: str) -> Theme:
    return THEMES_BY_NAME.get(name, THEMES_BY_NAME[DEFAULT_THEME])


# --- view models ---------------------------------------------------------------------------------------------
@dataclass(frozen=True)
class KeyFace:
    glyph: str
    tone: str  # the symbol's (and a stale tag's) colour: pass, fail, running, count, warn, offline, faded, fg
    big: str  # the value in large type
    caption: str = ""
    tag: str = ""  # top right: LIMIT, OFF, TOKEN, SET UP, "9d"
    stale: bool = False  # the last value, faded
    expiring: bool = False  # the token expires soon: a dot top right
    theme: str = DEFAULT_THEME
    value_tone: str | None = None  # the value's colour (themes that colour values); None: the theme's value colour


@dataclass(frozen=True)
class RepoBar:  # layout A
    label: str
    position: str
    glyph: str
    tone: str
    value: str
    note: str
    prs: str
    issues: str
    alerts: str
    age: str
    stale: bool = False
    expiring: bool = False
    theme: str = DEFAULT_THEME
    value_tone: str | None = None


@dataclass(frozen=True)
class QueueBar:  # layout C
    number: str
    position: str
    line2: str
    glyph: str
    tone: str
    checks: str
    review: str
    draft: bool = False
    thumb: float = 0.0  # 0..1: where the shown item is in the list
    stale: bool = False
    expiring: bool = False
    theme: str = DEFAULT_THEME
    value_tone: str | None = None


@dataclass(frozen=True)
class HeatmapBar:  # layout D
    streak: str
    today: str
    today_tone: str
    levels: list[list[int | None]] | None = field(default=None, hash=False, compare=True)  # 16 x 7, or None
    value: str = ""
    note: str = ""
    stale: bool = False
    expiring: bool = False
    theme: str = DEFAULT_THEME


# --- drawing helpers -----------------------------------------------------------------------------------------
@lru_cache(maxsize=64)
def _font(size: float) -> ImageFont.FreeTypeFont:
    return ImageFont.load_default(size=size * S)


def _width(text: str, size: float) -> float:
    return _font(size).getlength(text) / S


def fit_text(text: str, size: float, max_width: float) -> str:
    """The text, cut with ".." so that it fits `max_width` pixels at `size`."""
    if _width(text, size) <= max_width:
        return text
    while text and _width(text + "..", size) > max_width:
        text = text[:-1]
    return text + ".." if text else ""


def _fit_size(text: str, size: float, smallest: float, max_width: float) -> float:
    while size > smallest and _width(text, size) > max_width:
        size -= 1
    return size


def default_glyph_dir() -> Path:
    if os.environ.get(GLYPH_DIR_ENV):
        return Path(os.environ[GLYPH_DIR_ENV])
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent / "static" / "img"
    return Path(__file__).resolve().parents[4] / "com.unotakashi.githubmonitor.sdPlugin" / "static" / "img"


class GlyphCache:
    """Glyph masks by name and size, cached on the file's path and modification time (a path-only cache kept old
    pictures until a restart on the device)."""

    def __init__(self, folder: Path | None = None):
        self._folder = Path(folder) if folder else None
        self._lock = threading.Lock()
        self._cache: dict[tuple[str, int], tuple[float, Image.Image]] = {}

    def mask(self, name: str, size: int) -> Image.Image | None:
        path = (self._folder or default_glyph_dir()) / f"glyph-{name}.png"
        try:
            mtime = path.stat().st_mtime
        except OSError:
            return None
        with self._lock:
            hit = self._cache.get((name, size))
            if hit and hit[0] == mtime:
                return hit[1]
        with Image.open(path) as img:
            mask = img.convert("RGBA").getchannel("A").resize((size, size), Image.LANCZOS)
        with self._lock:
            self._cache[(name, size)] = (mtime, mask)
        return mask


GLYPH_CACHE = GlyphCache()


class _Canvas:
    def __init__(self, size: tuple[int, int], t: Theme):
        self.t = t
        self.size = size
        self.img = Image.new("RGB", (size[0] * S, size[1] * S), t.bg)
        self.draw = ImageDraw.Draw(self.img)

    def text(self, xy, text, size, colour, anchor="ls", glow=False) -> None:
        if not text:
            return
        x, y = xy[0] * S, xy[1] * S
        if glow and self.t.glow:
            mask = Image.new("L", self.img.size, 0)
            ImageDraw.Draw(mask).text((x, y), text, font=_font(size), fill=255, anchor=anchor)
            self._glow(mask, colour)
        self.draw.text((x, y), text, font=_font(size), fill=colour, anchor=anchor)

    def glyph(self, name: str, x: float, y: float, px: float, colour: Colour) -> None:
        mask = GLYPH_CACHE.mask(name, round(px * S))
        if mask is None:
            return
        pos = (round(x * S), round(y * S))
        if self.t.glow:
            full = Image.new("L", self.img.size, 0)
            full.paste(mask, pos)
            self._glow(full, colour)
        self.img.paste(colour, (*pos, pos[0] + mask.width, pos[1] + mask.height), mask)

    def _glow(self, mask: Image.Image, colour: Colour) -> None:
        halo = mask.filter(ImageFilter.GaussianBlur(2.2 * S)).point(lambda v: v * 7 // 10)
        self.img.paste(colour, (0, 0, *self.img.size), halo)

    def rect(self, box, colour, radius=0.0, outline=None, width=1.0) -> None:
        x0, y0, x1, y1 = (v * S for v in box)
        self.draw.rounded_rectangle((x0, y0, x1, y1), radius * S, fill=colour, outline=outline, width=round(width * S))

    def dot(self, cx, cy, r, colour) -> None:
        self.draw.ellipse(((cx - r) * S, (cy - r) * S, (cx + r) * S, (cy + r) * S), fill=colour)

    def done(self) -> Image.Image:
        return self.img.resize(self.size, Image.LANCZOS)


def _colours(t: Theme, tone: str, stale: bool, value_tone: str | None) -> tuple[Colour, Colour, Colour]:
    """(symbol, value, note) colours."""
    symbol = t.faded if stale else t.tones.get(tone, t.fg)
    value = t.faded if stale else (t.values.get(value_tone, t.value) if value_tone else t.value)
    note = t.tones.get(tone, t.dim) if stale else t.dim
    return symbol, value, note


# --- pictures ------------------------------------------------------------------------------------------------
def draw_key(face: KeyFace) -> Image.Image:
    t = theme(face.theme)
    c = _Canvas(KEY_SIZE, t)
    symbol, value, note = _colours(t, face.tone, face.stale, face.value_tone)
    c.glyph(face.glyph, 10, 10, 34.5, symbol)
    tag_colour = t.tones.get(face.tone, t.dim) if (face.stale or face.tag.isupper()) else t.dim
    c.text((134, 32), fit_text(face.tag, 13, 84), 13, tag_colour, "rs")
    size = _fit_size(face.big, 40, 20, 132)
    c.text((72, 92), fit_text(face.big, size, 132), size, value, "ms", glow=True)
    c.text((72, 126), fit_text(face.caption, 13, 132), 13, note if face.stale else t.dim, "ms")
    if face.expiring:
        c.dot(134, 10, 4, t.tones["warn"])
    return c.done()


def draw_repo_bar(bar: RepoBar) -> Image.Image:
    t = theme(bar.theme)
    c = _Canvas(KNOB_SIZE, t)
    symbol, value, note = _colours(t, bar.tone, bar.stale, bar.value_tone)
    pos_w = _width(bar.position, 13)
    c.text((12, 24), fit_text(bar.label, 15, 148 - pos_w), 15, t.fg)
    c.text((164, 24), bar.position, 13, t.dim, "rs")
    if bar.expiring:
        c.dot(168, 8, 3.5, t.tones["warn"])
    c.glyph(bar.glyph, 10, 34, 46, symbol)
    size = _fit_size(bar.value, 24, 18, 106)
    c.text((64, 62), fit_text(bar.value, size, 106), size, value, glow=True)
    c.text((64, 80), fit_text(bar.note, 12, 106), 12, note)
    c.text((12, 102), fit_text(f"PR {bar.prs}", 13, 40), 13, t.fg)
    c.text((54, 102), fit_text(f"IS {bar.issues}", 13, 40), 13, t.fg)
    c.text((96, 102), fit_text(f"AL {bar.alerts}", 13, 40), 13, t.fg)
    c.text((164, 102), bar.age, 12, t.dim, "rs")
    return c.done()


def draw_queue_bar(bar: QueueBar) -> Image.Image:
    t = theme(bar.theme)
    c = _Canvas(KNOB_SIZE, t)
    symbol, value, note = _colours(t, bar.tone, bar.stale, bar.value_tone)
    c.text((12, 27), fit_text(bar.number, 22, 68), 22, t.fg)
    c.text((164, 24), bar.position, 13, t.dim, "rs")
    if bar.draft:
        c.rect((82, 11, 124, 29), t.bg, 4, outline=t.dim, width=1.5)
        c.text((103, 24), "DRAFT", 12, t.dim, "ms")
    if bar.expiring:
        c.dot(168, 8, 3.5, t.tones["warn"])
    c.text((12, 45), fit_text(bar.line2, 13, 152), 13, t.dim)
    c.glyph(bar.glyph, 10, 53, 30, symbol)
    c.text((48, 69), fit_text(bar.checks, 15, 116), 15, value, glow=True)
    c.text((48, 87), fit_text(bar.review, 13, 116), 13, note)
    c.rect((12, 100, 164, 104), t.track, 2)
    x = 12 + (152 - 24) * min(1.0, max(0.0, bar.thumb))
    c.rect((x, 100, x + 24, 104), t.fg, 2)
    return c.done()


def _blend(a: Colour, b: Colour, share: float) -> Colour:
    return tuple(round(x * share + y * (1 - share)) for x, y in zip(a, b, strict=True))  # type: ignore[return-value]


def draw_heatmap_bar(bar: HeatmapBar) -> Image.Image:
    t = theme(bar.theme)
    c = _Canvas(KNOB_SIZE, t)
    c.text((12, 22), fit_text(bar.streak, 15, 100), 15, t.fg)
    c.text((164, 22), fit_text(bar.today, 13, 70), 13, t.tones.get(bar.today_tone, t.dim), "rs")
    if bar.expiring:
        c.dot(168, 8, 3.5, t.tones["warn"])
    if bar.levels is None:
        c.text((12, 70), fit_text(bar.value, 24, 152), 24, t.faded)
        c.text((12, 90), fit_text(bar.note, 12, 152), 12, t.tones.get(bar.today_tone, t.dim))
        return c.done()
    share = 0.35 if bar.stale else 1.0
    for w, column in enumerate(bar.levels[-16:]):
        for d, level in enumerate(column[:7]):
            if level is None:
                continue
            colour = _blend(t.heat[max(0, min(4, level))], t.bg, share)
            x, y = 9 + w * 10, 32 + d * 10
            c.rect((x, y, x + 8, y + 8), colour, 1.5)
    return c.done()


def draw(picture) -> Image.Image:
    if isinstance(picture, KeyFace):
        return draw_key(picture)
    if isinstance(picture, RepoBar):
        return draw_repo_bar(picture)
    if isinstance(picture, QueueBar):
        return draw_queue_bar(picture)
    if isinstance(picture, HeatmapBar):
        return draw_heatmap_bar(picture)
    raise TypeError(f"not a picture: {type(picture).__name__}")


def data_url(img: Image.Image) -> str:
    buf = io.BytesIO()
    img.save(buf, format="PNG", optimize=False)
    return "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode("ascii")
