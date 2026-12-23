"""The controllers, by the last part of their manifest UUID: one class, its behaviour chosen by the kind."""

from __future__ import annotations

from collections.abc import Callable

from ..services import Services
from .base import GitHubAction

ACTIONS: dict[str, type[GitHubAction]] = {
    kind: GitHubAction
    for kind in (
        "ci",
        "overview",
        "counts",
        "repos",
        "queue",
        "contributions",
        "alerts",
        "releases",
        "status",
        "budget",
    )
}

ActionFactory = Callable[[str, str, dict, object], "GitHubAction | None"]


def action_factory(services: Services) -> ActionFactory:
    """`create_action(uuid, context, settings, plugin)` for the plugin runtime, with the services injected."""

    def create_action(uuid: str, context: str, settings: dict, plugin) -> GitHubAction | None:
        if not uuid.startswith("com.unotakashi.githubmonitor."):
            return None
        cls = ACTIONS.get(uuid.rsplit(".", 1)[-1])
        return cls(uuid, context, settings, plugin, services) if cls else None

    return create_action
