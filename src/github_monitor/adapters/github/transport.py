"""HTTPS to the GitHub API and githubstatus.com, through the request gate (constitution, principles I, II and VI).

- Every request is checked by `domain.gate` before anything leaves the process.
- The token goes only into the `Authorization` header of API requests; never to the status page, never into an
  error message or the log. No token: `NotConfigured`, and nothing is sent.
- GET answers are cached with their ETag; a 304 returns the cached body (and costs no budget).
- One request at a time in the whole process; timeout 10 s; TLS roots from certifi (the frozen macOS binary may not
  see the system's).
- Errors become `domain.errors` kinds; their messages carry the status code only (no paths: repository names may be
  private).
- Rate-limit headers update the known budgets; `github-authentication-token-expiration` the token's expiry.

The bases come from GITHUB_MONITOR_API_URL / GITHUB_MONITOR_STATUS_URL (tests point them at a local fake) and must be
exactly https://api.github.com and https://www.githubstatus.com, or http on 127.0.0.1 or localhost (never another
host: the token goes to the API only). A rate limit (403 or 429, retry-after, or a budget answered as spent) blocks
every request of that resource ("core" or "graphql") until its reset, before anything is sent. A token being
verified (`token=`) changes none of the stored token's state.
"""

from __future__ import annotations

import http.client
import json
import os
import ssl
import threading
import time
import urllib.error
import urllib.request
from collections.abc import Callable, Iterable, Mapping
from typing import Any
from urllib.parse import urlencode, urlsplit

import certifi

from ..._version import VERSION
from ...application.ports import AccountState
from ...domain import gate
from ...domain.budget import Budget, parse_expiration, slowdown
from ...domain.errors import GitHubError, NoAccess, NotConfigured, Offline, RateLimited, TokenRejected

API_URL_ENV = "GITHUB_MONITOR_API_URL"
STATUS_URL_ENV = "GITHUB_MONITOR_STATUS_URL"
DEFAULT_API = "https://api.github.com"
DEFAULT_STATUS = "https://www.githubstatus.com"
API_VERSION = "2022-11-28"
USER_AGENT = f"GitHubMonitor-StreamDock/{VERSION}"
TIMEOUT = 10.0

_LOCAL_HOSTS = {"127.0.0.1", "localhost", "::1"}
_REQUEST_LOCK = threading.Lock()  # one request at a time in the whole process
RATE_LIMIT_WAIT = 60.0  # seconds to wait after a rate limit that names no reset


def base_url(value: str, default: str) -> str:
    """A base URL from the environment, or the default. Only the real service's own base, or http on this computer
    (the tests' fake server): the token must never go to another host (constitution, principle II)."""
    value = (value or "").strip().rstrip("/") or default
    parts = urlsplit(value)
    if value == default or (parts.scheme == "http" and parts.hostname in _LOCAL_HOSTS):
        return value
    raise ValueError(f"not {default} and not this computer: {parts.scheme}://{parts.hostname}")


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    """Redirects are not followed: a redirected request would leave the allow-list."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


class Transport:
    def __init__(
        self,
        token: Callable[[], str | None],
        api_url: str | None = None,
        status_url: str | None = None,
        timeout: float = TIMEOUT,
        clock: Callable[[], float] = time.time,
    ):
        self._token = token
        self.api_url = base_url(api_url if api_url is not None else os.environ.get(API_URL_ENV, ""), DEFAULT_API)
        self.status_url = base_url(
            status_url if status_url is not None else os.environ.get(STATUS_URL_ENV, ""), DEFAULT_STATUS
        )
        self._timeout = timeout
        self._clock = clock
        self._etags: dict[str, tuple[str, bytes]] = {}
        self._state_lock = threading.Lock()
        self._budgets: dict[str, Budget] = {}
        self._expires_at: float | None = None
        self._blocked: dict[str, float] = {}  # resource ("core", "graphql") -> no request before this time
        context = ssl.create_default_context(cafile=certifi.where())
        self._opener = urllib.request.build_opener(urllib.request.HTTPSHandler(context=context), _NoRedirect())

    # --- state learned from the answers to the stored token's requests ---
    def account_state(self) -> AccountState:
        with self._state_lock:
            return AccountState(self._expires_at, tuple(self._budgets.values()))

    def budget_factor(self) -> float:
        return slowdown(self.account_state().budgets)

    def record_budgets(self, budgets: Iterable[Budget]) -> None:
        with self._state_lock:
            for b in budgets:
                self._budgets[b.resource] = b
                if b.remaining <= 0 and b.reset_at > self._clock():
                    self._blocked[b.resource] = max(self._blocked.get(b.resource, 0.0), b.reset_at)

    def reset_account(self) -> None:
        """The token changed: forget its expiry, its budgets and its rate-limit blocks."""
        with self._state_lock:
            self._expires_at = None
            self._budgets.clear()
            self._blocked.clear()

    def _block(self, resource: str, until: float) -> None:
        with self._state_lock:
            self._blocked[resource] = max(self._blocked.get(resource, 0.0), until)

    def _blocked_until(self, resource: str | None) -> float | None:
        if resource is None:
            return None
        with self._state_lock:
            until = self._blocked.get(resource)
            if until is not None and until <= self._clock():
                del self._blocked[resource]
                return None
            return until

    def _learn(self, headers: Mapping[str, str], answered: bool) -> None:
        """Budgets and the token's expiry from an answer to the stored token (`answered`: a 2xx with a body, whose
        missing expiry header means the token has none)."""
        h = {k.lower(): v for k, v in headers.items()}
        try:
            if "x-ratelimit-remaining" in h and "x-ratelimit-limit" in h:
                b = Budget(
                    h.get("x-ratelimit-resource", "core"),
                    int(h["x-ratelimit-limit"]),
                    int(h["x-ratelimit-remaining"]),
                    float(h.get("x-ratelimit-reset", "0")),
                )
                self.record_budgets([b])
        except ValueError:
            pass
        expires = parse_expiration(h.get("github-authentication-token-expiration"))
        if expires is not None or answered:
            with self._state_lock:
                self._expires_at = expires

    # --- requests ---
    def get_json(self, path: str, params: Mapping[str, Any] | None = None, token: str | None = None) -> Any:
        return self._request("GET", gate.API, path, params, None, token)[0]

    def get_json_with_headers(self, path: str, params: Mapping[str, Any] | None = None, token: str | None = None):
        """(data, headers): for verifying a candidate token, whose answer must not change the stored token's state."""
        return self._request("GET", gate.API, path, params, None, token)

    def get_status(self, path: str) -> Any:
        return self._request("GET", gate.STATUS, path, None, None, None)[0]

    def graphql(self, document: str, variables: Mapping[str, Any] | None = None, token: str | None = None):
        """(data, errors) of a GraphQL query; raises when there is no data at all."""
        body = {"query": document, "variables": dict(variables or {})}
        answer = self._request("POST", gate.API, "/graphql", None, body, token)[0]
        if not isinstance(answer, dict):
            raise Offline("GraphQL: no answer")
        data, errors = answer.get("data"), answer.get("errors") or []
        if data is None:
            types = {str(e.get("type", "")) for e in errors if isinstance(e, dict)}
            if "RATE_LIMITED" in types:
                known = self.account_state().budgets
                reset = next((b.reset_at for b in known if b.resource == "graphql" and b.reset_at > self._clock()),
                             self._clock() + RATE_LIMIT_WAIT)  # fmt: skip
                if token is None:
                    self._block("graphql", reset)
                raise RateLimited("GraphQL rate limit", reset)
            if types & {"FORBIDDEN", "NOT_FOUND", "INSUFFICIENT_SCOPES"}:
                raise NoAccess("GraphQL: no access")
            raise Offline("GraphQL: no data")
        return data, errors

    def _request(self, method, destination, path, params, body, token_override):
        gate.check(method, destination, path, body["query"] if body else None)
        shared = token_override is None  # the stored token's request: its answers update the shared state
        resource = None if destination != gate.API else ("graphql" if path == "/graphql" else "core")
        until = self._blocked_until(resource) if shared else None
        if until is not None:
            raise RateLimited("rate limited until the reset", until)
        base = self.api_url if destination == gate.API else self.status_url
        url = base + path + ("?" + urlencode(params) if params else "")
        headers = {"User-Agent": USER_AGENT}
        if destination == gate.API:
            token = token_override or self._token()
            if not token:
                raise NotConfigured()
            headers.update({
                "Authorization": f"Bearer {token}",
                "Accept": "application/vnd.github+json",
                "X-GitHub-Api-Version": API_VERSION,
            })  # fmt: skip
        else:
            headers["Accept"] = "application/json"
        data = None
        if body is not None:
            data = json.dumps(body).encode()
            headers["Content-Type"] = "application/json"
        with _REQUEST_LOCK:  # the ETag is looked up here, so a request that waited reuses what the one before learnt
            cached = self._etags.get(url) if method == "GET" else None
            if cached:
                headers["If-None-Match"] = cached[0]
            request = urllib.request.Request(url, data=data, headers=headers, method=method)
            raw, answer_headers = self._send(request, url, cached, resource, shared and destination == gate.API)
        try:
            return (json.loads(raw) if raw else None), answer_headers
        except ValueError as e:
            raise Offline("not JSON") from e

    def _send(self, request, url: str, cached, resource: str | None, learn: bool):
        try:
            with self._opener.open(request, timeout=self._timeout) as response:
                headers = dict(response.headers)
                raw = response.read()
                if learn:
                    self._learn(headers, answered=bool(raw))
                etag = response.headers.get("ETag")
                if etag and request.get_method() == "GET":
                    self._etags[url] = (etag, raw)
                if not raw:
                    raise Offline("empty answer")
                return raw, headers
        except urllib.error.HTTPError as e:
            headers = dict(e.headers or {})
            if learn:
                self._learn(headers, answered=False)
            if e.code == 304 and cached:
                return cached[1], headers
            error = self._error(e.code, headers)
            if isinstance(error, RateLimited) and learn and resource:
                named = {k.lower(): v for k, v in headers.items()}.get("x-ratelimit-resource", resource)
                self._block(named, error.reset_at or self._clock() + RATE_LIMIT_WAIT)
            raise error from None
        except GitHubError:
            raise
        except (urllib.error.URLError, TimeoutError, ConnectionError, ssl.SSLError, OSError) as e:
            raise Offline(f"network: {type(e).__name__}") from None
        except (ValueError, http.client.HTTPException) as e:  # e.g. a header that cannot be encoded: never its text
            raise Offline(f"request failed: {type(e).__name__}") from None

    def _error(self, code: int, headers) -> GitHubError:
        h = {k.lower(): v for k, v in dict(headers).items()}
        if code == 401:
            return TokenRejected("HTTP 401: the token is invalid, expired or revoked")
        if code in (403, 429) and (h.get("x-ratelimit-remaining") == "0" or "retry-after" in h or code == 429):
            reset_at = None
            if "retry-after" in h:
                try:
                    reset_at = self._clock() + float(h["retry-after"])
                except ValueError:
                    reset_at = None
            elif "x-ratelimit-reset" in h:
                try:
                    reset_at = float(h["x-ratelimit-reset"])
                except ValueError:
                    reset_at = None
            return RateLimited(f"HTTP {code}: rate limited", reset_at)
        if code >= 500:
            return Offline(f"HTTP {code}")
        return NoAccess(f"HTTP {code}")
