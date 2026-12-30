#!/usr/bin/env python3
"""Kelime Öğren - uygulama başlatıcısı.

Bu dosya, doğrudan çalıştırma ve AppImage için ince bir başlatıcıdır.
"""

import os
import subprocess  # nosec B404
import sys

_HERE = os.path.dirname(os.path.abspath(__file__))
# Kaynak ağacında src/ bu dosyanın yanındadır; AppImage'da iki seviye yukarıdadır.
if os.path.isfile(os.path.join(_HERE, "src", "__init__.py")):
    _ROOT = _HERE
else:
    _ROOT = os.path.dirname(os.path.dirname(_HERE))
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)

# Doğrudan çalıştırıldığında kullanıcı verisi proje kökündeki data/user altında kalsın.
if not os.environ.get("KELIMEOGREN_DATA_DIR"):
    os.environ["KELIMEOGREN_DATA_DIR"] = os.path.join(_ROOT, "data", "user")

# Ekransız sürüm kontrolü: ağır modülleri yüklemeden sürümü yazdır.
if sys.argv[1:] == ["--version"]:
    from src import __version__

    print(__version__)
    raise SystemExit(0)

# Windows'ta önceki çalıştırmadan kalan .new güncellemesini tamamla.
if sys.platform.startswith("win") and os.path.isfile(sys.executable + ".new"):
    try:
        subprocess.Popen(  # nosec B603
            [sys.executable + ".new", "--finish-update", sys.executable], close_fds=True
        )
    except OSError:
        pass
    else:
        raise SystemExit(0)

# Windows güncelleme yardımcısı: yeni exe'yi mevcut exe'nin yerine koyar.
if len(sys.argv) == 3 and sys.argv[1] == "--finish-update":
    from src.update_checker import finish_windows_update

    raise SystemExit(0 if finish_windows_update(sys.argv[2]) else 1)

from src.main import (
    AIAssistant,
    AdvancedFeaturesWindow,
    AnalysisValidator,
    BackupManager,
    CacheManager,
    DictionaryGenerator,
    DifficultySelection,
    EnhancedTableViewer,
    ErrorAnalyzer,
    FlashcardMode,
    LearningStats,
    MainApp,
    PersonalizationEngine,
    SpacyHelper,
    TTSManager,
    TableViewer,
    WordDataLoader,
    WordEntry,
    WordExplanationViewer,
    build_analysis_html,
    build_paragraph_context_ui,
    data_path,
    extract_chunks_from_analysis,
    extract_sentence_elements_from_analysis,
    logger,
    setup_logger,
)

__all__ = [
    "AIAssistant",
    "AdvancedFeaturesWindow",
    "AnalysisValidator",
    "BackupManager",
    "CacheManager",
    "DictionaryGenerator",
    "DifficultySelection",
    "EnhancedTableViewer",
    "ErrorAnalyzer",
    "FlashcardMode",
    "LearningStats",
    "MainApp",
    "PersonalizationEngine",
    "SpacyHelper",
    "TTSManager",
    "TableViewer",
    "WordDataLoader",
    "WordEntry",
    "WordExplanationViewer",
    "build_analysis_html",
    "build_paragraph_context_ui",
    "data_path",
    "extract_chunks_from_analysis",
    "extract_sentence_elements_from_analysis",
    "logger",
    "setup_logger",
]

if __name__ == "__main__":
    MainApp().run()
