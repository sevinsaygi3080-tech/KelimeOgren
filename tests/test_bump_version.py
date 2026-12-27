"""scripts/bump_version.py sürüm güncellemesini ve hatalı girdiyi test eder."""

import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def _setup(tmp_path):
    script_dir = tmp_path / "scripts"
    script_dir.mkdir()
    script = script_dir / "bump_version.py"
    shutil.copy(ROOT / "scripts" / "bump_version.py", script)
    (tmp_path / "src").mkdir()
    init = tmp_path / "src" / "__init__.py"
    init.write_text('__version__ = "1.0.5"\n', encoding="utf-8")
    readme = tmp_path / "README.md"
    readme.write_text("v1.0.5 ve v105\n", encoding="utf-8")
    return script, init, readme


def _run(script, *args):
    return subprocess.run(
        [sys.executable, str(script), *args],
        capture_output=True,
        text=True,
        encoding="utf-8",
    )


def test_bump_updates_init_and_readme(tmp_path):
    script, init, readme = _setup(tmp_path)
    result = _run(script, "1.1.0")
    assert result.returncode == 0
    assert '__version__ = "1.1.0"' in init.read_text(encoding="utf-8")
    assert readme.read_text(encoding="utf-8") == "v1.1.0 ve v110\n"


def test_bump_rejects_invalid_input(tmp_path):
    script, init, readme = _setup(tmp_path)
    for args in [(), ("1.1",), ("v1.1.0",), ("abc",)]:
        result = _run(script, *args)
        assert result.returncode == 1
    assert '__version__ = "1.0.5"' in init.read_text(encoding="utf-8")
    assert readme.read_text(encoding="utf-8") == "v1.0.5 ve v105\n"
