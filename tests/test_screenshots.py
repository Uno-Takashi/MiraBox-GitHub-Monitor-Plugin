"""docs/images is what the code draws now (scripts/screenshots.py)."""

import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("screenshots", ROOT / "scripts" / "screenshots.py")
screenshots = importlib.util.module_from_spec(spec)
spec.loader.exec_module(screenshots)


def test_docs_images_are_up_to_date():
    assert screenshots.main(["--check"]) == 0


def test_check_reports_stale_pictures(tmp_path, capsys):
    assert screenshots.main(["--check", "--out", str(tmp_path)]) == 1
    assert "out of date" in capsys.readouterr().err
    assert screenshots.main(["--out", str(tmp_path)]) == 0
    assert screenshots.main(["--check", "--out", str(tmp_path)]) == 0
