"""Kelime Öğren - uygulama içi güncelleme denetleyicisi.

Yayınlanan ``.zsync`` varlığını kullanarak en son sürümü denetler ve
mümkün olduğunda ``zsync`` ile fark tabanlı (delta) güncelleme uygular.
Ağ ve alt süreç hataları sessizce ele alınır; uygulama çalışmaya devam eder.
"""

import json
import os
import shutil
import subprocess
import sys
import threading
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


def fetch_latest_release(timeout: int = 15) -> Dict:
    req = urllib.request.Request(
        RELEASES_API, headers={"User-Agent": "KelimeOgren/%s" % current_version()}
    )
    with urllib.request.urlopen(req, timeout=timeout) as response:
        data = json.load(response)

    assets = data.get("assets") or []
    zsync_asset = next((a for a in assets if (a.get("name") or "").endswith(".zsync")), None)
    appimage_asset = next((a for a in assets if (a.get("name") or "").endswith(".AppImage")), None)

    return {
        "tag": data.get("tag_name") or "",
        "name": data.get("name") or "",
        "body": data.get("body") or "",
        "html_url": data.get("html_url") or "",
        "zsync_url": (zsync_asset or {}).get("browser_download_url"),
        "zsync_name": (zsync_asset or {}).get("name"),
        "appimage_url": (appimage_asset or {}).get("browser_download_url"),
        "appimage_name": (appimage_asset or {}).get("name"),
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

    def apply_delta_update(self, info: Dict, on_done: Optional[Callable[[bool, str], None]] = None,
                          progress_cb: Optional[Callable[[str], None]] = None):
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
            try:
                if os.path.exists(output):
                    os.remove(output)
            except OSError:
                pass
            try:
                proc = subprocess.Popen(
                    [zsync_bin, "-i", current, "-o", output, zsync_url],
                    stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                )
                collected = []
                if proc.stdout is not None:
                    for line in proc.stdout:
                        line = line.rstrip("\r\n")
                        if not line:
                            continue
                        collected.append(line)
                        if progress_cb is not None:
                            self._notify(progress_cb, line)
                proc.wait(timeout=600)
                if proc.returncode == 0 and os.path.exists(output) and os.path.getsize(output) > 0:
                    try:
                        os.chmod(output, 0o755)
                    except OSError:
                        pass
                    success = True
                    message = "Güncelleme indirildi: %s" % output
                else:
                    try:
                        if os.path.exists(output):
                            os.remove(output)
                    except OSError:
                        pass
                    message = "Delta güncelleme başarısız: %s" % ("\n".join(collected).strip() or "bilinmeyen hata")
            except Exception as exc:
                logger.warning("Delta güncelleme hatası: %s", exc)
                try:
                    if os.path.exists(output):
                        os.remove(output)
                except OSError:
                    pass
                message = "Delta güncelleme hatası: %s" % exc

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
