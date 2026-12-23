"""Answers to the property inspector (contracts/streamdock.md, "Property inspector messages").

- {"request": "account"} -> {"account": {...}} at once (no request to GitHub);
- {"request": "connect", "token": "..."} -> verified with GitHub, saved to the credential store, then
  {"account": {...}} (or with "error"); the token is never sent back, logged or kept in settings;
- {"request": "disconnect"} -> removed from the credential store, {"account": {...}};
- {"request": "repos"} -> {"repos": [{"id", "private", "archived", "actions"}]} (or [] with "error").

Slow answers are prepared on the task runner, never on the WebSocket thread, and always answered.
"""

from __future__ import annotations

import time

from ...application import account
from ...domain.errors import GitHubError
from ..credentials.stores import StoreError
from .services import Services


def account_payload(services: Services) -> dict:
    token, source = services.store.load()
    expires = services.github.account_state().expires_at if token else None
    login = services.feeds.cached_login() if token else None  # the cached login only: no request here
    return {
        "connected": token is not None,
        "login": login or "",
        "source": source,
        "expires": time.strftime("%Y-%m-%d", time.gmtime(expires)) if expires else "",
    }


_ERROR_TEXT = {
    "token": "GitHub refused this token",
    "offline": "GitHub could not be reached",
    "rate-limited": "GitHub's rate limit is reached; try again later",
    "setup": "no token given",
    "no-access": "this token cannot read the account",
}


def _error_text(e: Exception) -> str:
    if isinstance(e, GitHubError):
        return _ERROR_TEXT.get(e.kind, e.caption)
    if isinstance(e, StoreError):
        return str(e)
    return "something went wrong"


def handle(action, services: Services, payload: dict) -> None:
    request = payload.get("request") if isinstance(payload, dict) else None
    reply = action.send_to_property_inspector
    if request == "account":
        reply({"account": account_payload(services)})
    elif request == "connect":
        token = payload.get("token") if isinstance(payload.get("token"), str) else ""

        def connect() -> None:
            try:
                viewer = account.connect(token, services.store, lambda t: services.github.viewer(token=t))
            except (GitHubError, StoreError) as e:
                reply({"account": account_payload(services), "error": _error_text(e)})
                return
            services.feeds.invalidate()
            services.feeds.remember_login(viewer.login)
            services.registry.token_changed()
            services.log.info("a token was connected")
            reply({"account": account_payload(services)})

        services.run_in_background(connect)
    elif request == "disconnect":
        account.disconnect(services.store)
        services.feeds.invalidate()
        services.registry.token_changed()
        services.log.info("the token was removed from the credential store")
        reply({"account": account_payload(services)})
    elif request == "repos":

        def repos() -> None:
            try:
                listed = [
                    {"id": r.full_name, "private": r.private, "archived": r.archived, "actions": bool(r.uses_actions)}
                    for r in services.feeds.repositories()
                ]
            except GitHubError as e:
                reply({"repos": [], "error": _error_text(e)})
                return
            reply({"repos": listed})

        services.run_in_background(repos)
