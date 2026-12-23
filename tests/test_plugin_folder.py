"""The plugin folder: every image the manifest names exists at its size, the glyph masks exist, the actions match
the code, and the plugin says it is unofficial (FR-025)."""

import json
from pathlib import Path

from PIL import Image

from github_monitor.adapters.render.pictures import GLYPHS
from github_monitor.adapters.streamdock.actions import ACTIONS

ROOT = Path(__file__).resolve().parents[1]
PLUGIN = ROOT / "com.unotakashi.githubmonitor.sdPlugin"
MANIFEST = json.loads((PLUGIN / "manifest.json").read_text(encoding="utf-8"))


def size(rel: str) -> tuple[int, int]:
    with Image.open(PLUGIN / rel) as img:
        return img.size


def test_manifest_images_have_their_sizes():
    assert size(MANIFEST["Icon"]) == (144, 144) and size(MANIFEST["CategoryIcon"]) == (56, 56)
    for action in MANIFEST["Actions"]:
        assert size(action["Icon"]) == (72, 72)
        knob_only = action["Controllers"] == ["Knob"]
        for state in action["States"]:
            assert size(state["Image"]) == ((176, 112) if knob_only else (144, 144))


def test_glyph_masks_exist():
    for g in GLYPHS:
        assert size(f"static/img/glyph-{g}.png") == (144, 144)


def test_actions_match_the_code():
    suffixes = {a["UUID"].rsplit(".", 1)[1] for a in MANIFEST["Actions"]}
    assert suffixes == set(ACTIONS)
    assert all(a["UUID"].startswith("com.unotakashi.githubmonitor.") for a in MANIFEST["Actions"])
    assert all(not a["UserTitleEnabled"] for a in MANIFEST["Actions"])
    assert all((PLUGIN / a["PropertyInspectorPath"]).exists() for a in MANIFEST["Actions"])


def test_unofficial():
    assert "Unofficial" in MANIFEST["Description"] and "not affiliated with GitHub" in MANIFEST["Description"]
    assert MANIFEST["CodePathWin"] == "GitHubMonitor.exe" and MANIFEST["CodePathMac"] == "GitHubMonitor"
