from github_monitor.adapters.system.browser import RecordingBrowser, SystemBrowser
from github_monitor.adapters.system.clock import SystemClock


def test_browser_opens_only_https():
    opened = []
    b = SystemBrowser(opened.append)
    b.open("https://github.com/me")
    b.open("javascript:alert(1)")
    b.open("file:///etc/passwd")
    assert opened == ["https://github.com/me"]
    r = RecordingBrowser()
    r.open("https://x")
    assert r.opened == ["https://x"]


def test_clock():
    c = SystemClock()
    assert c.time() > 1_700_000_000 and c.monotonic() > 0
