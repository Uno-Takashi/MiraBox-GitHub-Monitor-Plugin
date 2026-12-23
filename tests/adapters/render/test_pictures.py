"""The pictures: sizes, every theme and state, deterministic bytes, long text, glyph tinting, the neon glow."""

import base64
import io

import pytest
from PIL import Image

from github_monitor.adapters.render import pictures as p
from github_monitor.adapters.render.pictures import HeatmapBar, KeyFace, QueueBar, RepoBar

TONES = ("pass", "fail", "running", "count", "warn", "offline", "faded", "fg")


def faces():
    for theme in p.THEMES:
        for tone in TONES:
            for stale in (False, True):
                yield KeyFace("ci-pass", tone, "PASS", "my-plugin", "LIMIT" if stale else "", stale, stale, theme, tone)


@pytest.mark.parametrize("face", list(faces()), ids=lambda f: f"{f.theme}-{f.tone}-{f.stale}")
def test_key_faces(face):
    img = p.draw_key(face)
    assert img.size == p.KEY_SIZE and img.mode == "RGB"


def test_every_glyph_loads_and_unknown_ones_are_skipped():
    for g in p.GLYPHS:
        assert p.draw_key(KeyFace(g, "pass", "1", theme="status")).size == p.KEY_SIZE
    assert p.draw_key(KeyFace("nope", "pass", "1")).size == p.KEY_SIZE


def bars():
    for theme in p.THEMES:
        yield RepoBar(
            "my-plugin",
            "3/12",
            "ci-fail",
            "fail",
            "failing",
            "main test.yml",
            "3",
            "1",
            "!",
            "5m",
            False,
            True,
            theme,
            "fail",
        )
        yield RepoBar(
            "my-plugin",
            "3/12",
            "ci-pass",
            "warn",
            "passing",
            "RATE LIMIT 14:05",
            "3",
            "1",
            "!",
            "12m",
            True,
            False,
            theme,
        )
        yield QueueBar(
            "#128",
            "2/7",
            "my-plugin",
            "ci-running",
            "running",
            "checks running",
            "no review yet",
            True,
            0.5,
            False,
            True,
            theme,
            "running",
        )
        yield QueueBar(
            "0", "", "awaiting my review", "prs", "faded", "queue empty", "", False, 0.0, False, False, theme, "faded"
        )
        yield HeatmapBar("streak 12d", "today 3", "pass", [[i % 5 for i in range(7)] for _ in range(16)], theme=theme)
        yield HeatmapBar(
            "streak 12d",
            "OFFLINE",
            "offline",
            [[None] * 7] * 15 + [[1, 2, None, None, None, None, None]],
            stale=True,
            theme=theme,
        )
        yield HeatmapBar("Contributions", "", "warn", None, "SET UP", "add a token", theme=theme)


@pytest.mark.parametrize("bar", list(bars()), ids=lambda b: f"{type(b).__name__}-{b.theme}")
def test_knob_bars(bar):
    assert p.draw(bar).size == p.KNOB_SIZE


def test_draw_dispatch():
    assert p.draw(KeyFace("ci-pass", "pass", "1")).size == p.KEY_SIZE
    with pytest.raises(TypeError):
        p.draw("nope")


def test_deterministic_and_data_url():
    face = KeyFace("prs", "count", "7", "to review", theme="neon", value_tone="count")
    a, b = p.data_url(p.draw_key(face)), p.data_url(p.draw_key(face))
    assert a == b and a.startswith("data:image/png;base64,")
    img = Image.open(io.BytesIO(base64.b64decode(a.split(",", 1)[1])))
    assert img.size == p.KEY_SIZE


def test_long_text_fits():
    face = KeyFace(
        "ci-pass", "pass", "a-very-long-value-that-cannot-fit", "an-even-longer-caption-than-that-one", "TOOLONGTAG"
    )
    img = p.draw_key(face)
    assert img.size == p.KEY_SIZE
    bar = RepoBar("x" * 60, "12/120", "ci-pass", "pass", "y" * 40, "z" * 60, "999+", "999+", "999+", "30d")
    assert p.draw(bar).size == p.KNOB_SIZE
    assert p.fit_text("abcdefghijklmnopqrstuvwxyz" * 3, 15, 100).endswith("..")
    assert p.fit_text("short", 15, 100) == "short"
    assert p.fit_text("", 15, 100) == ""


def colours(img):
    return set(img.get_flattened_data())


def test_glyphs_take_the_state_colour():
    status = p.draw_key(KeyFace("ci-pass", "pass", "", theme="status"))
    assert (0x34, 0xD3, 0x99) in colours(status)
    mono = p.draw_key(KeyFace("ci-pass", "pass", "", theme="mono"))
    assert all(r == g == b for r, g, b in colours(mono))  # white on black only


def test_neon_glows_and_values_follow_the_state():
    plain = p.draw_key(KeyFace("ci-fail", "fail", "FAIL", theme="status", value_tone="fail"))
    neon = p.draw_key(KeyFace("ci-fail", "fail", "FAIL", theme="neon", value_tone="fail"))
    lit = lambda img: sum(1 for px in img.get_flattened_data() if px != (0, 0, 0))  # noqa: E731
    assert lit(neon) > lit(plain)
    assert p.THEMES_BY_NAME["neon"].values["fail"] == p.THEMES_BY_NAME["neon"].tones["fail"]
    assert p.THEMES_BY_NAME["status"].values["fail"] == (255, 255, 255)


def test_unknown_theme_is_mono():
    assert p.theme("nope") is p.THEMES_BY_NAME["mono"]


def test_glyph_cache_follows_the_file(tmp_path):
    folder = tmp_path
    Image.new("RGBA", (144, 144), (255, 255, 255, 255)).save(folder / "glyph-x.png")
    cache = p.GlyphCache(folder)
    first = cache.mask("x", 40)
    assert first.size == (40, 40) and cache.mask("x", 40) is first
    import os
    import time

    Image.new("RGBA", (144, 144), (0, 0, 0, 0)).save(folder / "glyph-x.png")
    st = os.stat(folder / "glyph-x.png")
    os.utime(folder / "glyph-x.png", (st.st_atime, st.st_mtime + 5))
    time.sleep(0)
    assert cache.mask("x", 40) is not first
    assert cache.mask("missing", 40) is None
