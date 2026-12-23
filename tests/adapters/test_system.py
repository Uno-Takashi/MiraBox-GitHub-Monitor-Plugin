from github_monitor.adapters.system.browser import FileBrowser, RecordingBrowser, SystemBrowser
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


def test_file_browser(tmp_path):
    f = tmp_path / "opened.txt"
    b = FileBrowser(str(f))
    b.open("https://a")
    b.open("https://b")
    assert f.read_text(encoding="utf-8").splitlines() == ["https://a", "https://b"]
