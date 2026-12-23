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


class FileBrowser:
    """For tests and diagnostics (GITHUB_MONITOR_OPEN_LOG): appends each page to a file instead of opening it."""

    def __init__(self, path: str):
        self._path = path

    def open(self, url: str) -> None:
        with open(self._path, "a", encoding="utf-8") as f:
            f.write(url + "\n")
