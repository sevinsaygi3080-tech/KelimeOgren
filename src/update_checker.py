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


def is_appimage() -> bool:
    path = os.environ.get("APPIMAGE") or ""
    if path.lower().endswith(".appimage"):
        return True
    exe = sys.executable or ""
    return exe.lower().endswith(".appimage")


def appimage_path() -> Optional[str]:
    path = os.environ.get("APPIMAGE") or sys.executable
    if path and path.lower().endswith(".appimage"):
        return path
    return None


def fetch_latest_release(timeout: int = 15) -> Dict:
    url = RELEASES_API
    req = urllib.request.Request(url, headers={"User-Agent": "KelimeOgren/%s" % current_version()})
    with urllib.request.urlopen(req, timeout=timeout) as response:
        data = json.load(response)

    assets = data.get("assets") or []
    zsync_asset = None
    appimage_asset = None
    for asset in assets:
        name = (asset.get("name") or "").lower()
        if name.endswith(".zsync") and zsync_asset is None:
            zsync_asset = asset
        if name.endswith(".appimage") and appimage_asset is None:
            appimage_asset = asset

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
            except Exception as exc:  # ağ/JSON hataları
                logger.warning("Güncelleme denetimi başarısız: %s", exc)
                result = {"ok": False, "error": str(exc)}
            try:
                if self.parent is not None and hasattr(self.parent, "after"):
                    self.parent.after(0, lambda r=result: callback(r))
                else:
                    callback(result)
            except Exception:
                try:
                    callback(result)
                except Exception:
                    pass

        threading.Thread(target=worker, daemon=True).start()

    def apply_delta_update(self, info: Dict, on_done: Optional[Callable[[bool, str], None]] = None):
        """zsync ile fark tabanlı güncelleme dener; sonuç on_done ile bildirilir."""

        def worker():
            success = False
            message = ""
            try:
                if not is_appimage():
                    message = "Uygulama AppImage olarak çalışmıyor; elle indirme gerekir."
                else:
                    zsync_url = info.get("zsync_url")
                    if not zsync_url:
                        message = "Yayınlanan .zsync dosyası bulunamadı."
                    else:
                        zsync_bin = shutil.which("zsync")
                        if not zsync_bin:
                            message = "zsync komutu bulunamadı. Lütfen AppImageUpdate/zsync kurun."
                        else:
                            current = appimage_path()
                            output = (current or "KelimeOgren.AppImage") + ".new"
                            cmd = [zsync_bin, "-i", current, "-o", output, zsync_url]
                            proc = subprocess.run(cmd, capture_output=True, text=True, timeout=600)
                            if proc.returncode == 0 and os.path.exists(output) and os.path.getsize(output) > 0:
                                try:
                                    os.chmod(output, 0o755)
                                except OSError:
                                    pass
                                success = True
                                message = "Güncelleme indirildi: %s" % output
                            else:
                                err = (proc.stderr or proc.stdout or "").strip()
                                message = "Delta güncelleme başarısız: %s" % (err or "bilinmeyen hata")
            except Exception as exc:
                logger.warning("Delta güncelleme hatası: %s", exc)
                message = "Delta güncelleme hatası: %s" % exc

            if on_done is not None:
                try:
                    if self.parent is not None and hasattr(self.parent, "after"):
                        self.parent.after(0, lambda s=success, m=message: on_done(s, m))
                    else:
                        on_done(success, message)
                except Exception:
                    try:
                        on_done(success, message)
                    except Exception:
                        pass

        threading.Thread(target=worker, daemon=True).start()

    @staticmethod
    def open_release_page(info: Dict):
        url = info.get("html_url")
        if url:
            try:
                webbrowser.open(url)
            except Exception as exc:
                logger.warning("Tarayıcı açılamadı: %s", exc)
        return None
