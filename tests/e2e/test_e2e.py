"""End to end: the real plugin process (main.py) between a fake MiraBox Stream Dock (a WebSocket server in this test)
and the fake GitHub (a local HTTP server in this test). No real service is reached.

Every action appears and gets a PNG of its exact size; the CI key changes when the fake run fails; a knob turns; a
press records the page it opens; the property inspector gets the account and the repositories. Then the checks of the
constitution: only allow-listed requests reached the server, the token went only to the API, and it appears in no
message, log line or page. When the WebSocket closes, the plugin exits with code 0.
"""

from __future__ import annotations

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

from github_monitor.domain import gate
from tests.fakes.github_server import FakeGitHub, Reply, graphql_router

ROOT = Path(__file__).resolve().parents[2]
PREFIX = "com.unotakashi.githubmonitor."
SIZES = {"Keypad": (144, 144), "Knob": (176, 112)}
DATA_URL = "data:image/png;base64,"
TIMEOUT = 25.0
TOKEN = "github_pat_E2ECANARY0123456789"


def png_size(url: str) -> tuple[int, int]:
    assert url.startswith(DATA_URL), url[:40]
    data = base64.b64decode(url[len(DATA_URL) :])
    assert data[:8] == b"\x89PNG\r\n\x1a\n" and data[12:16] == b"IHDR"
    return struct.unpack(">II", data[16:24])


def repo(name, private=False):
    return {
        "full_name": f"me/{name}",
        "name": name,
        "owner": {"login": "me"},
        "private": private,
        "archived": False,
        "default_branch": "main",
        "pushed_at": "2026-12-20T00:00:00Z",
        "html_url": f"https://github.com/me/{name}",
    }


def runs(conclusion, status="completed"):
    return {
        "workflow_runs": [
            {
                "id": 7,
                "head_sha": "abc",
                "status": status,
                "conclusion": conclusion,
                "html_url": "https://github.com/me/a/actions/runs/7",
                "path": ".github/workflows/t.yml",
                "created_at": "2026-12-22T09:00:00Z",
                "updated_at": "2026-12-22T09:05:00Z",
            }
        ]
    }


def answers(query, variables):
    if "issueCount" in query:
        return Reply({"data": {k: {"issueCount": 4} for k in variables}})
    if "repositories(" in query:
        nodes = [
            {
                "nameWithOwner": "me/a",
                "isPrivate": False,
                "isArchived": False,
                "pullRequests": {"totalCount": 2},
                "issues": {"totalCount": 1},
                "vulnerabilityAlerts": {"totalCount": 0},
            }
        ]
        return Reply({"data": {"viewer": {"repositories": {"nodes": nodes, "pageInfo": {"hasNextPage": False}}}}})
    if "contributionCalendar" in query:
        days = [
            {
                "date": f"2026-12-{d:02d}",
                "contributionCount": d % 3,
                "contributionLevel": "FIRST_QUARTILE",
                "weekday": d % 7,
            }
            for d in range(1, 22)
        ]
        weeks = [{"contributionDays": days[i : i + 7]} for i in range(0, 21, 7)]
        return Reply({"data": {"viewer": {"contributionsCollection": {"contributionCalendar": {"weeks": weeks}}}}})
    if "vulnerabilityAlerts(states: OPEN, first:" in query:
        return Reply(
            {
                "data": {
                    f"r{i}": {
                        "vulnerabilityAlerts": {
                            "totalCount": 1,
                            "nodes": [{"securityVulnerability": {"severity": "HIGH"}}],
                        }
                    }
                    for i in range(len(variables) // 2)
                }
            }
        )
    if "isDraft" in query:
        node = {
            "number": 5,
            "title": "T",
            "url": "https://github.com/me/a/pull/5",
            "isDraft": False,
            "reviewDecision": "REVIEW_REQUIRED",
            "repository": {"nameWithOwner": "me/a", "isPrivate": False},
            "commits": {"nodes": []},
        }
        return Reply(
            {"data": {"search": {"nodes": [node, {**node, "number": 6, "url": "https://github.com/me/a/pull/6"}]}}}
        )
    return Reply({"data": None, "errors": [{"message": "unknown query"}]})


def fake_github() -> tuple[FakeGitHub, dict]:
    state = {"conclusion": None}
    gh = FakeGitHub()
    gh.route(
        "GET",
        "/user",
        Reply(
            {"login": "me"},
            headers={"x-ratelimit-limit": "5000", "x-ratelimit-remaining": "4000", "x-ratelimit-reset": "1900000000"},
        ),
    )
    gh.route("GET", "/user/repos", Reply([repo("a"), repo("b", private=True)]))
    gh.route("GET", "/repos/me/a/actions/workflows", Reply({"total_count": 1}))
    gh.route("GET", "/repos/me/b/actions/workflows", Reply({"total_count": 0}))
    gh.route(
        "GET",
        "/repos/me/a/actions/runs",
        lambda rec: Reply(runs(state["conclusion"], "completed" if state["conclusion"] else "in_progress")),
    )
    gh.route(
        "GET",
        "/repos/me/a/releases/latest",
        Reply(
            {"html_url": "https://github.com/me/a/releases/tag/v1", "assets": [{"name": "a.zip", "download_count": 12}]}
        ),
    )
    gh.route(
        "GET",
        "/rate_limit",
        Reply(
            {
                "resources": {
                    "core": {"limit": 5000, "remaining": 4000, "reset": 1900000000},
                    "graphql": {"limit": 5000, "remaining": 4900, "reset": 1},
                }
            }
        ),
    )
    gh.route("POST", "/graphql", graphql_router(answers))
    gh.route("GET", "/api/v2/status.json", Reply({"status": {"indicator": "minor", "description": "Minor"}}))
    gh.route("GET", "/api/v2/components.json", Reply({"components": [{"name": "Actions", "status": "partial_outage"}]}))
    return gh, state


class FakeStreamDock:
    def __init__(self) -> None:
        self.received: asyncio.Queue[dict] = asyncio.Queue()
        self.connected = asyncio.Event()
        self.ws: ServerConnection | None = None
        self.register: dict | None = None
        self.controllers: dict[str, str] = {}
        self.last_image: dict[str, str] = {}
        self.sizes: list[tuple[str, tuple[int, int]]] = []
        self.everything: list[str] = []

    async def handler(self, ws: ServerConnection) -> None:
        self.ws = ws
        self.register = json.loads(await ws.recv())
        self.connected.set()
        async for raw in ws:
            self.everything.append(raw)
            message = json.loads(raw)
            if message.get("event") == "setImage":
                context = message["context"]
                self.sizes.append((context, png_size(message["payload"]["image"])))
                self.last_image[context] = message["payload"]["image"]
            await self.received.put(message)

    async def send(self, event: str, context: str, payload: dict) -> None:
        kind = context.split("-")[0]
        message = {"event": event, "action": PREFIX + kind, "context": context, "device": "e2e", "payload": payload}
        await self.ws.send(json.dumps(message))

    async def expect(self, event: str, context: str, check=lambda payload: True, timeout: float = TIMEOUT) -> dict:
        async with asyncio.timeout(timeout):
            while True:
                message = await self.received.get()
                if message.get("event") == event and message.get("context") == context and check(message["payload"]):
                    return message["payload"]

    async def appear(self, context: str, controller: str, settings: dict) -> None:
        self.controllers[context] = controller
        await self.send(
            "willAppear",
            context,
            {"settings": settings, "controller": controller, "coordinates": {"column": 0, "row": 0}},
        )
        assert await self.expect("setTitle", context) == {"title": "", "target": 0}
        await self.expect("setImage", context)

    async def new_picture(self, context: str, before: str) -> str:
        payload = await self.expect("setImage", context, lambda p: p["image"] != before)
        assert png_size(payload["image"]) == SIZES[self.controllers[context]]
        return payload["image"]


CONTROLS = [
    ("ci-keypad", "Keypad", {"repo": "me/a"}),
    ("overview-keypad", "Keypad", {}),
    ("counts-keypad", "Keypad", {}),
    ("repos-knob", "Knob", {}),
    ("queue-knob", "Knob", {"theme": "neon"}),
    ("contributions-keypad", "Keypad", {"theme": "status"}),
    ("contributions-knob", "Knob", {}),
    ("alerts-keypad", "Keypad", {}),
    ("releases-keypad", "Keypad", {"repo": "me/a"}),
    ("status-keypad", "Keypad", {}),
    ("budget-keypad", "Keypad", {}),
]


async def steps(dock: FakeStreamDock, state: dict) -> None:
    for context, controller, settings in CONTROLS:
        await dock.appear(context, controller, settings)
    # the first reads arrive (a control that joins a poller with data already draws it on appear)
    await asyncio.sleep(3)
    # US1: the run fails; the key changes within the 10 s running interval
    state["conclusion"] = "failure"
    await dock.new_picture("ci-keypad", dock.last_image["ci-keypad"])
    await dock.send("keyUp", "ci-keypad", {"settings": {"repo": "me/a"}})
    # US5: the queue knob turns to the second pull request and opens it
    before = dock.last_image["queue-knob"]
    await dock.send("dialRotate", "queue-knob", {"ticks": 1, "settings": {"theme": "neon"}})
    await dock.new_picture("queue-knob", before)
    await dock.send("dialUp", "queue-knob", {})
    # the property inspector
    await dock.send("sendToPlugin", "ci-keypad", {"request": "account"})
    account = await dock.expect("sendToPropertyInspector", "ci-keypad", lambda p: "account" in p)
    assert account["account"]["connected"] and account["account"]["source"] == "environment"
    await dock.send("sendToPlugin", "ci-keypad", {"request": "repos"})
    listed = await dock.expect("sendToPropertyInspector", "ci-keypad", lambda p: "repos" in p)
    assert {r["id"] for r in listed["repos"]} == {"me/a", "me/b"}
    # a settings change: a new picture in another theme
    before = dock.last_image["ci-keypad"]
    await dock.send("didReceiveSettings", "ci-keypad", {"settings": {"repo": "me/a", "theme": "neon"}})
    await dock.new_picture("ci-keypad", before)
    for context, controller, _ in CONTROLS:
        await dock.send("willDisappear", context, {"settings": {}, "controller": controller})


async def run_plugin(tmp: Path) -> tuple[FakeStreamDock, int, str, list]:
    dock = FakeStreamDock()
    gh, state = fake_github()
    opened = tmp / "opened.txt"
    env = {
        **{k: v for k, v in os.environ.items() if not k.startswith("GITHUB_")},
        "GITHUB_MONITOR_API_URL": gh.url,
        "GITHUB_MONITOR_STATUS_URL": gh.url,
        "GITHUB_MONITOR_TOKEN": TOKEN,
        "GITHUB_MONITOR_CREDENTIALS_FILE": str(tmp / "no-credentials.env"),
        "GITHUB_MONITOR_LOG_DIR": str(tmp / "logs"),
        "GITHUB_MONITOR_OPEN_LOG": str(opened),
        "PYTHON_KEYRING_BACKEND": "keyring.backends.fail.Keyring",
    }
    info = json.dumps({"application": {"platform": "windows", "version": "3"}, "devices": []})
    with gh, tempfile.TemporaryFile() as output:
        async with serve(dock.handler, "127.0.0.1", 0) as server:
            port = server.sockets[0].getsockname()[1]
            command = [
                sys.executable,
                "main.py",
                "-port",
                str(port),
                "-pluginUUID",
                "e2e-uuid",
                "-registerEvent",
                "registerPlugin",
                "-info",
                info,
            ]
            proc = subprocess.Popen(command, cwd=ROOT, env=env, stdout=output, stderr=subprocess.STDOUT)
            try:
                async with asyncio.timeout(30):
                    await dock.connected.wait()
                await steps(dock, state)
                assert proc.poll() is None, "the plugin stopped during the test"
                await dock.ws.close()
                code = await asyncio.to_thread(proc.wait, 10)
            finally:
                if proc.poll() is None:
                    proc.kill()
                    proc.wait(timeout=10)
                output.seek(0)
                printed = output.read().decode("utf-8", "replace")
                if proc.returncode != 0:
                    print(printed[-4000:], file=sys.stderr)
        requests = gh.seen()
    log = "".join(p.read_text(encoding="utf-8") for p in (tmp / "logs").glob("*.log*"))
    pages = opened.read_text(encoding="utf-8").splitlines() if opened.exists() else []
    return dock, code, printed + log, requests, pages


def test_the_plugin_end_to_end(tmp_path):
    dock, code, logs, requests, pages = asyncio.run(run_plugin(tmp_path))
    assert dock.register == {"event": "registerPlugin", "uuid": "e2e-uuid"}
    assert code == 0
    contexts = {c: SIZES[ctrl] for c, ctrl, _ in CONTROLS}
    assert {context for context, _ in dock.sizes} == set(contexts)
    assert all(size == contexts[context] for context, size in dock.sizes)
    assert pages == ["https://github.com/me/a/actions/runs/7", "https://github.com/me/a/pull/6"]
    # constitution, principle I: only allow-listed requests; principle II: the token only to the API
    for rec in requests:
        destination = gate.STATUS if rec.path.startswith("/api/v2/") else gate.API
        body = rec.body.get("query") if isinstance(rec.body, dict) else None
        gate.check(rec.method, destination, rec.path, body)
        if destination == gate.API:
            assert rec.headers.get("authorization") == f"Bearer {TOKEN}"
        else:
            assert "authorization" not in rec.headers
    assert {r.path for r in requests} >= {"/user/repos", "/repos/me/a/actions/runs", "/graphql", "/api/v2/status.json"}
    assert TOKEN not in logs and all(TOKEN not in m for m in dock.everything)
    assert " - ERROR - " not in logs and "Traceback" not in logs, logs[-4000:]
    assert "plugin start" in logs and "plugin stopped" in logs
