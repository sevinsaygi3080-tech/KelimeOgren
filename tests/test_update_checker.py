"""update_checker birim testleri."""

import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from types import SimpleNamespace

_BASE = os.path.join(tempfile.gettempdir(), "old.AppImage")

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
                "name": "KelimeOgren-v1018-platform-independent-x86_64.AppImage",
                "browser_download_url": "https://x/app.AppImage",
            },
            {
                "name": "KelimeOgren-v1018-x86_64.deb",
                "browser_download_url": "https://x/app.deb",
            },
            {
                "name": "KelimeOgren-v1018-x86_64.deb.sha256",
                "browser_download_url": "https://x/app.deb.sha256",
            },
        ],
    }
    monkeypatch.setattr(
        "src.update_checker._open_url",
        lambda url, timeout=15: _fake_urlopen(payload),
    )
    info = update_checker.fetch_latest_release()
    assert info["tag"] == "v1.0.18"
    assert info["appimage_url"] == "https://x/app.AppImage"
    assert info["deb_url"] == "https://x/app.deb"
    assert info["sha256_url"] == "https://x/foo.sha256"
    assert info["deb_sha256_url"] == "https://x/app.deb.sha256"


def test_fetch_latest_release_windows_excludes_zip(monkeypatch):
    payload = {
        "tag_name": "v1.0.18",
        "name": "v1.0.18",
        "body": "notes",
        "html_url": "https://example.com/release",
        "assets": [
            {"name": "app.zip", "browser_download_url": "https://x/app.zip"},
            {"name": "app.exe", "browser_download_url": "https://x/app.exe"},
        ],
    }
    monkeypatch.setattr(
        "src.update_checker._open_url",
        lambda url, timeout=15: _fake_urlopen(payload),
    )
    info = update_checker.fetch_latest_release()
    assert info["windows_url"] == "https://x/app.exe"


def test_fetch_latest_release_windows_sha256_connected(monkeypatch):
    payload = {
        "tag_name": "v1.0.18",
        "name": "v1.0.18",
        "body": "notes",
        "html_url": "https://example.com/release",
        "assets": [
            {"name": "app.exe", "browser_download_url": "https://x/app.exe"},
            {"name": "app.exe.sha256", "browser_download_url": "https://x/app.exe.sha256"},
        ],
    }
    monkeypatch.setattr(
        "src.update_checker._open_url",
        lambda url, timeout=15: _fake_urlopen(payload),
    )
    info = update_checker.fetch_latest_release()
    assert info["windows_sha256_url"] == "https://x/app.exe.sha256"

# --- apply_update hata yolları ---------------------------------------------


def _run_update(monkeypatch, asset_url="https://x/app.AppImage", download_error=None,
                download_error_url=None, sha256_url="https://x/app.sha256",
                verify_error=None, replace_error=None, empty_download=False,
                install_error=None):
    """apply_update'ı senkron çalıştırmak için yardımcı."""
    results = {}

    def on_done(success, message):
        results["success"] = success
        results["message"] = message

    class SyncThread:
        def __init__(self, target=None, daemon=None):
            self.target = target

        def start(self):
            if self.target:
                self.target()

    monkeypatch.setattr("src.update_checker.threading.Thread", SyncThread)

    def fake_download(url, dest, timeout=600, progress_callback=None, **kwargs):
        if download_error and url == (download_error_url or asset_url):
            raise download_error
        with open(dest, "wb") as fh:
            fh.write(b"" if empty_download else b"x")
        if progress_callback is not None:
            progress_callback(1, 1)

    monkeypatch.setattr("src.update_checker._download_file", fake_download)

    def fake_verify(path, url, should_cancel=None):
        if verify_error:
            raise verify_error

    monkeypatch.setattr("src.update_checker._verify_sha256", fake_verify)
    monkeypatch.setattr("src.update_checker._verify_signature", lambda path, url, should_cancel=None: None)

    monkeypatch.setattr("src.update_checker.preferred_asset_url", lambda info: asset_url)
    monkeypatch.setattr("src.update_checker.installed_package_type", lambda: "generic")
    monkeypatch.setattr("src.update_checker.is_appimage", lambda: True)
    monkeypatch.setattr("src.update_checker.appimage_path", lambda: _BASE)

    removed = []

    def fake_remove(path):
        removed.append(path)

    monkeypatch.setattr("src.update_checker.os.remove", fake_remove)

    replaced = []

    def fake_replace(src, dst):
        if dst == _BASE + ".new" and replace_error:
            raise replace_error
        if dst == _BASE and install_error:
            raise install_error
        replaced.append((src, dst))

    monkeypatch.setattr("src.update_checker.os.replace", fake_replace)

    checker = update_checker.UpdateChecker(parent=None)
    info = {"asset_url": asset_url, "sha256_url": sha256_url}
    checker.apply_update(info, on_done=on_done)
    results["removed"] = removed
    results["replaced"] = replaced
    return results


def test_apply_no_asset_url(monkeypatch):
    res = _run_update(monkeypatch, asset_url=None, sha256_url="https://x/app.sha256")
    assert res["success"] is False
    assert "bulunamadı" in res["message"]


def test_apply_download_failure(monkeypatch):
    res = _run_update(monkeypatch, download_error=OSError("network down"))
    assert res["success"] is False
    assert "Ağ hatası" in res["message"] or "indirme hatası" in res["message"]
    assert "network down" in res["message"]


def test_apply_permission_error_mentions_folder(monkeypatch):
    res = _run_update(monkeypatch, download_error=PermissionError("izin yok"))
    assert res["success"] is False
    assert "yazılamıyor" in res["message"]
    assert "izin yok" in res["message"]


def test_apply_download_empty(monkeypatch):
    res = _run_update(monkeypatch, empty_download=True)
    assert res["success"] is False
    assert "boş veya eksik" in res["message"]


def test_apply_success(monkeypatch):
    res = _run_update(monkeypatch)
    assert res["success"] is True
    assert "Güncelleme indirildi" in res["message"]
    assert res["replaced"] == [
        (_BASE + ".new.download", _BASE + ".new"),
    ]


def test_apply_hash_mismatch(monkeypatch):
    res = _run_update(monkeypatch, verify_error=ValueError("SHA-256 eşleşmiyor"))
    assert res["success"] is False
    assert "doğrulanamadı" in res["message"]
    assert "SHA-256 eşleşmiyor" in res["message"]
    assert _BASE + ".new.download" in res["removed"]


def test_apply_move_failure(monkeypatch):
    res = _run_update(monkeypatch, replace_error=OSError("disk full"))
    assert res["success"] is False
    assert "taşınamadı" in res["message"]
    assert "disk full" in res["message"]
    assert res["replaced"] == []


# --- Windows .new kurulumu --------------------------------------------------


def test_finish_windows_update_swaps_and_restarts(monkeypatch, tmp_path):
    current = tmp_path / "kelimeogren.exe"
    new_exe = tmp_path / "kelimeogren.exe.new"
    current.write_bytes(b"old")
    new_exe.write_bytes(b"new")
    started = []
    monkeypatch.setattr(sys, "executable", str(new_exe))
    monkeypatch.setattr(update_checker.subprocess, "Popen", lambda args, **kw: started.append(args))
    assert update_checker.finish_windows_update(str(current), timeout=0.1) is True
    assert current.read_bytes() == b"new"
    assert (tmp_path / "kelimeogren.exe.old").read_bytes() == b"old"
    assert (tmp_path / "kelimeogren.exe.pending").exists()
    assert started == [[str(current)]]


def test_finish_windows_update_times_out_when_exe_locked(monkeypatch, tmp_path):
    current = tmp_path / "kelimeogren.exe"
    current.write_bytes(b"old")
    real_replace = os.replace

    def locked_replace(src, dst):
        if str(dst).endswith(".old"):
            raise PermissionError("locked")
        return real_replace(src, dst)

    monkeypatch.setattr(update_checker.os, "replace", locked_replace)
    monkeypatch.setattr(update_checker.time, "sleep", lambda seconds: None)
    assert update_checker.finish_windows_update(str(current), timeout=0) is False
    assert current.read_bytes() == b"old"


def test_finish_windows_update_reverts_on_swap_error(monkeypatch, tmp_path):
    current = tmp_path / "kelimeogren.exe"
    new_exe = tmp_path / "kelimeogren.exe.new"
    current.write_bytes(b"old")
    new_exe.write_bytes(b"new")
    real_replace = os.replace

    def fail_swap(src, dst):
        if str(src) == str(new_exe) and str(dst) == str(current):
            raise OSError("cannot rename")
        return real_replace(src, dst)

    started = []
    monkeypatch.setattr(sys, "executable", str(new_exe))
    monkeypatch.setattr(update_checker.os, "replace", fail_swap)
    monkeypatch.setattr(update_checker.subprocess, "Popen", lambda args, **kw: started.append(args))
    assert update_checker.finish_windows_update(str(current), timeout=0.1) is False
    assert current.read_bytes() == b"old"
    assert started == []




def test_windows_finish_update_renames_running_exe(monkeypatch, tmp_path):
    if not sys.platform.startswith("win"):
        pytest.skip("Sadece Windows'ta çalışır")
    cmd = os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), "System32", "cmd.exe")
    current = tmp_path / "kelimeogren.exe"
    new_exe = tmp_path / "kelimeogren.exe.new"
    shutil.copyfile(cmd, str(current))
    new_exe.write_bytes(b"new")
    proc = subprocess.Popen(
        [str(current), "/c", "ping", "-n", "10", "127.0.0.1"],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )
    try:
        time.sleep(1)
        started = []
        monkeypatch.setattr(sys, "executable", str(new_exe))
        monkeypatch.setattr(update_checker.subprocess, "Popen", lambda args, **kw: started.append(args))
        assert update_checker.finish_windows_update(str(current), timeout=10) is True
        assert current.read_bytes() == b"new"
        assert (tmp_path / "kelimeogren.exe.old").exists()
        assert started == [[str(current)]]
    finally:
        proc.terminate()
        proc.wait(timeout=10)



# --- SHA-256 doğrulaması ----------------------------------------------------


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


def test_verify_signature_accepts_valid(tmp_path, monkeypatch):
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

    target = tmp_path / "app.AppImage"
    target.write_bytes(b"content")
    private_key = Ed25519PrivateKey.generate()
    signature = private_key.sign(b"content")
    monkeypatch.setattr(
        update_checker,
        "_UPDATE_SIGNING_PUBLIC_KEY",
        private_key.public_key().public_bytes_raw(),
    )

    class FakeResponse:
        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def read(self):
            return signature

    monkeypatch.setattr(update_checker, "_open_url", lambda url, timeout=30: FakeResponse())
    update_checker._verify_signature(str(target), "https://x/app.AppImage.sig")


def test_verify_signature_rejects_bad_signature(tmp_path, monkeypatch):
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

    target = tmp_path / "app.AppImage"
    target.write_bytes(b"content")
    private_key = Ed25519PrivateKey.generate()
    signature = private_key.sign(b"other")
    monkeypatch.setattr(
        update_checker,
        "_UPDATE_SIGNING_PUBLIC_KEY",
        private_key.public_key().public_bytes_raw(),
    )

    class FakeResponse:
        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def read(self):
            return signature

    monkeypatch.setattr(update_checker, "_open_url", lambda url, timeout=30: FakeResponse())
    with pytest.raises(ValueError):
        update_checker._verify_signature(str(target), "https://x/app.AppImage.sig")


def test_apply_signature_failure_blocks_install(monkeypatch):
    def fake_verify(path, url, should_cancel=None):
        raise ValueError("İmza doğrulanamadı")

    results = {}

    class SyncThread:
        def __init__(self, target=None, daemon=None):
            self.target = target

        def start(self):
            if self.target:
                self.target()

    monkeypatch.setattr("src.update_checker.threading.Thread", SyncThread)
    monkeypatch.setattr(
        "src.update_checker._download_file",
        lambda url, dest, timeout=600, **kwargs: open(dest, "wb").write(b"x"),
    )
    monkeypatch.setattr("src.update_checker._verify_sha256", lambda path, url, should_cancel=None: None)
    monkeypatch.setattr("src.update_checker._verify_signature", fake_verify)
    monkeypatch.setattr("src.update_checker.preferred_asset_url", lambda info: "https://x/app.AppImage")
    monkeypatch.setattr("src.update_checker.installed_package_type", lambda: "generic")
    monkeypatch.setattr("src.update_checker.is_appimage", lambda: True)
    monkeypatch.setattr("src.update_checker.appimage_path", lambda: _BASE)
    monkeypatch.setattr("src.update_checker.os.replace", lambda *a, **k: None)
    monkeypatch.setattr("src.update_checker.os.remove", lambda *a, **k: None)

    checker = update_checker.UpdateChecker(parent=None)
    checker.apply_update(
        {"asset_url": "https://x/app.AppImage", "sha256_url": "https://x/app.sha256"},
        on_done=lambda success, message: results.update(success=success, message=message),
    )
    assert results["success"] is False
    assert "(imza)" in results["message"]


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


# --- installed_package_type --------------------------------------------------


def test_installed_package_type_appimage(monkeypatch):
    monkeypatch.setattr("src.update_checker.is_appimage", lambda: True)
    assert update_checker.installed_package_type() == "appimage"


def test_installed_package_type_deb(monkeypatch):
    monkeypatch.setattr("src.update_checker.is_appimage", lambda: False)
    monkeypatch.setattr("src.update_checker.sys.platform", "linux", raising=False)
    monkeypatch.setattr("src.update_checker.os.path.exists", lambda p: p == "/etc/debian_version")
    assert update_checker.installed_package_type() == "deb"


def test_installed_package_type_windows(monkeypatch):
    monkeypatch.setattr("src.update_checker.is_appimage", lambda: False)
    monkeypatch.setattr("src.update_checker.sys.platform", "win32", raising=False)
    monkeypatch.setattr("src.update_checker.os.path.exists", lambda p: False)
    assert update_checker.installed_package_type() == "windows"


def test_installed_package_type_generic(monkeypatch):
    monkeypatch.setattr("src.update_checker.is_appimage", lambda: False)
    monkeypatch.setattr("src.update_checker.sys.platform", "darwin", raising=False)
    monkeypatch.setattr("src.update_checker.os.path.exists", lambda p: False)
    assert update_checker.installed_package_type() == "generic"


# --- preferred_asset_url -----------------------------------------------------


def test_preferred_asset_url_deb(monkeypatch):
    monkeypatch.setattr("src.update_checker.installed_package_type", lambda: "deb")
    info = {"deb_url": "https://x/app.deb", "appimage_url": "https://x/app.AppImage"}
    assert update_checker.preferred_asset_url(info) == "https://x/app.deb"


def test_preferred_asset_url_deb_fallback(monkeypatch):
    monkeypatch.setattr("src.update_checker.installed_package_type", lambda: "deb")
    info = {"appimage_url": "https://x/app.AppImage"}
    assert update_checker.preferred_asset_url(info) == "https://x/app.AppImage"


def test_preferred_asset_url_windows(monkeypatch):
    monkeypatch.setattr("src.update_checker.installed_package_type", lambda: "windows")
    info = {"windows_url": "https://x/app.exe"}
    assert update_checker.preferred_asset_url(info) == "https://x/app.exe"


def test_preferred_asset_url_generic(monkeypatch):
    monkeypatch.setattr("src.update_checker.installed_package_type", lambda: "generic")
    info = {"windows_url": "https://x/app.exe"}
    assert update_checker.preferred_asset_url(info) == "https://x/app.exe"


# --- Entegrasyon: yerel HTTP sunucusu ile yönlendirme + indirme -----------


def test_integration_local_redirect_download(tmp_path, monkeypatch):
    import hashlib
    import http.server
    import socketserver
    import threading

    content = b"hello world"
    digest = hashlib.sha256(content).hexdigest()

    class Handler(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            if self.path == "/file":
                self.send_response(302)
                self.send_header("Location", "/actual")
                self.end_headers()
            elif self.path == "/actual":
                self.send_response(200)
                self.send_header("Content-Type", "application/octet-stream")
                self.end_headers()
                self.wfile.write(content)
            elif self.path == "/file.sha256":
                self.send_response(200)
                self.end_headers()
                self.wfile.write(f"{digest}  file\n".encode("utf-8"))
            else:
                self.send_response(404)
                self.end_headers()

        def log_request(self, *args, **kwargs):
            pass

    httpd = socketserver.ThreadingTCPServer(("127.0.0.1", 0), Handler)
    port = httpd.server_address[1]
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()

    monkeypatch.setattr(update_checker, "_require_https", lambda u: u)

    try:
        dest = tmp_path / "out.bin"
        update_checker._download_file(
            "http://127.0.0.1:%d/file" % port, str(dest)
        )
        assert dest.read_bytes() == content
        update_checker._verify_sha256(
            str(dest), "http://127.0.0.1:%d/file.sha256" % port
        )
    finally:
        httpd.shutdown()
        httpd.server_close()
        thread.join(timeout=5)


# --- In-place kurulum / .pending / geri alma ------------------------------


def test_rollback_to_previous_restores_and_cleans(tmp_path, monkeypatch):
    current = tmp_path / "app.AppImage"
    current.write_text("new")
    old = tmp_path / "app.AppImage.old"
    old.write_text("old")
    pending = tmp_path / "app.AppImage.pending"
    pending.write_text("")
    monkeypatch.setattr(update_checker, "appimage_path", lambda: str(current))
    assert update_checker._rollback_to_previous() is True
    assert current.read_text() == "old"
    assert not old.exists()
    assert not pending.exists()


def test_rollback_to_previous_no_backup_returns_false(tmp_path, monkeypatch):
    current = tmp_path / "app.AppImage"
    current.write_text("new")
    monkeypatch.setattr(update_checker, "appimage_path", lambda: str(current))
    assert update_checker._rollback_to_previous() is False


def test_startup_health_check_pending_success_cleans(tmp_path, monkeypatch):
    current = tmp_path / "app.AppImage"
    current.write_text("bin")
    pending = tmp_path / "app.AppImage.pending"
    pending.write_text("")
    old = tmp_path / "app.AppImage.old"
    old.write_text("oldbin")
    monkeypatch.setattr(update_checker, "appimage_path", lambda: str(current))

    class _R:
        returncode = 0
        stdout = "1.0.17\n"

    monkeypatch.setattr("src.update_checker.subprocess.run", lambda *a, **k: _R())
    assert update_checker.startup_health_check() is True
    assert not pending.exists()
    assert not old.exists()


def test_startup_health_check_pending_failure_rolls_back(tmp_path, monkeypatch):
    current = tmp_path / "app.AppImage"
    current.write_text("")
    pending = tmp_path / "app.AppImage.pending"
    pending.write_text("")
    old = tmp_path / "app.AppImage.old"
    old.write_text("good")
    monkeypatch.setattr(update_checker, "appimage_path", lambda: str(current))

    class _R:
        returncode = 1

    monkeypatch.setattr("src.update_checker.subprocess.run", lambda *a, **k: _R())
    assert update_checker.startup_health_check() is True
    assert current.read_text() == "good"
    assert not pending.exists()


def test_startup_health_check_pending_crash_rolls_back(tmp_path, monkeypatch):
    current = tmp_path / "app.AppImage"
    current.write_text("bin")
    pending = tmp_path / "app.AppImage.pending"
    pending.write_text("")
    old = tmp_path / "app.AppImage.old"
    old.write_text("good")
    monkeypatch.setattr(update_checker, "appimage_path", lambda: str(current))

    class _R:
        returncode = -11

    monkeypatch.setattr("src.update_checker.subprocess.run", lambda *a, **k: _R())
    assert update_checker.startup_health_check() is True
    assert current.read_text() == "good"
    assert not pending.exists()


def test_startup_health_check_pending_wrong_version_rolls_back(tmp_path, monkeypatch):
    current = tmp_path / "app.AppImage"
    current.write_text("bin")
    pending = tmp_path / "app.AppImage.pending"
    pending.write_text("")
    old = tmp_path / "app.AppImage.old"
    old.write_text("good")
    monkeypatch.setattr(update_checker, "appimage_path", lambda: str(current))

    class _R:
        returncode = 0
        stdout = "1.0.17\n"

    monkeypatch.setattr("src.update_checker.subprocess.run", lambda *a, **k: _R())
    assert update_checker.startup_health_check() is True
    assert current.read_text() == "good"
    assert not pending.exists()


def test_startup_health_check_cleans_stale_old(tmp_path, monkeypatch):
    current = tmp_path / "app.AppImage"
    current.write_text("bin")
    old = tmp_path / "app.AppImage.old"
    old.write_text("old")
    monkeypatch.setattr(update_checker, "appimage_path", lambda: str(current))
    assert update_checker.startup_health_check() is True
    assert not old.exists()


def test_apply_inplace_install_success(monkeypatch):
    with open(_BASE, "w") as fh:
        fh.write("old")
    try:
        monkeypatch.setattr("src.update_checker.sys.platform", "linux", raising=False)
        res = _run_update(monkeypatch)
        assert res["success"] is True
        assert "kuruldu" in res["message"]
        assert res["replaced"] == [
            (_BASE, _BASE + ".old"),
            (_BASE + ".new.download", _BASE),
        ]
    finally:
        from pathlib import Path
        for name in (_BASE, _BASE + ".pending"):
            try:
                Path(name).unlink()
            except FileNotFoundError:
                pass


def test_apply_stages_new_on_windows(monkeypatch):
    with open(_BASE, "w") as fh:
        fh.write("old")
    try:
        monkeypatch.setattr("src.update_checker.sys.platform", "win32", raising=False)
        res = _run_update(monkeypatch)
        assert res["success"] is True
        assert "indirildi" in res["message"]
        assert res["replaced"] == [
            (_BASE + ".new.download", _BASE + ".new"),
        ]
    finally:
        from pathlib import Path
        for name in (_BASE, _BASE + ".new"):
            try:
                Path(name).unlink()
            except FileNotFoundError:
                pass


def test_apply_inplace_install_failure(monkeypatch):
    with open(_BASE, "w") as fh:
        fh.write("old")
    try:
        monkeypatch.setattr("src.update_checker.sys.platform", "linux", raising=False)
        res = _run_update(monkeypatch, install_error=OSError("permission denied"))
        assert res["success"] is False
        assert "kurulamadı" in res["message"]
        assert "permission denied" in res["message"]
    finally:
        from pathlib import Path
        for name in (_BASE, _BASE + ".pending"):
            try:
                Path(name).unlink()
            except FileNotFoundError:
                pass

def test_apply_update_reports_progress(monkeypatch):
    """apply_update progress callback'ine indirilen/toplam değerleri iletilir."""
    results = {}
    progress = []

    def on_done(success, message):
        results["success"] = success
        results["message"] = message

    class SyncThread:
        def __init__(self, target=None, daemon=None):
            self.target = target

        def start(self):
            if self.target:
                self.target()

    monkeypatch.setattr("src.update_checker.threading.Thread", SyncThread)

    def fake_download(url, dest, timeout=600, on_progress=None, **kwargs):
        if on_progress is not None:
            on_progress(5, 10)
        with open(dest, "wb") as fh:
            fh.write(b"x")

    monkeypatch.setattr("src.update_checker._download_file", fake_download)
    monkeypatch.setattr("src.update_checker._verify_sha256", lambda path, url, should_cancel=None: None)
    monkeypatch.setattr("src.update_checker._verify_signature", lambda path, url, should_cancel=None: None)
    monkeypatch.setattr("src.update_checker.preferred_asset_url", lambda info: "https://x/app.AppImage")
    monkeypatch.setattr("src.update_checker.installed_package_type", lambda: "generic")
    monkeypatch.setattr("src.update_checker.is_appimage", lambda: True)
    monkeypatch.setattr("src.update_checker.appimage_path", lambda: _BASE)
    monkeypatch.setattr("src.update_checker.os.replace", lambda *a, **k: None)
    monkeypatch.setattr("src.update_checker.os.remove", lambda *a, **k: None)

    checker = update_checker.UpdateChecker(parent=None)

    def on_progress(downloaded, total):
        progress.append((downloaded, total))

    checker.apply_update(
        {"asset_url": "https://x/app.AppImage", "sha256_url": "https://x/app.sha256"},
        on_done=on_done,
        on_progress=on_progress,
    )
    assert results.get("success") is True
    assert progress == [(5, 10)]



def test_apply_update_cancellation_removes_partial_and_temp_files(monkeypatch, tmp_path):
    """İptal edilen güncelleme kısmi ve geçici dosyaları temizlemeli."""
    current = tmp_path / "old.AppImage"
    current.write_text("old")
    base = str(current)
    monkeypatch.setattr("src.update_checker.appimage_path", lambda: base)

    results = {}

    def on_done(success, message):
        results["success"] = success
        results["message"] = message

    class SyncThread:
        def __init__(self, target=None, daemon=None):
            self.target = target

        def start(self):
            if self.target:
                self.target()

    monkeypatch.setattr("src.update_checker.threading.Thread", SyncThread)

    def fake_download(url, dest, timeout=600, on_progress=None, should_cancel=None, **kwargs):
        partial = dest + ".part"
        with open(dest, "wb") as fh:
            fh.write(b"partial")
        with open(partial, "wb") as fh:
            fh.write(b"partial")
        if should_cancel is not None and should_cancel():
            raise RuntimeError("Güncelleme iptal edildi.")

    monkeypatch.setattr("src.update_checker._download_file", fake_download)
    monkeypatch.setattr("src.update_checker._verify_sha256", lambda path, url, should_cancel=None: None)
    monkeypatch.setattr("src.update_checker._verify_signature", lambda path, url, should_cancel=None: None)
    monkeypatch.setattr("src.update_checker.preferred_asset_url", lambda info: "https://x/app.AppImage")
    monkeypatch.setattr("src.update_checker.installed_package_type", lambda: "generic")
    monkeypatch.setattr("src.update_checker.is_appimage", lambda: True)

    checker = update_checker.UpdateChecker(parent=None)
    checker.apply_update(
        {"asset_url": "https://x/app.AppImage", "sha256_url": "https://x/app.sha256"},
        on_done=on_done,
        should_cancel=lambda: True,
    )

    assert results.get("success") is False
    assert results.get("message") == "Güncelleme iptal edildi."
    assert not (tmp_path / "old.AppImage.new.download").exists()
    assert not (tmp_path / "old.AppImage.new.download.part").exists()
    assert not (tmp_path / "old.AppImage.new").exists()

def test_apply_update_cancel_during_sha256_reports_cancelled(monkeypatch, tmp_path):
    """SHA-256 sırasında iptal edilirse mesaj iptal olmalı ve dosyalar temizlenmeli."""
    current = tmp_path / "old.AppImage"
    current.write_text("old")
    base = str(current)
    monkeypatch.setattr("src.update_checker.appimage_path", lambda: base)

    results = {}

    class SyncThread:
        def __init__(self, target=None, daemon=None):
            self.target = target
        def start(self):
            if self.target:
                self.target()

    monkeypatch.setattr("src.update_checker.threading.Thread", SyncThread)
    monkeypatch.setattr(
        "src.update_checker._download_file",
        lambda url, dest, timeout=600, on_progress=None, should_cancel=None, **kw: open(dest, "wb").write(b"x"),
    )

    def fake_sha(path, url, should_cancel=None):
        # simulate cancellation detected during verification
        raise RuntimeError("Güncelleme iptal edildi.")

    monkeypatch.setattr("src.update_checker._verify_sha256", fake_sha)
    monkeypatch.setattr("src.update_checker._verify_signature", lambda *a, **k: None)
    monkeypatch.setattr("src.update_checker.preferred_asset_url", lambda info: "https://x/app.AppImage")
    monkeypatch.setattr("src.update_checker.installed_package_type", lambda: "generic")
    monkeypatch.setattr("src.update_checker.is_appimage", lambda: True)

    checker = update_checker.UpdateChecker(parent=None)
    checker.apply_update(
        {"asset_url": "https://x/app.AppImage", "sha256_url": "https://x/app.sha256"},
        on_done=lambda ok, msg: results.update(ok=ok, msg=msg),
        should_cancel=lambda: True,
    )
    assert results["ok"] is False
    assert results["msg"] == "Güncelleme iptal edildi."
    assert not (tmp_path / "old.AppImage.new.download").exists()
    assert not (tmp_path / "old.AppImage.new").exists()


def test_apply_update_cancel_during_signature_reports_cancelled(monkeypatch, tmp_path):
    """İmza doğrulama sırasında iptal edilirse mesaj iptal olmalı ve dosyalar temizlenmeli."""
    current = tmp_path / "old.AppImage"
    current.write_text("old")
    base = str(current)
    monkeypatch.setattr("src.update_checker.appimage_path", lambda: base)

    results = {}

    class SyncThread:
        def __init__(self, target=None, daemon=None):
            self.target = target
        def start(self):
            if self.target:
                self.target()

    monkeypatch.setattr("src.update_checker.threading.Thread", SyncThread)
    monkeypatch.setattr(
        "src.update_checker._download_file",
        lambda url, dest, timeout=600, on_progress=None, should_cancel=None, **kw: open(dest, "wb").write(b"x"),
    )
    monkeypatch.setattr("src.update_checker._verify_sha256", lambda *a, **k: None)

    def fake_sig(path, url, should_cancel=None):
        raise RuntimeError("Güncelleme iptal edildi.")

    monkeypatch.setattr("src.update_checker._verify_signature", fake_sig)
    monkeypatch.setattr("src.update_checker.preferred_asset_url", lambda info: "https://x/app.AppImage")
    monkeypatch.setattr("src.update_checker.installed_package_type", lambda: "generic")
    monkeypatch.setattr("src.update_checker.is_appimage", lambda: True)

    checker = update_checker.UpdateChecker(parent=None)
    checker.apply_update(
        {"asset_url": "https://x/app.AppImage", "sha256_url": "https://x/app.sha256"},
        on_done=lambda ok, msg: results.update(ok=ok, msg=msg),
        should_cancel=lambda: True,
    )
    assert results["ok"] is False
    assert results["msg"] == "Güncelleme iptal edildi."
    assert not (tmp_path / "old.AppImage.new.download").exists()
    assert not (tmp_path / "old.AppImage.new").exists()


def test_apply_update_cancel_during_install_reports_cancelled(monkeypatch, tmp_path):
    """Kurulum sırasında iptal edilirse mesaj iptal olmalı ve geçici dosyalar temizlenmeli."""
    current = tmp_path / "old.AppImage"
    current.write_text("old")
    base = str(current)
    monkeypatch.setattr("src.update_checker.appimage_path", lambda: base)

    results = {}

    class SyncThread:
        def __init__(self, target=None, daemon=None):
            self.target = target
        def start(self):
            if self.target:
                self.target()

    monkeypatch.setattr("src.update_checker.threading.Thread", SyncThread)
    monkeypatch.setattr(
        "src.update_checker._download_file",
        lambda url, dest, timeout=600, on_progress=None, should_cancel=None, **kw: open(dest, "wb").write(b"x"),
    )
    monkeypatch.setattr("src.update_checker._verify_sha256", lambda *a, **k: None)
    monkeypatch.setattr("src.update_checker._verify_signature", lambda *a, **k: None)
    monkeypatch.setattr("src.update_checker.preferred_asset_url", lambda info: "https://x/app.AppImage")
    monkeypatch.setattr("src.update_checker.installed_package_type", lambda: "generic")
    monkeypatch.setattr("src.update_checker.is_appimage", lambda: True)

    def fake_install(tmp_output, current_path, should_cancel=None):
        raise RuntimeError("Güncelleme iptal edildi.")

    monkeypatch.setattr("src.update_checker._install_in_place", fake_install)

    checker = update_checker.UpdateChecker(parent=None)
    checker.apply_update(
        {"asset_url": "https://x/app.AppImage", "sha256_url": "https://x/app.sha256"},
        on_done=lambda ok, msg: results.update(ok=ok, msg=msg),
        should_cancel=lambda: True,
    )
    assert results["ok"] is False
    assert results["msg"] == "Güncelleme iptal edildi."
    assert not (tmp_path / "old.AppImage.new.download").exists()
    assert not (tmp_path / "old.AppImage.new").exists()
