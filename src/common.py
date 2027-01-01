"""Kelime Öğren - ortak sabitler ve yardımcı fonksiyonlar.

Modüller:
- data_paths: veri klasörü yolları, TOML yardımcıları, cümle anahtarı
- app_logging: merkezi logger kurulumu
- html_export: cümle analizi HTML çıktısı
- zeyrek_utils: Zeyrek morfoloji ve dil doğrulama
- tk_scroll: Tkinter canvas mousewheel bağlaması
"""

import importlib.util
import os
import tempfile

from .data_paths import (
    DATA_DIR,
    USER_DIR,
    _sentence_analysis_lock,
    _sentence_key,
    _toml_str,
    data_path,
)
from .app_logging import logger, setup_logger
from .html_export import build_analysis_html
from .tk_scroll import _make_scoped_scroll
from .zeyrek_utils import (
    ZEYREK_AVAILABLE,
    _get_zeyrek_analyzer,
    _has_tr_suffix,
    _looks_like_english,
    _validate_chunks_language_impl,
    _zeyrek_analyze_word,
    _zeyrek_get_lemma,
)


WORDFREQ_AVAILABLE = importlib.util.find_spec("wordfreq") is not None


def zipf_frequency(word: str, language: str) -> float:
    """wordfreq paketini yalnızca ilk kullanımda yükler."""
    if not WORDFREQ_AVAILABLE:
        return 0.0
    from wordfreq import zipf_frequency as _zipf_frequency
    return _zipf_frequency(word, language)


def fit_window_to_screen(window, width: int, height: int) -> None:
    """Pencereyi ekrana sığacak biçimde boyutlandırır ve ortalar."""
    screen_w = window.winfo_screenwidth()
    screen_h = window.winfo_screenheight()
    w = min(width, max(320, screen_w - 40))
    h = min(height, max(240, screen_h - 80))
    x = max(0, (screen_w - w) // 2)
    y = max(0, (screen_h - h) // 2)
    window.geometry(f"{w}x{h}+{x}+{y}")


def screen_wraplength(window, desired: int) -> int:
    """Sabit wraplength değerini küçük ekranlara sığdırır."""
    return max(200, min(desired, window.winfo_screenwidth() - 160))


def _atomic_replace(path, writer, *, chmod=None) -> None:
    """İçeriği geçici dosyaya yazıp atomik olarak hedefe taşır."""
    directory = os.path.dirname(path) or "."
    fd, tmp_path = tempfile.mkstemp(dir=directory, suffix=".tmp")
    try:
        writer(fd, tmp_path)
        if chmod is not None:
            os.chmod(tmp_path, chmod)
        os.replace(tmp_path, path)
    except Exception:
        try:
            os.unlink(tmp_path)
        except OSError:
            pass
        raise


def atomic_write_text(path, content, *, encoding="utf-8", chmod=None) -> None:
    """Metni geçici dosyaya yazıp atomik olarak hedefe taşır."""
    def writer(fd, tmp_path):
        with os.fdopen(fd, "w", encoding=encoding) as f:
            f.write(content)
            f.flush()
            os.fsync(f.fileno())
    _atomic_replace(path, writer, chmod=chmod)


def atomic_write_bytes(path, content, *, chmod=None) -> None:
    """Baytları geçici dosyaya yazıp atomik olarak hedefe taşır."""
    def writer(fd, tmp_path):
        with os.fdopen(fd, "wb") as f:
            f.write(content)
            f.flush()
            os.fsync(f.fileno())
    _atomic_replace(path, writer, chmod=chmod)

__all__ = [
    "atomic_write_bytes",
    "atomic_write_text",
    "DATA_DIR",
    "USER_DIR",
    "WORDFREQ_AVAILABLE",
    "ZEYREK_AVAILABLE",
    "_get_zeyrek_analyzer",
    "_has_tr_suffix",
    "_looks_like_english",
    "_make_scoped_scroll",
    "_sentence_analysis_lock",
    "_sentence_key",
    "_toml_str",
    "_validate_chunks_language_impl",
    "_zeyrek_analyze_word",
    "_zeyrek_get_lemma",
    "build_analysis_html",
    "data_path",
    "fit_window_to_screen",
    "screen_wraplength",
    "logger",
    "setup_logger",
    "zipf_frequency",
]
