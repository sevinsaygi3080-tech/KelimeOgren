"""Kelime Öğren - ortak sabitler ve yardımcı fonksiyonlar.

Modüller:
- data_paths: veri klasörü yolları, TOML yardımcıları, cümle anahtarı
- app_logging: merkezi logger kurulumu
- html_export: cümle analizi HTML çıktısı
- zeyrek_utils: Zeyrek morfoloji ve dil doğrulama
- tk_scroll: Tkinter canvas mousewheel bağlaması
"""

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

__all__ = [
    "DATA_DIR",
    "USER_DIR",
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
    "logger",
    "setup_logger",
]
