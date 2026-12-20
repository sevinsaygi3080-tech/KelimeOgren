"""
Kelime Öğren - AI destekli kelime öğrenme uygulaması

Bu paket, İngilizce kelime öğrenimi için AI destekli bir Tkinter tabanlı uygulamadır.

Usage:
    python -m kelimeogren  # Paket olarak çalıştır

Or

    python kelime_ogren-v101.py  # Tek dosya olarak çalıştır (geriye dönük uyumluluk)
"""

__version__ = "1.0.1"
__author__ = "Kelime Öğren Geliştirme Ekibi"

from .main import WordDataLoader, AIAssistant, AnalysisValidator, LearningStats
from .ai_format_engine import AIFormatEngine
from .config import SentenceAnalysisConfig

__all__ = [
    "WordDataLoader",
    "AIAssistant", 
    "AnalysisValidator",
    "LearningStats",
    "AIFormatEngine",
    "SentenceAnalysisConfig",
]