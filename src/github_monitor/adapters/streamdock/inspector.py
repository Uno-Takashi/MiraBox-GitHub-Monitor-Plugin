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


def account_payload(services: Services, expires_at: float | None = None) -> dict:
    """The account line (reads the credential store: call it on the task runner)."""
    token, source = services.store.load()
    expires = expires_at if expires_at is not None else (services.github.account_state().expires_at if token else None)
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
GENERIC_ERROR = "something went wrong"


def _error_text(e: Exception) -> str:
    """A message for the settings panel; never the exception's own text unless it is one of ours."""
    if isinstance(e, account.InvalidToken):
        return "this does not look like a GitHub token (letters, digits and _ only; check for spaces)"
    if isinstance(e, GitHubError):
        return _ERROR_TEXT.get(e.kind, e.caption)
    if isinstance(e, StoreError):
        return str(e)
    return GENERIC_ERROR


def handle(action, services: Services, payload: dict) -> None:
    """Every answer is prepared on the task runner (network and credential-store calls never run on the WebSocket
    thread) and always sent, also when something unexpected fails; an unexpected failure is logged by its type only."""
    request = payload.get("request") if isinstance(payload, dict) else None
    reply = action.send_to_property_inspector

    def guarded(job, on_failure) -> None:
        def run() -> None:
            try:
                job()
            except Exception as e:  # noqa: BLE001 - always answer; never log the text (it may hold the token)
                services.log.error(f"settings request {request}: {type(e).__name__}")
                on_failure(e)

        services.run_in_background(run)

    def answer_account(error: Exception | None = None, expires_at: float | None = None) -> None:
        try:
            payload_ = {"account": account_payload(services, expires_at)}
        except Exception:  # noqa: BLE001 - the credential store itself failed
            payload_ = {"account": {"connected": False, "login": "", "source": "", "expires": ""}}
            error = error or RuntimeError()
        if error is not None:
            payload_["error"] = _error_text(error)
        reply(payload_)

    if request == "account":
        guarded(answer_account, answer_account)
    elif request == "connect":
        token = payload.get("token") if isinstance(payload.get("token"), str) else ""

        def connect() -> None:
            try:
                viewer = account.connect(token, services.store, lambda t: services.github.viewer(token=t))
            except (GitHubError, StoreError, account.InvalidToken) as e:
                answer_account(e)
                return
            services.feeds.invalidate()
            services.feeds.remember_login(viewer.login)
            services.registry.token_changed()
            services.log.info("a token was connected")
            answer_account(expires_at=viewer.expires_at)

        guarded(connect, answer_account)
    elif request == "disconnect":

        def disconnect() -> None:
            account.disconnect(services.store)
            services.feeds.invalidate()
            services.registry.token_changed()
            services.log.info("the token was removed from the credential store")
            answer_account()

        guarded(disconnect, answer_account)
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

        guarded(repos, lambda e: reply({"repos": [], "error": _error_text(e)}))
