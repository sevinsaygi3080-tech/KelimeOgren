"""Kelime Öğren - kayıtlı cümle analizi yardımcıları (mixin)."""

from .filtered_words import FilteredWordsMixin
from .sentence_analysis_export import SentenceAnalysisExportMixin
from .sentence_analysis_storage import SentenceAnalysisStorageMixin


class SentenceAnalysisMixin(
    SentenceAnalysisStorageMixin,
    SentenceAnalysisExportMixin,
    FilteredWordsMixin,
):
    """Geriye dönük uyumluluk için birleşik cümle analizi mixin'i."""
    pass


__all__ = [
    "SentenceAnalysisMixin",
    "SentenceAnalysisStorageMixin",
    "SentenceAnalysisExportMixin",
    "FilteredWordsMixin",
]
