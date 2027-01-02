"""Duman testi: Windows konsol kodlamasında (cp1252) çıktı çökmemeli."""

import os
import site
import subprocess
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
_ORIGINAL_USER_SITE = site.getusersitepackages()


def _run_under_cp1252(tmp_path, code):
    env = dict(os.environ)
    env["PYTHONIOENCODING"] = "cp1252"
    pythonpath = env.get("PYTHONPATH", "")
    if _ORIGINAL_USER_SITE and _ORIGINAL_USER_SITE not in pythonpath.split(os.pathsep):
        env["PYTHONPATH"] = os.pathsep.join([_ORIGINAL_USER_SITE, pythonpath]).rstrip(os.pathsep)
    env.pop("PYTHONUTF8", None)
    env["KELIMEOGREN_DATA_DIR"] = str(tmp_path / "data")

    result = subprocess.run(
        [sys.executable, "-c", code],
        cwd=PROJECT_ROOT,
        env=env,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=120,
    )
    return result.returncode, result.stdout, result.stderr


def test_import_src_main_under_cp1252(tmp_path):
    code, stdout, stderr = _run_under_cp1252(
        tmp_path, "import src.main; print('import ok')"
    )
    assert code == 0, f"cp1252 konsolunda import başarısız.\nstdout:\n{stdout}\nstderr:\n{stderr}"
    assert "import ok" in stdout


def test_console_output_under_cp1252(tmp_path):
    code = (
        "from src.app_logging import logger\n"
        "logger.info('✅ test mesajı')\n"
        "print('📁 test çıktısı')\n"
        "print('print ok')\n"
    )
    rc, stdout, stderr = _run_under_cp1252(tmp_path, code)
    assert rc == 0, f"cp1252 konsolunda çıktı başarısız.\nstdout:\n{stdout}\nstderr:\n{stderr}"
    assert "print ok" in stdout
