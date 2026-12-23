"""The composition root (github_monitor.main)."""

import sys
import threading

import pytest
import websocket

import github_monitor
from github_monitor import main as plugin_main
from github_monitor.adapters.credentials.stores import ChainStore, MemoryStore
from github_monitor.adapters.github.gateway import GitHubGateway
from github_monitor.adapters.simulator.github import SimulatedGitHub
from github_monitor.adapters.streamdock.actions.base import GitHubAction
from github_monitor.adapters.streamdock.runtime.logger import Logger
from github_monitor.adapters.streamdock.runtime.plugin import Plugin
from github_monitor.adapters.system.browser import RecordingBrowser, SystemBrowser
from github_monitor.application.monitor import start_thread

ARGS = ["-port", "5", "-pluginUUID", "u", "-registerEvent", "registerPlugin", "-info", "{}"]
PREFIX = "com.unotakashi.githubmonitor."


@pytest.fixture
def logged(monkeypatch):
    lines = []
    for level in ("info", "warning", "error"):
        monkeypatch.setattr(Logger, level, classmethod(lambda cls, m, level=level: lines.append((level, m))))
    return lines


def test_version():
    assert github_monitor.__version__ == "0.1.0"


def test_real_services_use_the_chain_store_and_the_gateway(monkeypatch):
    monkeypatch.setenv("PYTHON_KEYRING_BACKEND", "keyring.backends.fail.Keyring")
    s = plugin_main.build_services({"GITHUB_MONITOR_TOKEN": "env-token"})
    assert isinstance(s.github, GitHubGateway) and isinstance(s.browser, SystemBrowser)
    assert isinstance(s.store._store, ChainStore) and s.store.load() == ("env-token", "environment")
    assert s.run_in_background is start_thread and s.log is Logger
    assert s.feeds._has_token()
    assert s.registry.budget_factor() == 1


def test_simulated_services(logged):
    s = plugin_main.build_services({"GITHUB_MONITOR_SIMULATOR": "1"})
    assert isinstance(s.github, SimulatedGitHub) and isinstance(s.store, MemoryStore)
    assert isinstance(s.browser, RecordingBrowser) and s.store.load()[0]
    pages = plugin_main.build_services({"GITHUB_MONITOR_SIMULATOR": "1", "GITHUB_MONITOR_OPEN_LOG": "x.txt"})
    assert type(pages.browser).__name__ == "FileBrowser"
    setup = plugin_main.build_services({"GITHUB_MONITOR_SIMULATOR": "setup"})
    assert setup.store.load() == (None, "")
    with pytest.raises(ValueError):
        plugin_main.build_services({"GITHUB_MONITOR_SIMULATOR": "mutli"})


def test_the_cached_store_looks_again_while_there_is_no_token():
    """Review #9: "no token" is not kept: a token that appears later (a file, the environment) is found."""
    inner = MemoryStore(None)
    cached = plugin_main._CachedStore(inner)
    assert cached.load() == (None, "")
    inner.save("late")
    assert cached.load() == ("late", "memory")


def test_the_cached_store():
    inner = MemoryStore("a")
    cached = plugin_main._CachedStore(inner)
    assert cached.load() == ("a", "memory")
    inner.save("b")
    assert cached.load() == ("a", "memory")  # cached between saves
    cached.save("c")
    assert cached.load() == ("c", "memory")
    cached.clear()
    assert cached.load() == (None, "")


def test_build_plugin_wires_the_actions(monkeypatch):
    monkeypatch.setattr(websocket.WebSocketApp, "run_forever", lambda self: pytest.fail("connected"))
    services = plugin_main.build_services({"GITHUB_MONITOR_SIMULATOR": "1"})
    plugin = plugin_main.build_plugin(0, "uuid", "registerPlugin", services, connect=False)
    assert isinstance(plugin, Plugin) and plugin.ws.url == "ws://127.0.0.1:0"
    action = plugin._create_action(PREFIX + "ci", "k", {}, plugin)
    assert isinstance(action, GitHubAction) and action.services is services
    assert plugin._create_action(PREFIX + "nope", "x", {}, plugin) is None


def test_build_plugin_reads_the_environment(monkeypatch):
    monkeypatch.setenv("GITHUB_MONITOR_SIMULATOR", "offline")
    plugin = plugin_main.build_plugin(0, "uuid", "registerPlugin", connect=False)
    action = plugin._create_action(PREFIX + "status", "s", {}, plugin)
    assert action.services.github.scenario == "offline"


def test_build_plugin_connects_by_default(monkeypatch):
    connected = threading.Event()
    monkeypatch.setattr(websocket.WebSocketApp, "run_forever", lambda self: connected.set())
    services = plugin_main.build_services({"GITHUB_MONITOR_SIMULATOR": "1"})
    plugin = plugin_main.build_plugin(1234, "uuid", "registerPlugin", services)
    assert connected.wait(2) and plugin.stopped.wait(2) and plugin.ws.url == "ws://127.0.0.1:1234"


def test_parse_args():
    args = plugin_main.parse_args(ARGS)
    assert (args.port, args.pluginUUID, args.registerEvent, args.info) == (5, "u", "registerPlugin", "{}")


def test_main_runs_until_the_connection_closes(monkeypatch, logged):
    built = []

    class Stopped:
        stopped = threading.Event()

    Stopped.stopped.set()
    slept = []
    monkeypatch.setattr(plugin_main, "build_plugin", lambda *a, **k: built.append(a) or Stopped())
    monkeypatch.setattr(plugin_main, "sleep", slept.append)
    plugin_main.main(ARGS)
    assert built == [(5, "u", "registerPlugin")] and slept == [1.0]
    assert logged == [("info", "plugin start"), ("info", "plugin stopped")]


def test_main_reads_sys_argv(monkeypatch, logged):
    class Stopped:
        stopped = threading.Event()

    Stopped.stopped.set()
    monkeypatch.setattr(sys, "argv", ["main.py", *ARGS])
    monkeypatch.setattr(plugin_main, "build_plugin", lambda *a, **k: Stopped())
    plugin_main.main(startup_delay=0)
    assert ("info", "plugin stopped") in logged


def test_missing_arguments_are_logged(monkeypatch, logged, capsys):
    monkeypatch.setattr(plugin_main, "build_plugin", lambda *a, **k: pytest.fail("started anyway"))
    with pytest.raises(SystemExit) as e:
        plugin_main.main(["-port", "5"], startup_delay=0)
    assert e.value.code == 2 and logged[0][0] == "error" and "required" in capsys.readouterr().err


def test_an_unknown_simulator_value_does_not_start(monkeypatch, logged):
    monkeypatch.setenv("GITHUB_MONITOR_SIMULATOR", "mutli")
    monkeypatch.setattr(plugin_main, "Plugin", lambda *a, **k: pytest.fail("connected anyway"))
    with pytest.raises(SystemExit) as e:
        plugin_main.main(ARGS, startup_delay=0)
    assert e.value.code == 2 and logged[1][0] == "error" and "mutli" in logged[1][1]
