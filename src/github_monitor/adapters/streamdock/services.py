"""What the actions need, wired by the composition root (main.py)."""

from __future__ import annotations

from dataclasses import dataclass

from ...application.feeds import Feeds
from ...application.monitor import PollerRegistry
from ...application.ports import Browser, Clock, GitHub, Log, TaskRunner, TokenStore


@dataclass
class Services:
    feeds: Feeds
    registry: PollerRegistry
    github: GitHub
    store: TokenStore
    browser: Browser
    clock: Clock
    run_in_background: TaskRunner
    log: Log
