"""The hourly API budget (shared with the user's other tools) and the token's expiry."""

from __future__ import annotations

import math
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import datetime

LOW_SHARE = 0.2  # below this share of a budget every polling interval is multiplied by SLOW_FACTOR
SLOW_FACTOR = 3
EXPIRY_WARNING_DAYS = 14


@dataclass(frozen=True)
class Budget:
    resource: str  # "core", "graphql", ...
    limit: int
    remaining: int
    reset_at: float  # seconds since the epoch

    @property
    def share(self) -> float:
        return self.remaining / self.limit if self.limit > 0 else 0.0


def slowdown(budgets: Iterable[Budget]) -> float:
    """The factor for every polling interval: SLOW_FACTOR when any budget is below LOW_SHARE."""
    return SLOW_FACTOR if any(b.share < LOW_SHARE for b in budgets) else 1


def expiry_days(expires_at: float | None, now: float) -> int | None:
    """Whole days until the token expires (0 when it has), None when it does not expire or is unknown."""
    if expires_at is None:
        return None
    return max(0, math.floor((expires_at - now) / 86400))


def expiring(expires_at: float | None, now: float) -> bool:
    days = expiry_days(expires_at, now)
    return days is not None and days <= EXPIRY_WARNING_DAYS


def parse_expiration(header: str | None) -> float | None:
    """The `github-authentication-token-expiration` header ("2027-01-05 12:00:00 UTC" or "... +0900")."""
    if not header:
        return None
    value = header.strip().replace(" UTC", " +0000")
    try:
        return datetime.strptime(value, "%Y-%m-%d %H:%M:%S %z").timestamp()
    except ValueError:
        return None
