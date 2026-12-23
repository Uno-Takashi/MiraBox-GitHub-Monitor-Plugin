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
RATE_LIMIT_WAIT = 60.0  # seconds to wait after a rate limit that names no reset, or a reset already past
MAX_RATE_LIMIT_WAIT = 3600.0  # at most this long, whatever reset is announced (GitHub's budgets reset hourly)
EXPIRY_ENDPOINT = "/user"  # the answers the token's expiry is read from (and cleared by, when the header is missing)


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
        self._generation = 0  # bumped by reset_account(): answers to requests sent before are not learnt
        context = ssl.create_default_context(cafile=certifi.where())
        self._opener = urllib.request.build_opener(urllib.request.HTTPSHandler(context=context), _NoRedirect())

    # --- state learned from the answers to the stored token's requests ---
    def account_state(self) -> AccountState:
        with self._state_lock:
            return AccountState(self._expires_at, tuple(self._budgets.values()))

    def budget_factor(self) -> float:
        return slowdown(self.account_state().budgets)

    def clamp_reset(self, reset_at: float | None) -> float:
        """A reset time as this computer's clock should wait for it: not already past (the local clock may run
        ahead of GitHub's), nor hours away (it may run behind)."""
        now = self._clock()
        if reset_at is None or reset_at <= now:
            return now + RATE_LIMIT_WAIT
        return min(reset_at, now + MAX_RATE_LIMIT_WAIT)

    def _reset_from(self, h: Mapping[str, str]) -> float:
        """When a rate limit ends. `retry-after` is relative to now (no clock skew): obeyed as given, at least
        RATE_LIMIT_WAIT, with no upper cap. `x-ratelimit-reset` is an absolute time by GitHub's clock: clamped."""
        if "retry-after" in h:
            try:
                return self._clock() + max(float(h["retry-after"]), RATE_LIMIT_WAIT)
            except ValueError:
                pass
        try:
            return self.clamp_reset(float(h["x-ratelimit-reset"]) if "x-ratelimit-reset" in h else None)
        except ValueError:
            return self.clamp_reset(None)

    def record_budgets(self, budgets: Iterable[Budget], generation: int | None = None) -> None:
        with self._state_lock:
            if generation is not None and generation != self._generation:
                return  # learnt with a token that has been replaced since
            for b in budgets:
                self._budgets[b.resource] = b
                if b.remaining <= 0:
                    until = self.clamp_reset(b.reset_at)
                    self._blocked[b.resource] = max(self._blocked.get(b.resource, 0.0), until)

    def reset_account(self) -> None:
        """The token changed: forget its expiry, its budgets and its rate-limit blocks, and ignore what answers to
        requests sent before bring."""
        with self._state_lock:
            self._generation += 1
            self._expires_at = None
            self._budgets.clear()
            self._blocked.clear()

    def _block(self, resource: str, until: float, generation: int) -> None:
        with self._state_lock:
            if generation == self._generation:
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

    def _learn(self, headers: Mapping[str, str], clears_expiry: bool, generation: int) -> None:
        """Budgets and the token's expiry from an answer to the stored token. `clears_expiry`: a 2xx answer of
        EXPIRY_ENDPOINT, whose missing expiry header means the token has none (other endpoints are not relied on to
        send the header)."""
        h = {k.lower(): v for k, v in headers.items()}
        try:
            if "x-ratelimit-remaining" in h and "x-ratelimit-limit" in h:
                b = Budget(
                    h.get("x-ratelimit-resource", "core"),
                    int(h["x-ratelimit-limit"]),
                    int(h["x-ratelimit-remaining"]),
                    float(h.get("x-ratelimit-reset", "0")),
                )
                self.record_budgets([b], generation)
        except ValueError:
            pass
        expires = parse_expiration(h.get("github-authentication-token-expiration"))
        if expires is not None or clears_expiry:
            with self._state_lock:
                if generation == self._generation:
                    self._expires_at = expires

    # --- requests ---
    def get_json(self, path: str, params: Mapping[str, Any] | None = None, token: str | None = None) -> Any:
        return self._request("GET", gate.API, path, params, None, token)[0]

    def get_json_with_headers(self, path: str, params: Mapping[str, Any] | None = None, token: str | None = None):
        """(data, headers): for verifying a candidate token, whose answer must not change the stored token's state."""
        data, headers, _ = self._request("GET", gate.API, path, params, None, token)
        return data, headers

    def get_json_tracked(self, path: str, params: Mapping[str, Any] | None = None):
        """(data, generation): for what the caller learns from the answer (`record_budgets(..., generation)`), so an
        answer to a request sent before a token change is not learnt."""
        data, _, generation = self._request("GET", gate.API, path, params, None, None)
        return data, generation

    def get_status(self, path: str) -> Any:
        return self._request("GET", gate.STATUS, path, None, None, None)[0]

    def graphql(self, document: str, variables: Mapping[str, Any] | None = None, token: str | None = None):
        """(data, errors) of a GraphQL query; raises when there is no data at all."""
        body = {"query": document, "variables": dict(variables or {})}
        answer, _, generation = self._request("POST", gate.API, "/graphql", None, body, token)
        if not isinstance(answer, dict):
            raise Offline("GraphQL: no answer")
        data, errors = answer.get("data"), answer.get("errors") or []
        if data is None:
            types = {str(e.get("type", "")) for e in errors if isinstance(e, dict)}
            if "RATE_LIMITED" in types:
                known = self.account_state().budgets
                reset = self.clamp_reset(next((b.reset_at for b in known if b.resource == "graphql"), None))
                if token is None:
                    self._block("graphql", reset, generation)
                raise RateLimited("GraphQL rate limit", reset)
            if types & {"FORBIDDEN", "NOT_FOUND", "INSUFFICIENT_SCOPES"}:
                raise NoAccess("GraphQL: no access")
            raise Offline("GraphQL: no data")
        return data, errors

    def _request(self, method, destination, path, params, body, token_override):
        gate.check(method, destination, path, body["query"] if body else None)
        shared = token_override is None  # the stored token's request: its answers update the shared state
        resource = None if destination != gate.API else ("graphql" if path == "/graphql" else "core")
        base = self.api_url if destination == gate.API else self.status_url
        url = base + path + ("?" + urlencode(params) if params else "")
        data = json.dumps(body).encode() if body is not None else None
        with _REQUEST_LOCK:
            # Everything that may have changed while this request waited for the lock is read here: the generation
            # (first, before the token it belongs to), a block set by the answer before, the token, the ETag.
            with self._state_lock:
                generation = self._generation
            until = self._blocked_until(resource) if shared else None
            if until is not None:
                raise RateLimited("rate limited until the reset", until)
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
            if data is not None:
                headers["Content-Type"] = "application/json"
            cached = self._etags.get(url) if method == "GET" else None
            if cached:
                headers["If-None-Match"] = cached[0]
            request = urllib.request.Request(url, data=data, headers=headers, method=method)
            learn = shared and destination == gate.API
            raw, answer_headers = self._send(request, url, cached, resource, learn, path == EXPIRY_ENDPOINT, generation)
        try:
            return (json.loads(raw) if raw else None), answer_headers, generation
        except ValueError as e:
            raise Offline("not JSON") from e

    def _send(
        self, request, url: str, cached, resource: str | None, learn: bool, expiry_endpoint: bool, generation: int
    ):
        try:
            with self._opener.open(request, timeout=self._timeout) as response:
                headers = dict(response.headers)
                raw = response.read()
                if learn:
                    self._learn(headers, clears_expiry=expiry_endpoint and bool(raw), generation=generation)
                etag = response.headers.get("ETag")
                if etag and request.get_method() == "GET":
                    self._etags[url] = (etag, raw)
                if not raw:
                    raise Offline("empty answer")
                return raw, headers
        except urllib.error.HTTPError as e:
            headers = dict(e.headers or {})
            if learn:
                self._learn(headers, clears_expiry=False, generation=generation)
            if e.code == 304 and cached:
                return cached[1], headers
            error = self._error(e.code, headers)
            if isinstance(error, RateLimited) and learn and resource:
                named = {k.lower(): v for k, v in headers.items()}.get("x-ratelimit-resource", resource)
                self._block(named, error.reset_at, generation)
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
            return RateLimited(f"HTTP {code}: rate limited", self._reset_from(h))
        if code >= 500:
            return Offline(f"HTTP {code}")
        return NoAccess(f"HTTP {code}")
