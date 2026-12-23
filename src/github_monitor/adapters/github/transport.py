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
HTTPS, except on 127.0.0.1 or localhost.
"""

from __future__ import annotations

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


def base_url(value: str, default: str) -> str:
    """A base URL from the environment, or the default. HTTPS only, except on this computer (tests)."""
    value = (value or "").strip().rstrip("/") or default
    parts = urlsplit(value)
    if parts.scheme == "https" or (parts.scheme == "http" and parts.hostname in _LOCAL_HOSTS):
        return value
    raise ValueError(f"not an HTTPS URL: {parts.scheme}://{parts.hostname}")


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
        context = ssl.create_default_context(cafile=certifi.where())
        self._opener = urllib.request.build_opener(urllib.request.HTTPSHandler(context=context), _NoRedirect())

    # --- state learned from responses ---
    def account_state(self) -> AccountState:
        with self._state_lock:
            return AccountState(self._expires_at, tuple(self._budgets.values()))

    def budget_factor(self) -> float:
        return slowdown(self.account_state().budgets)

    def record_budgets(self, budgets: Iterable[Budget]) -> None:
        with self._state_lock:
            for b in budgets:
                self._budgets[b.resource] = b

    def _learn(self, headers: Mapping[str, str]) -> None:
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
        if expires is not None:
            with self._state_lock:
                self._expires_at = expires

    # --- requests ---
    def get_json(self, path: str, params: Mapping[str, Any] | None = None, token: str | None = None) -> Any:
        return self._request("GET", gate.API, path, params, None, token)

    def get_status(self, path: str) -> Any:
        return self._request("GET", gate.STATUS, path, None, None, None)

    def graphql(self, document: str, variables: Mapping[str, Any] | None = None, token: str | None = None):
        """(data, errors) of a GraphQL query; raises when there is no data at all."""
        body = {"query": document, "variables": dict(variables or {})}
        answer = self._request("POST", gate.API, "/graphql", None, body, token)
        if not isinstance(answer, dict):
            raise Offline("GraphQL: no answer")
        data, errors = answer.get("data"), answer.get("errors") or []
        if data is None:
            types = {str(e.get("type", "")) for e in errors if isinstance(e, dict)}
            if "RATE_LIMITED" in types:
                raise RateLimited("GraphQL rate limit")
            if types & {"FORBIDDEN", "NOT_FOUND", "INSUFFICIENT_SCOPES"}:
                raise NoAccess("GraphQL: no access")
            raise Offline("GraphQL: no data")
        return data, errors

    def _request(self, method, destination, path, params, body, token_override) -> Any:
        gate.check(method, destination, path, body["query"] if body else None)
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
        cached = self._etags.get(url) if method == "GET" else None
        if cached:
            headers["If-None-Match"] = cached[0]
        request = urllib.request.Request(url, data=data, headers=headers, method=method)
        with _REQUEST_LOCK:
            raw = self._send(request, url, cached)
        try:
            return json.loads(raw) if raw else None
        except ValueError as e:
            raise Offline("not JSON") from e

    def _send(self, request, url: str, cached: tuple[str, bytes] | None) -> bytes:
        try:
            with self._opener.open(request, timeout=self._timeout) as response:
                self._learn(dict(response.headers))
                raw = response.read()
                etag = response.headers.get("ETag")
                if etag and request.get_method() == "GET":
                    self._etags[url] = (etag, raw)
                if not raw:
                    raise Offline("empty answer")
                return raw
        except urllib.error.HTTPError as e:
            self._learn(dict(e.headers or {}))
            if e.code == 304 and cached:
                return cached[1]
            raise self._error(e.code, e.headers or {}) from None
        except GitHubError:
            raise
        except (urllib.error.URLError, TimeoutError, ConnectionError, ssl.SSLError, OSError) as e:
            raise Offline(f"network: {type(e).__name__}") from None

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
