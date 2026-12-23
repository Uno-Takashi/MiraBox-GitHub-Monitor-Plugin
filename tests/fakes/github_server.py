"""A local fake of api.github.com and www.githubstatus.com for tests: never the real services.

Routes map (method, path) to a `Reply` (status, JSON body, headers) or to a function of the request. Every request is
recorded with its headers and body, so tests can check what was sent (the allow-list, where the token went). GET
answers carry an ETag; a request with the matching If-None-Match gets a 304.
"""

from __future__ import annotations

import hashlib
import json
import threading
from collections.abc import Callable
from dataclasses import dataclass, field
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any
from urllib.parse import parse_qs, urlsplit


@dataclass
class Reply:
    body: Any = None
    status: int = 200
    headers: dict[str, str] = field(default_factory=dict)
    etag: bool = True


@dataclass(frozen=True)
class Recorded:
    method: str
    path: str
    query: dict[str, list[str]]
    headers: dict[str, str]
    body: Any


Handler = Callable[[Recorded], Reply]


class FakeGitHub:
    def __init__(self):
        self.routes: dict[tuple[str, str], Reply | Handler] = {}
        self.requests: list[Recorded] = []
        self.lock = threading.Lock()
        fake = self

        class _Handler(BaseHTTPRequestHandler):
            def log_message(self, *args):  # quiet
                pass

            def _serve(self, method: str) -> None:
                url = urlsplit(self.path)
                length = int(self.headers.get("Content-Length") or 0)
                raw = self.rfile.read(length) if length else b""
                try:
                    body = json.loads(raw) if raw else None
                except ValueError:
                    body = raw.decode("utf-8", "replace")
                headers = {k.lower(): v for k, v in self.headers.items()}
                rec = Recorded(method, url.path, parse_qs(url.query), headers, body)
                with fake.lock:
                    fake.requests.append(rec)
                    route = fake.routes.get((method, url.path))
                reply = route(rec) if callable(route) else route
                if reply is None:
                    reply = Reply({"message": "Not Found"}, 404, etag=False)
                payload = json.dumps(reply.body).encode() if reply.body is not None else b""
                out = {"Content-Type": "application/json", **reply.headers}
                if method == "GET" and reply.etag and reply.status == 200:
                    etag = 'W/"' + hashlib.sha1(payload).hexdigest() + '"'
                    out["ETag"] = etag
                    if rec.headers.get("if-none-match") == etag:
                        self.send_response(304)
                        for k, v in out.items():
                            if k != "Content-Type":
                                self.send_header(k, v)
                        self.end_headers()
                        return
                self.send_response(reply.status)
                for k, v in out.items():
                    self.send_header(k, v)
                self.send_header("Content-Length", str(len(payload)))
                self.end_headers()
                self.wfile.write(payload)

            def do_GET(self):
                self._serve("GET")

            def do_POST(self):
                self._serve("POST")

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), _Handler)
        self.url = f"http://127.0.0.1:{self.server.server_address[1]}"
        self.thread = threading.Thread(target=self.server.serve_forever, kwargs={"poll_interval": 0.02}, daemon=True)

    def __enter__(self) -> FakeGitHub:
        self.thread.start()
        return self

    def __exit__(self, *exc) -> None:
        self.server.shutdown()
        self.server.server_close()

    def route(self, method: str, path: str, reply: Reply | Handler) -> None:
        with self.lock:
            self.routes[(method, path)] = reply

    def seen(self) -> list[Recorded]:
        with self.lock:
            return list(self.requests)


def graphql_router(answers: Callable[[str, dict], Reply]) -> Handler:
    """A POST /graphql handler that passes (query, variables) to `answers`."""

    def handle(rec: Recorded) -> Reply:
        body = rec.body if isinstance(rec.body, dict) else {}
        return answers(str(body.get("query", "")), body.get("variables") or {})

    return handle
