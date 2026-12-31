"""Kelime Öğren - uygulama içi güncelleme denetleyicisi.

En son sürümü denetler ve yayın varlığını HTTPS üzerinden indirir;
SHA-256 ile doğrular ve atomik taşıma uygular.
Ağ hataları sessizce ele alınır; uygulama çalışmaya devam eder.
"""

import base64
import hashlib
import json
import re
import os
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import webbrowser
from typing import Callable, Dict, Optional

from .common import logger

# Yayın imzasını doğrulamak için gömülü Ed25519 açık anahtar.
_UPDATE_SIGNING_PUBLIC_KEY = base64.b64decode("KgCitX5j65fMqfEK5o3CRajKTSbh2H21v5XaSbZbvXQ=")

GITHUB_OWNER = "sevinsaygi3080-tech"
GITHUB_REPO = "KelimeOgren"
RELEASES_API = "https://api.github.com/repos/%s/%s/releases/latest" % (GITHUB_OWNER, GITHUB_REPO)


def current_version() -> str:
    from . import __version__

    return __version__


def _parse_version(value: str):
    digits = re.findall(r"\d+", value or "")
    parts = [int(x) for x in digits[:3]]
    while len(parts) < 3:
        parts.append(0)
    return tuple(parts[:3])


def is_newer(latest: str, current: str) -> bool:
    return _parse_version(latest) > _parse_version(current)


def appimage_path() -> Optional[str]:
    path = os.environ.get("APPIMAGE") or sys.executable or ""
    return path if path.lower().endswith(".appimage") else None


def is_appimage() -> bool:
    return appimage_path() is not None


def installed_package_type() -> str:
    """Çalışma ortamının paket türünü döndürür: appimage, deb, windows veya generic."""
    if is_appimage():
        return "appimage"
    if sys.platform.startswith("linux") and os.path.exists("/etc/debian_version"):
        return "deb"
    if sys.platform.startswith("win"):
        return "windows"
    return "generic"


def preferred_asset_url(info: Dict) -> Optional[str]:
    """Platforma uygun yayın varlığının indirme adresini döndürür."""
    kind = installed_package_type()
    if kind == "deb":
        return info.get("deb_url") or info.get("appimage_url")
    if kind == "windows":
        return info.get("windows_url")
    return info.get("appimage_url") or info.get("deb_url") or info.get("windows_url")


def _require_https(url: str) -> str:
    parsed = urllib.parse.urlsplit(url or "")
    if parsed.scheme.lower() != "https" or not parsed.netloc:
        raise ValueError("Yalnızca HTTPS adresine izin verilir: %r" % (url,))
    return url


class _HttpsOnlyRedirectHandler(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        target = urllib.parse.urljoin(req.full_url, newurl)
        _require_https(target)
        return super().redirect_request(req, fp, code, msg, headers, target)


_URL_OPENER = urllib.request.build_opener(_HttpsOnlyRedirectHandler())


def _open_url(url: str, timeout: int, headers: Optional[Dict[str, str]] = None):
    all_headers = {"User-Agent": "KelimeOgren/%s" % current_version()}
    if headers:
        all_headers.update(headers)
    request = urllib.request.Request(_require_https(url), headers=all_headers)
    return _URL_OPENER.open(request, timeout=timeout)


def _download_file(url: str, dest: str, timeout: int = 600,
                   on_progress=None, progress_callback=None, should_cancel=None):
    """URL'den dosya indirir; ilerleme callback'ine (indirilen, toplam) bildirir."""
    on_progress = on_progress or progress_callback
    tmp_dest = dest + ".part"

    def check_cancelled():
        if should_cancel is not None and should_cancel():
            raise RuntimeError("Güncelleme iptal edildi.")

    try:
        with _open_url(url, timeout=timeout) as response, open(tmp_dest, "wb") as fh:
            headers = getattr(response, "headers", None)
            if headers is not None and hasattr(headers, "get"):
                total = int(headers.get("Content-Length") or headers.get("content-length") or 0)
            elif hasattr(response, "getheader"):
                total = int(response.getheader("Content-Length") or 0)
            else:
                total = 0
            downloaded = 0
            while True:
                check_cancelled()
                chunk = response.read(1024 * 1024)
                if not chunk:
                    break
                fh.write(chunk)
                downloaded += len(chunk)
                if on_progress is not None:
                    try:
                        on_progress(downloaded, total)
                    except Exception as exc:
                        # Only ignore Tkinter errors from a closed window; real errors propagate.
                        if type(exc).__name__ != "TclError":
                            raise
        os.replace(tmp_dest, dest)
    except Exception:
        try:
            if os.path.exists(tmp_dest):
                os.remove(tmp_dest)
        except OSError:
            pass  # ignore intentionally
        raise


def _parse_sha256(text: str) -> str:
    parts = (text or "").split()
    if not parts or len(parts[0]) != 64 or any(c not in "0123456789abcdefABCDEF" for c in parts[0]):
        raise ValueError("SHA-256 dosyası geçersiz")
    return parts[0].lower()

def _file_sha256(path: str, should_cancel=None) -> str:
    digest = hashlib.sha256()

    def check_cancelled():
        if should_cancel is not None and should_cancel():
            raise RuntimeError("Güncelleme iptal edildi.")

    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            check_cancelled()
            digest.update(chunk)
    return digest.hexdigest()


def _verify_sha256(path: str, sha256_url: Optional[str], should_cancel=None) -> None:
    if not sha256_url:
        raise ValueError("Yayınlanan .sha256 dosyası bulunamadı")

    def check_cancelled():
        if should_cancel is not None and should_cancel():
            raise RuntimeError("Güncelleme iptal edildi.")

    check_cancelled()
    with _open_url(sha256_url, timeout=30) as response:
        expected = _parse_sha256(response.read().decode("utf-8", "replace"))
    check_cancelled()
    actual = _file_sha256(path, should_cancel=should_cancel)
    if actual != expected:
        raise ValueError("SHA-256 eşleşmiyor: beklenen %s, bulunan %s" % (expected, actual))


def _verify_signature(path: str, signature_url: Optional[str], should_cancel=None) -> None:
    if not signature_url:
        raise ValueError("Yayınlanan imza dosyası bulunamadı")

    def check_cancelled():
        if should_cancel is not None and should_cancel():
            raise RuntimeError("Güncelleme iptal edildi.")

    check_cancelled()
    with _open_url(signature_url, timeout=30) as response:
        signature = response.read()
    check_cancelled()
    if len(signature) != 64:
        raise ValueError("İmza dosyası geçersiz")
    with open(path, "rb") as fh:
        payload = fh.read()
    try:
        from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

        Ed25519PublicKey.from_public_bytes(_UPDATE_SIGNING_PUBLIC_KEY).verify(signature, payload)
    except Exception as exc:
        raise ValueError("İmza doğrulanamadı: %s" % exc)


def _can_install_in_place(current: str) -> bool:
    return (
        bool(current)
        and not sys.platform.startswith("win")
        and os.path.isfile(current)
        and not current.lower().endswith((".py", "python", "python3"))
    )


def _install_in_place(tmp_output: str, current: str, should_cancel=None):
    """Yeni sürümü yerinde kurar; (başarı, mesaj) döner."""
    def check_cancelled():
        if should_cancel is not None and should_cancel():
            raise RuntimeError("Güncelleme iptal edildi.")

    old_path = current + ".old"
    check_cancelled()
    try:
        if os.path.exists(old_path):
            os.remove(old_path)
        check_cancelled()
        os.replace(current, old_path)
        check_cancelled()
        os.replace(tmp_output, current)
    except OSError as exc:
        try:
            if (not os.path.exists(current)
                    and os.path.exists(old_path)):
                os.replace(old_path, current)
        except OSError:
            pass  # ignore intentionally
        return False, "Güncelleme kurulamadı: %s" % exc
    try:
        with open(current + ".pending", "w"):
            pass
    except OSError:
        pass  # ignore intentionally
    return True, "Güncelleme kuruldu: %s" % current


def finish_windows_update(current: str, timeout: float = 30.0) -> bool:
    """Çalışan .new dosyasını mevcut exe'nin yerine koyar ve yeni sürümü başlatır.

    Yardımcı süreç (.new dosyası) olarak çalışır. Eski süreç kapanana kadar
    yeniden adlandırmayı yeniden dener.
    """
    deadline = time.time() + timeout
    while True:
        ok, _ = _install_in_place(sys.executable, current)
        if ok:
            break
        if time.time() >= deadline:
            return False
        time.sleep(0.5)
    try:
        subprocess.Popen([current], close_fds=True)  # nosec B603
    except OSError:
        return False
    return True


def _rollback_to_previous(current: Optional[str] = None) -> bool:
    """Önceki sürüme geri döner (.old varsa)."""
    if not current:
        current = appimage_path() or sys.executable or ""
    if not current:
        return False
    old_path = current + ".old"
    if not os.path.exists(old_path):
        return False
    global _rollback_occurred
    try:
        os.replace(old_path, current)
    except OSError:
        return False
    _rollback_occurred = True
    try:
        if os.path.exists(current + ".pending"):
            os.remove(current + ".pending")
    except OSError:
        pass  # ignore intentionally
    return True


_rollback_occurred = False


def rollback_did_occur() -> bool:
    return _rollback_occurred


def _smoke_test(path: str) -> bool:
    """Verilen çalıştırılabilirin `--version` çıktısının uygulama sürümüyle eşleştiğini denetler."""
    if not os.path.exists(path) or os.path.getsize(path) <= 0:
        return False
    try:
        result = subprocess.run(
            [path, "--version"],
            capture_output=True,
            text=True,
            timeout=30,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired):
        return False
    if getattr(result, "returncode", 1) != 0:
        return False
    printed = _parse_version(getattr(result, "stdout", ""))
    return printed == _parse_version(current_version())


def startup_health_check() -> bool:
    """Açılış anı sağlık kontrolü: bekleyen güncelleme varsa smoke test eder."""
    global _rollback_occurred
    _rollback_occurred = False
    current = appimage_path() or sys.executable or ""
    if not current:
        return True
    pending = current + ".pending"
    old_path = current + ".old"
    if os.path.exists(pending):
        if not _smoke_test(current):
            return _rollback_to_previous(current)
        # Başarılı: işaretleyicileri ve yedeği temizle.
        for marker in (pending, old_path):
            try:
                if os.path.exists(marker):
                    os.remove(marker)
            except OSError:
                pass  # ignore intentionally
        return True
    if os.path.exists(old_path):
        # Güncelleme başarılı; eski sürümü temizle.
        try:
            os.remove(old_path)
        except OSError:
            pass  # ignore intentionally
    return True


def fetch_latest_release(timeout: int = 15) -> Dict:
    with _open_url(RELEASES_API, timeout=timeout) as response:
        data = json.load(response)

    assets = data.get("assets") or []
    appimage_asset = next((a for a in assets if (a.get("name") or "").endswith(".AppImage")), None)
    deb_asset = next((a for a in assets if (a.get("name") or "").endswith(".deb")), None)
    windows_asset = next(
        (a for a in assets if (a.get("name") or "").lower() == "kelimeogren.exe"),
        None,
    )
    if windows_asset is None:
        windows_asset = next(
            (a for a in assets if (a.get("name") or "").lower().endswith((".exe", ".msi"))),
            None,
        )
    sha256_asset = next(
        (
            a
            for a in assets
            if (a.get("name") or "").endswith(".sha256")
            and not (a.get("name") or "").endswith(".deb.sha256")
        ),
        None,
    )
    deb_sha256_asset = next(
        (a for a in assets if (a.get("name") or "").endswith(".deb.sha256")),
        None,
    )
    windows_sha256_asset = None
    if windows_asset:
        windows_name = windows_asset.get("name") or ""
        windows_sha256_asset = next(
            (a for a in assets if (a.get("name") or "") == windows_name + ".sha256"),
            None,
        )

    return {
        "tag": data.get("tag_name") or "",
        "name": data.get("name") or "",
        "body": data.get("body") or "",
        "html_url": data.get("html_url") or "",
        "appimage_url": (appimage_asset or {}).get("browser_download_url"),
        "appimage_name": (appimage_asset or {}).get("name"),
        "deb_url": (deb_asset or {}).get("browser_download_url"),
        "deb_name": (deb_asset or {}).get("name"),
        "windows_url": (windows_asset or {}).get("browser_download_url"),
        "windows_name": (windows_asset or {}).get("name"),
        "sha256_url": (sha256_asset or {}).get("browser_download_url"),
        "deb_sha256_url": (deb_sha256_asset or {}).get("browser_download_url"),
        "windows_sha256_url": (windows_sha256_asset or {}).get("browser_download_url"),
    }


class UpdateChecker:
    """GitHub en son sürümü denetler ve isteğe bağlı delta güncelleme uygular."""

    def __init__(self, parent=None):
        self.parent = parent

    def _notify(self, callback, *args):
        try:
            if self.parent is not None and hasattr(self.parent, "after"):
                self.parent.after(0, lambda a=args: callback(*a))
            else:
                callback(*args)
        except Exception:
            try:
                callback(*args)
            except Exception:
                pass  # ignore intentionally

    def _finish(self, on_done, success, message):
        if on_done is None:
            return
        self._notify(on_done, success, message)

    def check_async(self, callback: Callable[[Dict], None]):
        def worker():
            try:
                info = fetch_latest_release()
                result = {
                    "ok": True,
                    "available": is_newer(info.get("tag", ""), current_version()),
                    "info": info,
                    "current": current_version(),
                }
            except Exception as exc:
                logger.warning("Güncelleme denetimi başarısız: %s", exc)
                result = {"ok": False, "error": str(exc)}
            self._notify(callback, result)

        threading.Thread(target=worker, daemon=True).start()

    def apply_update(self, info: Dict, on_done: Optional[Callable[[bool, str], None]] = None,
                     on_progress: Optional[Callable[[int, int], None]] = None,
                     progress_callback: Optional[Callable[[int, int], None]] = None,
                     should_cancel: Optional[Callable[[], bool]] = None):
        """Yayın varlığını HTTPS üzerinden indirir, SHA-256 ile doğrular ve atomik taşır."""
        on_progress = on_progress or progress_callback
        asset_url = preferred_asset_url(info)
        if not asset_url:
            self._finish(on_done, False, "Yayınlanan güncelleme varlığı bulunamadı.")
            return

        kind = installed_package_type()
        if kind == "deb":
            sha256_url = info.get("deb_sha256_url") or info.get("sha256_url")
        elif kind == "windows":
            sha256_url = info.get("windows_sha256_url") or info.get("sha256_url")
        else:
            sha256_url = info.get("sha256_url")

        signature_url = info.get("signature_url") or info.get("sig_url")
        if not signature_url:
            signature_url = asset_url + ".sig"

        current = appimage_path()
        if not current:
            current = sys.executable or ""
        if not current or current.lower().endswith((".py", "python", "python3")):
            try:
                name = urllib.parse.urlsplit(asset_url).path.rsplit("/", 1)[-1]
            except Exception:
                name = ""
            current = name or "KelimeOgren-update"
        output = current + ".new"
        tmp_output = output + ".download"
        cleanup_paths = (output, tmp_output, tmp_output + ".part")

        def worker():
            success = False
            message = ""
            for path in cleanup_paths:
                try:
                    if os.path.exists(path):
                        os.remove(path)
                except OSError:
                    pass  # ignore intentionally
            def check_cancelled():
                if should_cancel is not None and should_cancel():
                    raise RuntimeError("Güncelleme iptal edildi.")

            try:
                _download_file(
                    asset_url, tmp_output, timeout=600,
                    on_progress=(lambda d, t: self._notify(on_progress, d, t)) if on_progress else None,
                    should_cancel=should_cancel,
                )
                if not (os.path.exists(tmp_output) and os.path.getsize(tmp_output) > 0):
                    raise OSError("indirilen dosya boş veya eksik")
                check_cancelled()
                try:
                    _verify_sha256(tmp_output, sha256_url, should_cancel=should_cancel)
                except Exception as sha_exc:
                    if not (isinstance(sha_exc, RuntimeError) and "iptal" in str(sha_exc)):
                        message = "Güncelleme doğrulanamadı (SHA-256): %s" % sha_exc
                    raise
                check_cancelled()
                try:
                    _verify_signature(tmp_output, signature_url, should_cancel=should_cancel)
                except Exception as sig_exc:
                    if not (isinstance(sig_exc, RuntimeError) and "iptal" in str(sig_exc)):
                        message = "Güncelleme doğrulanamadı (imza): %s" % sig_exc
                    raise
                try:
                    os.chmod(tmp_output, 0o700)
                except OSError:
                    pass  # ignore intentionally
                check_cancelled()
                can_install = _can_install_in_place(current)
                if can_install:
                    ok, msg = _install_in_place(tmp_output, current, should_cancel=should_cancel)
                else:
                    try:
                        os.replace(tmp_output, output)
                        ok, msg = True, "Güncelleme indirildi: %s" % output
                    except OSError as move_exc:
                        ok, msg = False, "Güncelleme taşınamadı: %s" % move_exc
                if ok:
                    success = True
                    message = msg
                else:
                    message = msg
            except Exception as exc:
                if isinstance(exc, RuntimeError) and "iptal" in str(exc):
                    message = "Güncelleme iptal edildi."
                elif not message:
                    logger.warning("Güncelleme hatası: %s", exc)
                    if isinstance(exc, PermissionError):
                        message = "Güncelleme klasörüne yazılamıyor (yönetici izni gerekebilir): %s" % exc
                    elif isinstance(exc, (urllib.error.URLError, TimeoutError, ConnectionError)):
                        message = "Ağ hatası: %s" % exc
                    else:
                        message = "Güncelleme indirme hatası: %s" % exc
            finally:
                cleanup_now = [tmp_output, tmp_output + ".part"]
                if not success:
                    cleanup_now.append(output)
                for path in cleanup_now:
                    try:
                        if os.path.exists(path):
                            os.remove(path)
                    except OSError:
                        pass  # ignore intentionally

            self._finish(on_done, success, message)

        threading.Thread(target=worker, daemon=True).start()

    @staticmethod
    def _open_in_browser(url: Optional[str]) -> None:
        if url:
            try:
                webbrowser.open(url)
            except Exception as exc:
                logger.warning("Tarayıcı açılamadı: %s", exc)

    @staticmethod
    def open_release_page(info: Dict):
        UpdateChecker._open_in_browser(info.get("html_url"))

    @staticmethod
    def open_download_page(info: Dict):
        UpdateChecker._open_in_browser(preferred_asset_url(info) or info.get("html_url"))
