"""Duman testi: Windows konsol kodlamasında (cp1252) import çökmemeli."""

import os
import subprocess
import sys

import pytest


def test_import_src_main_under_cp1252(tmp_path):
    env = dict(os.environ)
    env["PYTHONIOENCODING"] = "cp1252"
    env.pop("PYTHONUTF8", None)
    env["KELIMEOGREN_DATA_DIR"] = str(tmp_path / "data")

    project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    result = subprocess.run(
        [sys.executable, "-c", "import src.main; print('import ok')"],
        cwd=project_root,
        env=env,
        capture_output=True,
        timeout=120,
    )
    stdout = result.stdout.decode("utf-8", errors="replace")
    stderr = result.stderr.decode("utf-8", errors="replace")

    assert result.returncode == 0, (
        "cp1252 konsolunda import başarısız.\n"
        f"stdout:\n{stdout}\nstderr:\n{stderr}"
    )
    assert "import ok" in stdout