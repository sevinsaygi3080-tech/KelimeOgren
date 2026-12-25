"""Kelime Öğren - cümle analizi çıkarımı ve doğrulama.

Modüller:
- analysis_extraction: cümle öğeleri ve chunk çıkarımı
- analysis_spacy: spaCy çözümleme yardımcısı
- analysis_validator: AI yanıtı doğrulama
"""

from .analysis_extraction import (
    extract_chunks_from_analysis,
    extract_sentence_elements_from_analysis,
)
from .analysis_spacy import SPACY_AVAILABLE, SpacyHelper, _spacy_helper
from .analysis_validator import AnalysisValidator

__all__ = [
    "AnalysisValidator",
    "SPACY_AVAILABLE",
    "SpacyHelper",
    "_spacy_helper",
    "extract_chunks_from_analysis",
    "extract_sentence_elements_from_analysis",
]
