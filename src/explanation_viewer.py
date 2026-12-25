"""Kelime Öğren - sözlük, açıklama ve tablo görüntüleyicileri."""

from .cache_manager import CacheManager
from .explanation_ai import ExplanationAIMixin
from .explanation_parsing import ExplanationParsingMixin
from .explanation_storage import ExplanationStorageMixin
from .explanation_window import ExplanationWindowMixin


class WordExplanationViewer(
    ExplanationWindowMixin,
    ExplanationAIMixin,
    ExplanationStorageMixin,
    ExplanationParsingMixin,
):
    EXPLANATION_CACHE_FILE = "ai_explanations_cache.toml"

    def __init__(self, parent, data_loader=None):
        self.parent = parent
        self.explanations = {}
        self.ai_assistant = None
        self.cache_manager = CacheManager()
        self.data_loader = data_loader

    def set_ai_assistant(self, ai_assistant) -> None:
        self.ai_assistant = ai_assistant
