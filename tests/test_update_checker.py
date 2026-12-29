"""update_checker birim testleri."""

import io
import json
import os
import subprocess
import sys
import threading
from unittest.mock import patch

import pytest

from src import update_checker


def _fake_urlopen(payload):
    class _Resp:
        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def read(self):
            return json.dumps(payload).encode("utf-8")

    return _Resp()


# --- Sürüm ayrıştırma / karşılaştırma -------------------------------------


def test_parse_version_basic():
    assert update_checker._parse_version("1.0.17") == (1, 0, 17)
    assert update_checker._parse_version("v1.2.3") == (1, 2, 3)
    assert update_checker._parse_version("2.0") == (2, 0, 0)
    assert update_checker._parse_version("") == (0, 0, 0)
    assert update_checker._parse_version("1.2.3-beta") == (1, 2, 3)


def test_is_newer():
    assert update_checker.is_newer("1.0.17", "1.0.16") is True
    assert update_checker.is_newer("1.0.16", "1.0.16") is False
    assert update_checker.is_newer("v1.0.15", "1.0.16") is False
    assert update_checker.is_newer("2.0.0", "1.9.9") is True


# --- AppImage algılama ------------------------------------------------------


def test_is_appimage_env(monkeypatch):
    monkeypatch.setenv("APPIMAGE", "/tmp/foo.AppImage")
    monkeypatch.setattr(sys, "executable", "/usr/bin/python3")
    assert update_checker.is_appimage() is True
    assert update_checker.appimage_path() == "/tmp/foo.AppImage"


def test_is_appimage_executable(monkeypatch):
    monkeypatch.delenv("APPIMAGE", raising=False)
    monkeypatch.setattr(sys, "executable", "/opt/KelimeOgren.AppImage")
    assert update_checker.is_appimage() is True


def test_is_appimage_false(monkeypatch):
    monkeypatch.delenv("APPIMAGE", raising=False)
    monkeypatch.setattr(sys, "executable", "/usr/bin/python3")
    assert update_checker.is_appimage() is False
    assert update_checker.appimage_path() is None


# --- Ağ (fetch_latest_release) ---------------------------------------------


def test_fetch_latest_release(monkeypatch):
    payload = {
        "tag_name": "v1.0.18",
        "name": "v1.0.18",
        "body": "notes",
        "html_url": "https://example.com/release",
        "assets": [
            {"name": "foo.sha256", "browser_download_url": "https://x/foo.sha256"},
            {
                "name": "KelimeOgren-v1018-platform-independent-x86_64.AppImage.zsync",
                "browser_download_url": "https://x/app.zsync",
            },
            {
                "name": "KelimeOgren-v1018-platform-independent-x86_64.AppImage",
                "browser_download_url": "https://x/app.AppImage",
            },
        ],
    }
    monkeypatch.setattr(
        "src.update_checker.urllib.request.urlopen",
        lambda url, timeout=15: _fake_urlopen(payload),
    )
    info = update_checker.fetch_latest_release()
    assert info["tag"] == "v1.0.18"
    assert info["zsync_url"] == "https://x/app.zsync"
    assert info["appimage_url"] == "https://x/app.AppImage"


# --- apply_delta_update hata yolları ----------------------------------------


def _run_update(monkeypatch, is_appimage_flag, zsync_url, which_result,
                proc_returncode=1, proc_output="", output_exists=False, output_size=0,
                appimage_url=None, download_error=None, download_error_url=None):
    """apply_delta_update'ı senkron çalıştırmak için yardımcı."""
    results = {}

    def on_done(success, message):
        results["success"] = success
        results["message"] = message

    # Sahte subprocess.run sonucu
    class FakeResult:
        def __init__(self):
            self.returncode = proc_returncode
            self.stdout = ""
            self.stderr = proc_output

    # threading.Thread'ü senkron çalıştır
    class SyncThread:
        def __init__(self, target=None, daemon=None):
            self.target = target

        def start(self):
            if self.target:
                self.target()

    monkeypatch.setattr("src.update_checker.threading.Thread", SyncThread)
    monkeypatch.setattr("src.update_checker.subprocess.run", lambda *a, **k: FakeResult())
    def fake_download(url, dest, timeout=600):
        if download_error and url == (download_error_url or zsync_url):
            raise download_error

    monkeypatch.setattr("src.update_checker._download_file", fake_download)
    monkeypatch.setattr("src.update_checker._resolve_redirect", lambda url, timeout=30: url)
    monkeypatch.setattr("src.update_checker.is_appimage", lambda: is_appimage_flag)
    monkeypatch.setattr("src.update_checker.appimage_path", lambda: "/tmp/old.AppImage")
    monkeypatch.setattr("src.update_checker.shutil.which", lambda name: which_result)

    # os.path.exists / getsize / remove patch
    monkeypatch.setattr("src.update_checker.os.path.exists", lambda p: output_exists)
    monkeypatch.setattr("src.update_checker.os.path.getsize", lambda p: output_size)
    monkeypatch.setattr("src.update_checker.os.remove", lambda p: None)

    checker = update_checker.UpdateChecker(parent=None)
    info = {"zsync_url": zsync_url, "appimage_url": appimage_url}
    checker.apply_delta_update(info, on_done=on_done)
    return results


def test_apply_not_appimage(monkeypatch):
    res = _run_update(monkeypatch, False, "https://x/app.zsync", "/usr/bin/zsync", None)
    assert res["success"] is False
    assert "AppImage olarak çalışmıyor" in res["message"]


def test_apply_no_zsync_url(monkeypatch):
    res = _run_update(monkeypatch, True, None, "/usr/bin/zsync", None)
    assert res["success"] is False
    assert ".zsync dosyası bulunamadı" in res["message"]


def test_apply_no_zsync_binary(monkeypatch):
    res = _run_update(monkeypatch, True, "https://x/app.zsync", None, None)
    assert res["success"] is False
    assert "zsync komutu bulunamadı" in res["message"]


def test_apply_subprocess_failure(monkeypatch):
    res = _run_update(monkeypatch, True, "https://x/app.zsync", "/usr/bin/zsync",
                      proc_returncode=1, proc_output="boom", output_exists=False)
    assert res["success"] is False
    assert "Delta güncelleme başarısız" in res["message"]
    assert "boom" in res["message"]


def test_apply_error_message_from_relative_appimage_url(monkeypatch):
    # .zsync URL'sinden hedef AppImage URL'si türetilir ve tam indirme dener.
    res = _run_update(monkeypatch, True, "https://x/app.AppImage.zsync", "/usr/bin/zsync",
                      proc_returncode=1, proc_output="zsync failed", output_exists=True, output_size=100)
    assert res["success"] is True
    assert "tam indirme" in res["message"]


def test_apply_subprocess_success(monkeypatch):
    res = _run_update(monkeypatch, True, "https://x/app.zsync", "/usr/bin/zsync",
                      proc_returncode=0, proc_output="", output_exists=True, output_size=100)
    assert res["success"] is True
    assert "Güncelleme indirildi" in res["message"]


def test_apply_control_download_failure(monkeypatch):
    res = _run_update(monkeypatch, True, "https://x/app.zsync", "/usr/bin/zsync",
                      download_error=OSError("redirect loop"))
    assert res["success"] is False
    assert "Delta güncelleme hatası" in res["message"]
    assert "redirect loop" in res["message"]


def test_apply_full_download_fallback(monkeypatch):
    res = _run_update(monkeypatch, True, "https://x/app.zsync", "/usr/bin/zsync",
                      proc_returncode=1, proc_output="zsync failed",
                      appimage_url="https://x/app.AppImage", output_exists=True, output_size=100)
    assert res["success"] is True
    assert "tam indirme" in res["message"]


def test_apply_full_download_fallback_failure(monkeypatch):
    res = _run_update(monkeypatch, True, "https://x/app.zsync", "/usr/bin/zsync",
                      proc_returncode=1, proc_output="zsync failed",
                      appimage_url="https://x/app.AppImage", output_exists=False,
                      download_error=OSError("download failed"),
                      download_error_url="https://x/app.AppImage")
    assert res["success"] is False
    assert "Delta güncelleme başarısız" in res["message"]
    assert "tam indirme hatası" in res["message"]
    assert "download failed" in res["message"]


def test_apply_subprocess_success_empty_output(monkeypatch):
    res = _run_update(monkeypatch, True, "https://x/app.zsync", "/usr/bin/zsync",
                      proc_returncode=0, proc_output="", output_exists=True, output_size=0)
    assert res["success"] is False
    assert "Delta güncelleme başarısız" in res["message"]


# --- check_async -------------------------------------------------------------


def test_check_async_ok(monkeypatch):
    payload = {
        "tag_name": "v1.0.18",
        "assets": [],
        "html_url": "https://example.com/release",
    }
    monkeypatch.setattr(
        "src.update_checker.urllib.request.urlopen",
        lambda url, timeout=15: _fake_urlopen(payload),
    )
    monkeypatch.setattr("src.update_checker.current_version", lambda: "1.0.17")

    results = {}

    class SyncThread:
        def __init__(self, target=None, daemon=None):
            self.target = target

        def start(self):
            if self.target:
                self.target()

    monkeypatch.setattr("src.update_checker.threading.Thread", SyncThread)

    checker = update_checker.UpdateChecker(parent=None)
    checker.check_async(lambda r: results.update(r))
    assert results.get("ok") is True
    assert results.get("available") is True


def test_check_async_error(monkeypatch):
    def boom(url, timeout=15):
        raise OSError("network down")

    monkeypatch.setattr("src.update_checker.urllib.request.urlopen", boom)

    results = {}

    class SyncThread:
        def __init__(self, target=None, daemon=None):
            self.target = target

        def start(self):
            if self.target:
                self.target()

    monkeypatch.setattr("src.update_checker.threading.Thread", SyncThread)

    checker = update_checker.UpdateChecker(parent=None)
    checker.check_async(lambda r: results.update(r))
    assert results.get("ok") is False
    assert "network down" in results.get("error", "")
