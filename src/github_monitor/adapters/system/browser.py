"""Opening pages in the user's default browser, from the plugin process (research.md, plan decision 3)."""

from __future__ import annotations

import webbrowser


class SystemBrowser:
    def __init__(self, opener=webbrowser.open):
        self._open = opener

    def open(self, url: str) -> None:
        if url.startswith("https://"):
            self._open(url)


class RecordingBrowser:
    """For the simulator and tests: remembers what would have opened."""

    def __init__(self):
        self.opened: list[str] = []

    def open(self, url: str) -> None:
        self.opened.append(url)
