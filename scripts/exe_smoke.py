"""Smoke test of the packaged plugin: the binary against a fake MiraBox Stream Dock, on the simulated GitHub.

    uv run python scripts/exe_smoke.py                      # dist/GitHubMonitor.exe (Windows) or dist/GitHubMonitor
    uv run python scripts/exe_smoke.py -- python main.py    # any command (the tests use the source)

For each scenario (normal, setup) it starts the plugin with GITHUB_MONITOR_SIMULATOR set, a temporary log folder,
no credentials file and keyring's fail-only backend (so no real credential store is touched), places a key and a
knob, checks the registration, that pictures of the exact sizes arrive, that a key press opens a page (recorded to
a file, no browser), that the plugin exits with code 0 when the connection closes, and that its log has no error.
Exits 1 with the reason on any failure. Never reaches GitHub or a real Stream Dock.
"""

from __future__ import annotations

import argparse
import asyncio
import base64
import json
import os
import struct
import subprocess
import sys
import tempfile
from pathlib import Path

from websockets.asyncio.server import ServerConnection, serve

ROOT = Path(__file__).resolve().parents[1]
PREFIX = "com.unotakashi.githubmonitor."
SIZES = {"Keypad": (144, 144), "Knob": (176, 112)}
TIMEOUT = 30.0
CONTROLS = (("ci", "Keypad", {"repo": "octo-dev/my-plugin"}), ("repos", "Knob", {}), ("status", "Keypad", {}))


class SmokeFailure(Exception):
    pass


def default_binary() -> list[str]:
    name = "GitHubMonitor.exe" if sys.platform == "win32" else "GitHubMonitor"
    return [str(ROOT / "dist" / name)]


def png_size(url: str) -> tuple[int, int]:
    prefix = "data:image/png;base64,"
    if not url.startswith(prefix):
        raise SmokeFailure(f"not a PNG data URL: {url[:40]}")
    data = base64.b64decode(url[len(prefix) :])
    return struct.unpack(">II", data[16:24])


async def scenario(command: list[str], name: str, tmp: Path) -> list[str]:
    """Run one scenario; returns what it saw (for the report)."""
    messages: asyncio.Queue[dict] = asyncio.Queue()
    connected = asyncio.Event()
    state: dict = {}

    async def handler(ws: ServerConnection) -> None:
        state["ws"] = ws
        state["register"] = json.loads(await ws.recv())
        connected.set()
        async for raw in ws:
            await messages.put(json.loads(raw))

    async def expect(event: str, context: str) -> dict:
        async with asyncio.timeout(TIMEOUT):
            while True:
                m = await messages.get()
                if m.get("event") == event and m.get("context") == context:
                    return m["payload"]

    opened = tmp / f"opened-{name}.txt"
    logs = tmp / f"logs-{name}"
    env = {
        **{k: v for k, v in os.environ.items() if not k.startswith("GITHUB_")},
        "GITHUB_MONITOR_SIMULATOR": name,
        "GITHUB_MONITOR_LOG_DIR": str(logs),
        "GITHUB_MONITOR_OPEN_LOG": str(opened),
        "GITHUB_MONITOR_CREDENTIALS_FILE": str(tmp / "none.env"),
        "PYTHON_KEYRING_BACKEND": "keyring.backends.fail.Keyring",
    }
    seen = []
    async with serve(handler, "127.0.0.1", 0) as server:
        port = server.sockets[0].getsockname()[1]
        args = ["-port", str(port), "-pluginUUID", "smoke", "-registerEvent", "registerPlugin", "-info", "{}"]
        proc = subprocess.Popen([*command, *args], cwd=ROOT, env=env, stdout=subprocess.DEVNULL,
                                stderr=subprocess.DEVNULL)  # fmt: skip
        try:
            async with asyncio.timeout(TIMEOUT):
                await connected.wait()
            if state["register"] != {"event": "registerPlugin", "uuid": "smoke"}:
                raise SmokeFailure(f"{name}: unexpected registration {state['register']}")
            for kind, controller, settings in CONTROLS:
                context = f"{kind}-{controller}"
                payload = {"controller": controller, "settings": settings}
                message = {"event": "willAppear", "action": PREFIX + kind, "context": context, "payload": payload}
                await state["ws"].send(json.dumps(message))
                image = await expect("setImage", context)
                size = png_size(image["image"])
                if size != SIZES[controller]:
                    raise SmokeFailure(f"{name}: {context} sent {size}, expected {SIZES[controller]}")
                seen.append(f"{name}: {context} {size[0]}x{size[1]}")
            await asyncio.sleep(2)  # the first reads
            press = {"event": "keyUp", "action": PREFIX + "status", "context": "status-Keypad", "payload": {}}
            await state["ws"].send(json.dumps(press))
            async with asyncio.timeout(TIMEOUT):
                while not opened.exists():
                    await asyncio.sleep(0.1)
            await state["ws"].close()
            code = await asyncio.to_thread(proc.wait, TIMEOUT)
        finally:
            if proc.poll() is None:
                proc.kill()
                proc.wait(timeout=10)
    if code != 0:
        raise SmokeFailure(f"{name}: the plugin exited with {code}")
    log = "".join(p.read_text(encoding="utf-8", errors="replace") for p in logs.glob("plugin.log*"))
    if " - ERROR - " in log or "Traceback" in log:
        raise SmokeFailure(f"{name}: errors in the log:\n{log[-3000:]}")
    if "plugin start" not in log or "plugin stopped" not in log:
        raise SmokeFailure(f"{name}: the log is incomplete:\n{log[-3000:]}")
    seen.append(f"{name}: opened {opened.read_text(encoding='utf-8').strip()}")
    return seen


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("command", nargs="*", help="the plugin command (default: the built binary in dist/)")
    args = parser.parse_args(argv)
    command = args.command or default_binary()
    if not args.command and not Path(command[0]).is_file():
        print(f"{command[0]} not found: build it first (uv run pyinstaller --noconfirm main.spec)", file=sys.stderr)
        return 1
    try:
        with tempfile.TemporaryDirectory() as tmp:
            for name in ("normal", "setup"):
                for line in asyncio.run(scenario(command, name, Path(tmp))):
                    print(line)
    except (SmokeFailure, TimeoutError) as e:
        print(f"smoke test failed: {e or 'timed out'}", file=sys.stderr)
        return 1
    print("smoke test passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
