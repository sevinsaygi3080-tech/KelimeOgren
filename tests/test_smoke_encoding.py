"""Duman testi: Windows konsol kodlamasında (cp1252) çıktı çökmemeli."""

import os
import subprocess
import sys


def _run_under_cp1252(tmp_path, code):
    env = dict(os.environ)
    env["PYTHONIOENCODING"] = "cp1252"
    env.pop("PYTHONUTF8", None)
    env["KELIMEOGREN_DATA_DIR"] = str(tmp_path / "data")

    project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    result = subprocess.run(
        [sys.executable, "-c", code],
        cwd=project_root,
        env=env,
        capture_output=True,
        timeout=120,
    )
    stdout = result.stdout.decode("utf-8", errors="replace")
    stderr = result.stderr.decode("utf-8", errors="replace")
    return result.returncode, stdout, stderr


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
