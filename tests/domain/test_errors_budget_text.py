from github_monitor.domain import budget, text
from github_monitor.domain.errors import (
    GitHubError,
    NoAccess,
    NotConfigured,
    Offline,
    RateLimited,
    RequestRefused,
    TokenRejected,
)


def test_error_kinds_and_captions():
    assert NotConfigured().kind == "setup" and NotConfigured().caption == "SET UP"
    assert TokenRejected("401").kind == "token"
    assert Offline("x").caption == "OFFLINE"
    assert NoAccess("404").kind == "no-access"
    assert RequestRefused("x").kind == "refused"
    limited = RateLimited("403", reset_at=1000.0)
    assert limited.kind == "rate-limited" and limited.reset_at == 1000.0
    assert isinstance(limited, GitHubError) and str(limited) == "403"


def test_budget_share_and_slowdown():
    full = budget.Budget("core", 5000, 4000, 0.0)
    low = budget.Budget("graphql", 5000, 900, 0.0)
    assert full.share == 0.8 and low.share == 0.18
    assert budget.slowdown([full]) == 1
    assert budget.slowdown([full, low]) == budget.SLOW_FACTOR == 3
    assert budget.slowdown([]) == 1
    assert budget.Budget("core", 0, 0, 0.0).share == 0.0


def test_token_expiry():
    now = 1_000_000.0
    assert budget.expiry_days(None, now) is None
    assert budget.expiry_days(now + 9.5 * 86400, now) == 9
    assert budget.expiry_days(now - 10, now) == 0
    assert budget.expiring(now + 14 * 86400, now) and not budget.expiring(now + 15 * 86400, now)
    assert not budget.expiring(None, now)


def test_expiration_header_formats():
    utc = budget.parse_expiration("2027-01-05 12:00:00 UTC")
    offset = budget.parse_expiration("2027-01-05 21:00:00 +0900")
    assert utc == offset == 1799150400.0
    assert budget.parse_expiration("") is None
    assert budget.parse_expiration("soon") is None
    assert budget.parse_expiration(None) is None


def test_ages():
    assert text.age(None) == ""
    assert text.age(10) == "now"
    assert text.age(150) == "2m"
    assert text.age(3 * 3600 + 5) == "3h"
    assert text.age(3 * 86400) == "3d"
    assert text.age(-5) == "now"


def test_numbers():
    assert text.count(0) == "0" and text.count(999) == "999" and text.count(1000) == "999+"
    assert text.compact(950) == "950"
    assert text.compact(1234) == "1.2k" and text.compact(12_345) == "12k" and text.compact(2_500_000) == "2.5M"
    assert text.compact(1000) == "1.0k"
