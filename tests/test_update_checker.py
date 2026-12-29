"""update_checker birim testleri."""

import json
import sys
from types import SimpleNamespace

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


# --- HTTPS kuralı -----------------------------------------------------------


@pytest.mark.parametrize(
    "url",
    [
        "http://example.com/app.AppImage",
        "file:///etc/passwd",
        "ftp://example.com/app.AppImage",
    ],
)
def test_require_https_rejects_non_https(url):
    with pytest.raises(ValueError):
        update_checker._require_https(url)
    with pytest.raises(ValueError):
        update_checker._open_url(url, timeout=5)


def test_require_https_accepts_https(monkeypatch):
    seen = []

    class FakeOpener:
        def open(self, request, timeout=None):
            seen.append((request.full_url, timeout))
            return "response"

    monkeypatch.setattr(update_checker, "_URL_OPENER", FakeOpener())
    assert update_checker._open_url("https://example.com/app", timeout=5) == "response"
    assert seen == [("https://example.com/app", 5)]


def test_redirect_from_https_to_http_rejected():
    handler = update_checker._HttpsOnlyRedirectHandler()
    req = SimpleNamespace(full_url="https://example.com/app")
    with pytest.raises(ValueError):
        handler.redirect_request(
            req, None, 302, "Found", {}, "http://example.com/app"
        )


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
        "src.update_checker._open_url",
        lambda url, timeout=15: _fake_urlopen(payload),
    )
    info = update_checker.fetch_latest_release()
    assert info["tag"] == "v1.0.18"
    assert info["zsync_url"] == "https://x/app.zsync"
    assert info["appimage_url"] == "https://x/app.AppImage"
    assert info["sha256_url"] == "https://x/foo.sha256"


# --- apply_delta_update hata yolları ----------------------------------------


def _run_update(monkeypatch, is_appimage_flag, zsync_url, which_result,
                proc_returncode=1, proc_output="", output_exists=False, output_size=0,
                appimage_url=None, download_error=None, download_error_url=None,
                sha256_url="https://x/app.sha256", verify_error=None, replace_error=None):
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
    def fake_verify(path, url):
        if verify_error:
            raise verify_error

    monkeypatch.setattr("src.update_checker._verify_sha256", fake_verify)
    rewritten = []
    monkeypatch.setattr(
        "src.update_checker._rewrite_control_url",
        lambda path, url: rewritten.append((path, url)),
    )
    monkeypatch.setattr("src.update_checker._resolve_redirect", lambda url, timeout=30: url)
    monkeypatch.setattr("src.update_checker.is_appimage", lambda: is_appimage_flag)
    monkeypatch.setattr("src.update_checker.appimage_path", lambda: "/tmp/old.AppImage")
    monkeypatch.setattr("src.update_checker.shutil.which", lambda name: which_result)

    # os.path.exists / getsize / remove patch
    monkeypatch.setattr("src.update_checker.os.path.exists", lambda p: output_exists)
    monkeypatch.setattr("src.update_checker.os.path.getsize", lambda p: output_size)
    removed = []
    monkeypatch.setattr("src.update_checker.os.remove", removed.append)
    replaced = []
    def fake_replace(src, dst):
        if replace_error:
            raise replace_error
        replaced.append((src, dst))

    monkeypatch.setattr("src.update_checker.os.replace", fake_replace)

    checker = update_checker.UpdateChecker(parent=None)
    info = {"zsync_url": zsync_url, "appimage_url": appimage_url, "sha256_url": sha256_url}
    checker.apply_delta_update(info, on_done=on_done)
    results["removed"] = removed
    results["rewritten"] = rewritten
    results["replaced"] = replaced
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
                      proc_returncode=0, proc_output="", output_exists=True, output_size=100,
                      appimage_url="https://x/app.AppImage")
    assert res["success"] is True
    assert "Güncelleme indirildi" in res["message"]
    assert res["rewritten"] == [
        ("/tmp/old.AppImage.new.zsync", "https://x/app.AppImage")
    ]
    assert res["replaced"] == [
        ("/tmp/old.AppImage.new.download", "/tmp/old.AppImage.new")
    ]
    assert res["removed"][-3:] == [
        "/tmp/old.AppImage.new.download",
        "/tmp/old.AppImage.new.download.part",
        "/tmp/old.AppImage.new.zsync",
    ]


def test_rewrite_control_url_replaces_relative_line(tmp_path):
    control = tmp_path / "app.zsync"
    body = b"zsync: 0.6.2\nURL: KelimeOgren.AppImage\nBlocksize: 2048\n\n" + b"\x00\x01binary"
    control.write_bytes(body)
    update_checker._rewrite_control_url(
        str(control), "https://example.com/app.AppImage?token=abc"
    )
    data = control.read_bytes()
    assert b"URL: https://example.com/app.AppImage?token=abc\n" in data
    assert b"URL: KelimeOgren.AppImage\n" not in data
    assert data.endswith(b"\n\n\x00\x01binary")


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
    assert res["replaced"] == []


def test_apply_move_failure_reports_error(monkeypatch):
    res = _run_update(monkeypatch, True, "https://x/app.zsync", "/usr/bin/zsync",
                      proc_returncode=0, proc_output="", output_exists=True, output_size=100,
                      replace_error=OSError("disk full"))
    assert res["success"] is False
    assert "taşınamadı" in res["message"]
    assert "disk full" in res["message"]
    assert res["replaced"] == []


def test_apply_subprocess_success_empty_output(monkeypatch):
    res = _run_update(monkeypatch, True, "https://x/app.zsync", "/usr/bin/zsync",
                      proc_returncode=0, proc_output="", output_exists=True, output_size=0)
    assert res["success"] is False
    assert "Delta güncelleme başarısız" in res["message"]


def test_apply_rejects_hash_mismatch(monkeypatch):
    res = _run_update(monkeypatch, True, "https://x/app.zsync", "/usr/bin/zsync",
                      proc_returncode=0, proc_output="", output_exists=True, output_size=100,
                      verify_error=ValueError("SHA-256 eşleşmiyor"))
    assert res["success"] is False
    assert "doğrulanamadı" in res["message"]
    assert "SHA-256 eşleşmiyor" in res["message"]
    assert "/tmp/old.AppImage.new" in res["removed"]


# --- SHA-256 doğrulaması ------------------------------------------------

def test_parse_sha256_accepts_valid_and_rejects_invalid():
    digest = "a" * 64
    assert update_checker._parse_sha256(f"{digest}  app.AppImage\n") == digest
    with pytest.raises(ValueError):
        update_checker._parse_sha256("")
    with pytest.raises(ValueError):
        update_checker._parse_sha256("kısa  app.AppImage")


def test_verify_sha256_accepts_matching_file(tmp_path, monkeypatch):
    target = tmp_path / "app.AppImage"
    target.write_bytes(b"content")
    digest = update_checker._file_sha256(str(target))

    class FakeResponse:
        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def read(self):
            return f"{digest}  app.AppImage\n".encode("utf-8")

    monkeypatch.setattr(update_checker, "_open_url", lambda url, timeout=30: FakeResponse())
    update_checker._verify_sha256(str(target), "https://x/app.sha256")


def test_verify_sha256_rejects_mismatch_and_missing_url(tmp_path, monkeypatch):
    target = tmp_path / "app.AppImage"
    target.write_bytes(b"content")

    class FakeResponse:
        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def read(self):
            return b"0" * 64 + b"  app.AppImage\n"

    monkeypatch.setattr(update_checker, "_open_url", lambda url, timeout=30: FakeResponse())
    with pytest.raises(ValueError):
        update_checker._verify_sha256(str(target), "https://x/app.sha256")
    with pytest.raises(ValueError):
        update_checker._verify_sha256(str(target), None)


# --- check_async -------------------------------------------------------------


def test_check_async_ok(monkeypatch):
    payload = {
        "tag_name": "v1.0.18",
        "assets": [],
        "html_url": "https://example.com/release",
    }
    monkeypatch.setattr(
        "src.update_checker._open_url",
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

    monkeypatch.setattr("src.update_checker._open_url", boom)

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
