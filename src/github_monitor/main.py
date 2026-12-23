"""The composition root of the MiraBox Stream Dock plugin: wires the concrete adapters into the application.

Stream Dock starts the plugin as:

GitHubMonitor.exe -port <port> -pluginUUID <uuid> -registerEvent <event> -info <json>

GitHub is the real one (HTTPS through the request gate, the token from GITHUB_MONITOR_TOKEN, the OS credential store
or credentials.env), or the simulated one when GITHUB_MONITOR_SIMULATOR names a scenario (see
adapters/simulator/github.py); an unknown scenario is logged and the plugin does not start.
"""

from __future__ import annotations

import argparse
import os
from collections.abc import Mapping, Sequence
from time import sleep  # a name of this module: tests replace it here, not in the shared time module

from .adapters.credentials.stores import (
    ChainStore,
    EnvironmentStore,
    FileStore,
    KeyringStore,
    MemoryStore,
    default_credentials_file,
)
from .adapters.github.gateway import GitHubGateway
from .adapters.github.transport import Transport
from .adapters.simulator.github import SimulatedGitHub, scenario
from .adapters.statuspage import StatusPageClient
from .adapters.streamdock.actions import action_factory
from .adapters.streamdock.runtime.logger import Logger
from .adapters.streamdock.runtime.plugin import Plugin
from .adapters.streamdock.services import Services
from .adapters.system.browser import FileBrowser, RecordingBrowser, SystemBrowser
from .adapters.system.clock import SystemClock
from .application.feeds import Feeds
from .application.monitor import PollerRegistry, start_thread
from .domain.budget import slowdown

SIMULATOR_ENV = "GITHUB_MONITOR_SIMULATOR"
OPEN_LOG_ENV = "GITHUB_MONITOR_OPEN_LOG"  # tests: write the pages a press opens to this file instead


class _CachedStore:
    """The token store with a found token kept in memory between saves (no credential-store call per request). While
    there is no token, every lookup asks again, so a token that appears later (a file, the environment) is found."""

    def __init__(self, store):
        self._store = store
        self._cached: tuple[str | None, str] | None = None

    def load(self) -> tuple[str | None, str]:
        if self._cached is None:
            found = self._store.load()
            if found[0] is None:
                return found
            self._cached = found
        return self._cached

    def save(self, token: str) -> None:
        self._store.save(token)
        self._cached = None

    def clear(self) -> None:
        self._store.clear()
        self._cached = None


def build_services(environ: Mapping[str, str] | None = None) -> Services:
    environ = os.environ if environ is None else environ
    clock = SystemClock()
    name = scenario(environ.get(SIMULATOR_ENV))
    if name:
        github = status_page = SimulatedGitHub(name)
        store = MemoryStore(None if name == "setup" else "simulated-token")
        browser = RecordingBrowser()
        Logger.info(f"simulated GitHub: {name}")
    else:
        store = _CachedStore(
            ChainStore(EnvironmentStore(environ), KeyringStore(), FileStore(default_credentials_file()))
        )
        transport = Transport(lambda: store.load()[0])
        github, status_page = GitHubGateway(transport), StatusPageClient(transport)
        browser = SystemBrowser()
    if environ.get(OPEN_LOG_ENV):
        browser = FileBrowser(environ[OPEN_LOG_ENV])
    registry = PollerRegistry(
        clock, start_thread, Logger, budget_factor=lambda: slowdown(github.account_state().budgets)
    )
    feeds = Feeds(github, status_page, registry, clock, lambda: store.load()[0] is not None)
    return Services(feeds, registry, github, store, browser, clock, start_thread, Logger)


def build_plugin(port: int, plugin_uuid: str, register_event: str, services: Services | None = None,
                 connect: bool = True) -> Plugin:  # fmt: skip
    """The plugin with everything wired: GitHub -> pollers -> actions -> runtime."""
    services = services or build_services()
    plugin = Plugin(port, plugin_uuid, register_event, action_factory(services), connect=connect)
    services.registry.start(plugin.timer)
    return plugin


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="GitHub Monitor plugin for MiraBox Stream Dock")
    parser.add_argument("-port", type=int, required=True, help="Stream Dock's WebSocket port")
    parser.add_argument("-pluginUUID", required=True, help="the plugin's id for this session")
    parser.add_argument("-registerEvent", required=True, help="the event that registers the plugin")
    parser.add_argument("-info", required=True, help="Stream Dock and device information (JSON)")
    return parser.parse_args(argv)


def main(argv: Sequence[str] | None = None, startup_delay: float = 1.0) -> None:
    try:
        args = parse_args(argv)
    except SystemExit:
        Logger.error("not starting: Stream Dock's arguments are missing (-port, -pluginUUID, -registerEvent, -info)")
        raise
    Logger.info("plugin start")
    sleep(startup_delay)  # as the SDK does: give Stream Dock a moment before connecting
    try:
        plugin = build_plugin(args.port, args.pluginUUID, args.registerEvent)
    except ValueError as e:
        Logger.error(f"not starting: {e}")
        raise SystemExit(2) from e
    plugin.stopped.wait()  # set by the runtime however the connection ends
    Logger.info("plugin stopped")
