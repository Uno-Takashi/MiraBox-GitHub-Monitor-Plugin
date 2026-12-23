"""Render the README's pictures (docs/images) from the simulated GitHub, exactly as the plugin draws them.

    uv run python scripts/screenshots.py            # write docs/images/*.png
    uv run python scripts/screenshots.py --check    # exit 1 when docs/images is not what the code draws now

Everything runs in this process: the simulated GitHub (invented data, no network), the shared pollers with a fixed
clock (so ages and expiry days do not change from run to run), the real actions, presenter and renderer. CI
regenerates the pictures and fails when they differ from the committed ones.
"""

from __future__ import annotations

import argparse
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from PIL import Image  # noqa: E402

from github_monitor.adapters.credentials.stores import MemoryStore  # noqa: E402
from github_monitor.adapters.render import draw  # noqa: E402
from github_monitor.adapters.simulator.github import SimulatedGitHub  # noqa: E402
from github_monitor.adapters.streamdock.actions import action_factory  # noqa: E402
from github_monitor.adapters.streamdock.services import Services  # noqa: E402
from github_monitor.adapters.system.browser import RecordingBrowser  # noqa: E402
from github_monitor.application.feeds import Feeds  # noqa: E402
from github_monitor.application.monitor import PollerRegistry  # noqa: E402
from github_monitor.application.ports import NullLog  # noqa: E402

OUT = ROOT / "docs" / "images"
FIXED = 1_798_800_000.0  # 2027-01-01 (UTC): a fixed "now" for the simulator and the pictures
GAP = 8
BACKGROUND = (32, 33, 36)
THEMES = ("mono", "neon", "status")
SIM = "octo-dev"

KEYS = [
    ("ci", {"repo": f"{SIM}/my-plugin"}),
    ("ci", {"repo": f"{SIM}/web-app"}),  # private: shown as "private"
    ("ci", {"repo": f"{SIM}/cli-tool"}),
    ("overview", {}),
    ("counts", {}),
    ("contributions", {}),
    ("alerts", {}),
    ("releases", {"repo": f"{SIM}/my-plugin", "pattern": "*.zip"}),
    ("status", {}),
    ("budget", {}),
]
KNOBS = [("repos", {}, 0), ("repos", {}, 1), ("queue", {}, 0), ("queue", {}, 2), ("contributions", {}, 0),
         ("contributions", {}, 8)]  # fmt: skip


class FixedClock:
    def time(self) -> float:
        return FIXED

    def monotonic(self) -> float:
        return 1000.0


class _NoSocket:
    ws = None  # actions send nothing: only their pictures are taken


def services(scenario: str) -> Services:
    github = SimulatedGitHub(scenario, clock=lambda: FIXED)
    store = MemoryStore(None if scenario == "setup" else "simulated")
    clock = FixedClock()
    registry = PollerRegistry(clock, lambda job: job(), NullLog())
    feeds = Feeds(github, github, registry, clock, lambda: store.load()[0] is not None)
    return Services(feeds, registry, github, store, RecordingBrowser(), clock, lambda job: job(), NullLog())


def picture(svc: Services, kind: str, settings: dict, controller: str, position: int = 0, theme: str = "mono"):
    create = action_factory(svc)
    action = create(f"com.unotakashi.githubmonitor.{kind}", f"{kind}-{controller}-{position}",
                    {**settings, "theme": theme}, _NoSocket())  # fmt: skip
    action.controller = controller
    action.on_appeared()
    svc.feeds.repositories() if svc.store.load()[0] and svc.github.scenario == "normal" else None
    svc.registry.tick()
    action.position = position
    image = draw(action.picture())
    action.on_will_disappear()
    return image


def sheet(images: list[Image.Image], columns: int) -> Image.Image:
    w, h = images[0].size
    rows = (len(images) + columns - 1) // columns
    out = Image.new("RGB", (columns * w + (columns + 1) * GAP, rows * h + (rows + 1) * GAP), BACKGROUND)
    for i, img in enumerate(images):
        out.paste(img, (GAP + (i % columns) * (w + GAP), GAP + (i // columns) * (h + GAP)))
    return out


def render() -> dict[str, Image.Image]:
    found: dict[str, Image.Image] = {}
    for theme in THEMES:
        svc = services("normal")
        found[f"keys-{theme}.png"] = sheet([picture(svc, k, s, "Keypad", theme=theme) for k, s in KEYS], 5)
        found[f"knobs-{theme}.png"] = sheet([picture(svc, k, s, "Knob", p, theme) for k, s, p in KNOBS], 2)
    states = []
    for scenario in ("setup", "token", "offline"):
        svc = services(scenario)
        states.append(picture(svc, "ci", {"repo": f"{SIM}/my-plugin"}, "Keypad"))
        states.append(picture(svc, "counts", {}, "Keypad"))
    found["key-states.png"] = sheet(states, 6)
    knob_states = [picture(services(s), "repos", {}, "Knob") for s in ("setup", "token", "offline")]
    found["knob-states.png"] = sheet(knob_states, 3)
    return found


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--check", action="store_true", help="compare with docs/images instead of writing")
    parser.add_argument("--out", type=Path, default=OUT)
    args = parser.parse_args(argv)
    images = render()
    if args.check:
        stale = []
        with tempfile.TemporaryDirectory() as tmp:
            for name, img in images.items():
                img.save(Path(tmp) / name, optimize=False)
                current = args.out / name
                if not current.is_file() or current.read_bytes() != (Path(tmp) / name).read_bytes():
                    stale.append(name)
        if stale:
            print(f"out of date in {args.out}: {', '.join(stale)} (run scripts/screenshots.py)", file=sys.stderr)
            return 1
        print("docs/images is up to date")
        return 0
    args.out.mkdir(parents=True, exist_ok=True)
    for name, img in images.items():
        img.save(args.out / name, optimize=False)
        print(f"wrote {args.out / name} {img.size[0]}x{img.size[1]}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
