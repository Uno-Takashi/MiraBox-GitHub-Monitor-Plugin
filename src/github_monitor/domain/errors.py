"""Everything that can go wrong reading GitHub, as the pictures show it.

Each kind carries the caption the pictures draw (ASCII: Pillow's default font) and the state name of
data-model.md. A `RequestRefused` means the plugin itself tried something outside the request gate: a bug.
"""

from __future__ import annotations


class GitHubError(Exception):
    kind = "error"
    caption = "ERROR"


class NotConfigured(GitHubError):
    """No token: nothing is sent to GitHub until one is connected."""

    kind = "setup"
    caption = "SET UP"

    def __init__(self, message: str = "no token"):
        super().__init__(message)


class TokenRejected(GitHubError):
    """401: the token is invalid, expired or revoked. Polling stops until a new token is connected."""

    kind = "token"
    caption = "TOKEN"


class RateLimited(GitHubError):
    """403 or 429 with no budget left: nothing is sent before `reset_at` (seconds since the epoch, if known)."""

    kind = "rate-limited"
    caption = "RATE LIMIT"

    def __init__(self, message: str, reset_at: float | None = None):
        super().__init__(message)
        self.reset_at = reset_at


class Offline(GitHubError):
    """The network, a timeout or a 5xx: the last value stays, faded."""

    kind = "offline"
    caption = "OFFLINE"


class NoAccess(GitHubError):
    """404, or 403 without a rate limit: the token cannot see it."""

    kind = "no-access"
    caption = "NO ACCESS"


class RequestRefused(GitHubError):
    """The request gate refused a request (constitution, principle I)."""

    kind = "refused"
    caption = "REFUSED"
