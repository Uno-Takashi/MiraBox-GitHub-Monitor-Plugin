"""A plugin stand-in and wired services for action tests: in-memory GitHub, synchronous reads, a fake clock."""

from __future__ import annotations

import json

from github_monitor.adapters.streamdock.actions import action_factory
from github_monitor.adapters.streamdock.services import Services
from github_monitor.adapters.system.browser import RecordingBrowser
from github_monitor.application.feeds import Feeds
from github_monitor.application.monitor import PollerRegistry
from tests.application.fakes import FakeClock, MemoryStore, RecordingLog, run_now
from tests.application.github_fake import FakeGitHubPort


class FakeSocket:
    def __init__(self):
        self.sent: list[dict] = []

    def send(self, text: str) -> None:
        self.sent.append(json.loads(text))


class FakePlugin:
    def __init__(self):
        self.ws = FakeSocket()

    def events(self, name: str) -> list[dict]:
        return [m for m in self.ws.sent if m["event"] == name]


class World:
    def __init__(self, token: str | None = "tok", **github):
        self.github = FakeGitHubPort(**github)
        self.clock = FakeClock()
        self.log = RecordingLog()
        self.store = MemoryStore(token)
        self.browser = RecordingBrowser()
        self.registry = PollerRegistry(self.clock, run_now, self.log)
        self.feeds = Feeds(
            self.github, self.github, self.registry, self.clock, lambda: self.store.load()[0] is not None
        )
        self.services = Services(self.feeds, self.registry, self.github, self.store, self.browser, self.clock, run_now,
                                 self.log)  # fmt: skip
        self.plugin = FakePlugin()
        self.create = action_factory(self.services)

    def place(self, kind: str, settings: dict | None = None, controller: str = "Keypad"):
        action = self.create(
            f"com.unotakashi.githubmonitor.{kind}", f"ctx-{kind}-{controller}", settings or {}, self.plugin
        )
        action.controller = controller
        action.on_appeared()
        return action

    def tick(self, seconds: int = 0):
        self.registry.tick()
        for _ in range(seconds):
            self.clock.advance(1)
            self.registry.tick()

    def images(self, action) -> list[str]:
        return [m["payload"]["image"] for m in self.plugin.events("setImage") if m["context"] == action.context]

    def replies(self, action) -> list[dict]:
        return [m["payload"] for m in self.plugin.events("sendToPropertyInspector") if m["context"] == action.context]
