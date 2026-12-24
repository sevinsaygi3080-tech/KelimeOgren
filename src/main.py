#!/usr/bin/env python3
"""Kelime Öğren - uygulama giriş noktası.

Asıl kod alt modüllerde tutulur; bu dosya geriye dönük uyumluluk için
tüm herkese açık adları yeniden dışa aktarır.
"""

import os
import sys

if __name__ == "__main__" and not __package__:
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    from src.__main__ import main
    main()
    raise SystemExit

from .common import build_analysis_html, data_path, logger, setup_logger
from .analysis import (
    AnalysisValidator,
    SpacyHelper,
    extract_chunks_from_analysis,
    extract_sentence_elements_from_analysis,
)
from .ai_providers import AIAssistant, ErrorAnalyzer
from .data_loader import (
    BackupManager,
    CacheManager,
    LearningStats,
    PersonalizationEngine,
    WordDataLoader,
    WordEntry,
)
from .dictionary import (
    DictionaryGenerator,
    EnhancedTableViewer,
    TableViewer,
    TTSManager,
    WordExplanationViewer,
)
from .flashcards import DifficultySelection, FlashcardMode
from .ui import AdvancedFeaturesWindow, MainApp, build_paragraph_context_ui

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
    app = MainApp()
    # HATA 33 DÜZELTMESİ: Sadece debug/develop modunda parser testini başlat
    # Production'da bu satır yoruma alınmalı veya kaldırılmalı
    # app.auto_test_parsers()  # Parser testini başlat - SADECE DEBUG
    app.run()
