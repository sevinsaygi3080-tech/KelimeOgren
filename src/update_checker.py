"""Kelime Öğren - uygulama içi güncelleme denetleyicisi.

Yayınlanan ``.zsync`` varlığını kullanarak en son sürümü denetler ve
mümkün olduğunda ``zsync`` ile fark tabanlı (delta) güncelleme uygular.
Ağ ve alt süreç hataları sessizce ele alınır; uygulama çalışmaya devam eder.
"""

import hashlib
import json
import os
import shutil
import subprocess
import sys
import threading
import urllib.parse
import urllib.request
import webbrowser
from typing import Callable, Dict, Optional

from .common import logger

GITHUB_OWNER = "sevinsaygi3080-tech"
GITHUB_REPO = "KelimeOgren"
RELEASES_API = "https://api.github.com/repos/%s/%s/releases/latest" % (GITHUB_OWNER, GITHUB_REPO)


def current_version() -> str:
    from . import __version__

    return __version__


def _parse_version(value: str):
    value = (value or "").strip().lstrip("vV")
    parts = []
    for chunk in value.split("."):
        digits = ""
        for ch in chunk:
            if ch.isdigit():
                digits += ch
            else:
                break
        parts.append(int(digits) if digits else 0)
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


def _download_file(url: str, dest: str, timeout: int = 600):
    with _open_url(url, timeout=timeout) as response, open(dest, "wb") as fh:
        shutil.copyfileobj(response, fh)


def _resolve_redirect(url: str, timeout: int = 30) -> str:
    """GitHub varlık yönlendirmesini izleyip son URL'yi döndürür."""
    try:
        with _open_url(url, timeout=timeout, headers={"Range": "bytes=0-0"}) as response:
            return response.geturl() or url
    except Exception:
        return url


def _has_content(path: str) -> bool:
    return os.path.exists(path) and os.path.getsize(path) > 0


def _parse_sha256(text: str) -> str:
    parts = (text or "").split()
    if not parts or len(parts[0]) != 64 or any(c not in "0123456789abcdefABCDEF" for c in parts[0]):
        raise ValueError("SHA-256 dosyası geçersiz")
    return parts[0].lower()


def _file_sha256(path: str) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _rewrite_control_url(path: str, target_url: str) -> None:
    """Kontrol dosyasındaki URL: satırını tam hedef adresle değiştirir."""
    with open(path, "rb") as fh:
        data = fh.read()
    lines = data.splitlines(keepends=True)
    for i, line in enumerate(lines):
        if line.startswith(b"URL:"):
            newline = b"\r\n" if line.endswith(b"\r\n") else b"\n"
            lines[i] = b"URL: " + target_url.encode("utf-8") + newline
            break
        if not line.strip():
            break
    with open(path, "wb") as fh:
        fh.writelines(lines)


def _verify_sha256(path: str, sha256_url: Optional[str]) -> None:
    if not sha256_url:
        raise ValueError("Yayınlanan .sha256 dosyası bulunamadı")
    with _open_url(sha256_url, timeout=30) as response:
        expected = _parse_sha256(response.read().decode("utf-8", "replace"))
    actual = _file_sha256(path)
    if actual != expected:
        raise ValueError("SHA-256 eşleşmiyor: beklenen %s, bulunan %s" % (expected, actual))


def fetch_latest_release(timeout: int = 15) -> Dict:
    with _open_url(RELEASES_API, timeout=timeout) as response:
        data = json.load(response)

    assets = data.get("assets") or []
    zsync_asset = next((a for a in assets if (a.get("name") or "").endswith(".zsync")), None)
    appimage_asset = next((a for a in assets if (a.get("name") or "").endswith(".AppImage")), None)
    sha256_asset = next(
        (
            a
            for a in assets
            if (a.get("name") or "").endswith(".sha256")
            and not (a.get("name") or "").endswith(".deb.sha256")
        ),
        None,
    )

    return {
        "tag": data.get("tag_name") or "",
        "name": data.get("name") or "",
        "body": data.get("body") or "",
        "html_url": data.get("html_url") or "",
        "zsync_url": (zsync_asset or {}).get("browser_download_url"),
        "zsync_name": (zsync_asset or {}).get("name"),
        "appimage_url": (appimage_asset or {}).get("browser_download_url"),
        "appimage_name": (appimage_asset or {}).get("name"),
        "sha256_url": (sha256_asset or {}).get("browser_download_url"),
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
                pass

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

    def apply_delta_update(self, info: Dict, on_done: Optional[Callable[[bool, str], None]] = None):
        """zsync ile fark tabanlı güncelleme dener; sonuç on_done ile bildirilir."""
        if not is_appimage():
            self._finish(on_done, False, "Uygulama AppImage olarak çalışmıyor; elle indirme gerekir.")
            return
        zsync_url = info.get("zsync_url")
        if not zsync_url:
            self._finish(on_done, False, "Yayınlanan .zsync dosyası bulunamadı.")
            return
        zsync_bin = shutil.which("zsync")
        if not zsync_bin:
            self._finish(on_done, False, "zsync komutu bulunamadı. Lütfen AppImageUpdate/zsync kurun.")
            return

        def worker():
            success = False
            message = ""
            current = appimage_path()
            output = (current or "KelimeOgren.AppImage") + ".new"
            tmp_output = output + ".download"
            control = output + ".zsync"
            sha256_url = info.get("sha256_url")
            appimage_url = info.get("appimage_url")
            if not appimage_url and zsync_url.endswith(".zsync"):
                appimage_url = zsync_url[:-len(".zsync")]
            cleanup_paths = (output, tmp_output, tmp_output + ".part", control)
            for path in cleanup_paths:
                try:
                    if os.path.exists(path):
                        os.remove(path)
                except OSError:
                    pass
            try:
                # zsync 0.6.2 HTTPS yönlendirmelerini izleyemez. Kontrol
                # dosyasını ve hedef URL'yi urllib ile önce çöz.
                _download_file(zsync_url, control, timeout=60)
                target_url = _resolve_redirect(appimage_url) if appimage_url else zsync_url
                if appimage_url:
                    _rewrite_control_url(control, target_url)
                out_dir = os.path.dirname(os.path.abspath(output))
                proc = subprocess.run(
                    [zsync_bin, "-i", current, "-u", target_url, "-o", tmp_output, control],
                    capture_output=True, text=True, timeout=600,
                    cwd=out_dir,
                )
                if proc.returncode == 0 and _has_content(tmp_output):
                    success = True
                    message = "Güncelleme indirildi: %s" % output
                else:
                    err = (proc.stderr or proc.stdout or "").strip()
                    if appimage_url:
                        try:
                            _download_file(appimage_url, tmp_output, timeout=600)
                            if not _has_content(tmp_output):
                                raise OSError("indirilen dosya boş veya eksik")
                            success = True
                            message = "Güncelleme indirildi (tam indirme): %s" % output
                        except Exception as fallback_exc:
                            err = "%s; tam indirme hatası: %s" % (err or "bilinmeyen hata", fallback_exc)
                    if not success:
                        message = "Delta güncelleme başarısız: %s" % (err or "bilinmeyen hata")
                if success:
                    try:
                        _verify_sha256(tmp_output, sha256_url)
                    except Exception as verify_exc:
                        success = False
                        message = "Güncelleme doğrulanamadı: %s" % verify_exc
                    else:
                        try:
                            os.chmod(tmp_output, 0o755)
                        except OSError:
                            pass
                        try:
                            os.replace(tmp_output, output)
                        except OSError as move_exc:
                            success = False
                            message = "Güncelleme taşınamadı: %s" % move_exc
            except Exception as exc:
                logger.warning("Delta güncelleme hatası: %s", exc)
                success = False
                message = "Delta güncelleme hatası: %s" % exc
            finally:
                for path in cleanup_paths[1:]:
                    try:
                        if os.path.exists(path):
                            os.remove(path)
                    except OSError:
                        pass
                if not success:
                    try:
                        if os.path.exists(output):
                            os.remove(output)
                    except OSError:
                        pass

            self._finish(on_done, success, message)

        threading.Thread(target=worker, daemon=True).start()

    @staticmethod
    def open_release_page(info: Dict):
        url = info.get("html_url")
        if url:
            try:
                webbrowser.open(url)
            except Exception as exc:
                logger.warning("Tarayıcı açılamadı: %s", exc)
