"""scripts/exe_smoke.py, run against the source (the same checks CI runs against the built binary)."""

import importlib.util
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("exe_smoke", ROOT / "scripts" / "exe_smoke.py")
exe_smoke = importlib.util.module_from_spec(spec)
spec.loader.exec_module(exe_smoke)


def test_the_smoke_test_passes_on_the_source(capsys):
    assert exe_smoke.main([sys.executable, "main.py"]) == 0
    out = capsys.readouterr().out
    assert "normal: ci-Keypad 144x144" in out and "normal: repos-Knob 176x112" in out and "setup: ci-Keypad" in out
    assert "opened https://www.githubstatus.com" in out and "smoke test passed" in out


def test_a_missing_binary_and_a_failing_plugin(tmp_path, capsys, monkeypatch):
    monkeypatch.setattr(exe_smoke, "ROOT", tmp_path)
    assert exe_smoke.main([]) == 1
    assert "not found" in capsys.readouterr().err
    monkeypatch.setattr(exe_smoke, "TIMEOUT", 3.0)
    assert exe_smoke.main(["--", sys.executable, "-c", "import sys; sys.exit(3)"]) == 1
    assert "smoke test failed" in capsys.readouterr().err


def test_png_size_refuses_other_data():
    import pytest

    with pytest.raises(exe_smoke.SmokeFailure):
        exe_smoke.png_size("data:image/jpeg;base64,xx")
    assert exe_smoke.default_binary()[0].endswith(("GitHubMonitor", "GitHubMonitor.exe"))
