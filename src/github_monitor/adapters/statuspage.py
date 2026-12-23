"""GitHub's public status page (githubstatus.com, a Statuspage API v2): no token is ever sent there."""

from __future__ import annotations

from ..domain.status import PlatformStatus, worst_component
from .github.transport import Transport


class StatusPageClient:
    def __init__(self, transport: Transport):
        self._t = transport

    def status(self) -> PlatformStatus:
        data = self._t.get_status("/api/v2/status.json") or {}
        s = data.get("status") or {}
        indicator = str(s.get("indicator") or "none")
        component = ""
        if indicator != "none":
            comps = (self._t.get_status("/api/v2/components.json") or {}).get("components") or []
            component = worst_component(c for c in comps if isinstance(c, dict))
        return PlatformStatus(indicator, str(s.get("description") or ""), component)
