"""Kelime Öğren - veri yükleme, istatistik ve yedekleme."""

from .ai_providers import AIAssistant
from .pronunciation import PronunciationMixin
from .recent_files import RecentFilesMixin
from .sentence_analysis import SentenceAnalysisMixin
from .toml_parse import TomlParsingMixin
from .common import logger
from .data_loader_file_ops import FileOpsMixin
from .data_loader_proper_nouns import ProperNounsMixin
from .data_loader_word_validation import WordValidationMixin
from .data_loader_ai_content import AiContentMixin

_STATS_RESERVED_KEYS = frozenset({'_streak', '_last_study_date', 'session_words'})


class WordDataLoader(
    PronunciationMixin,
    RecentFilesMixin,
    SentenceAnalysisMixin,
    TomlParsingMixin,
    FileOpsMixin,
    ProperNounsMixin,
    WordValidationMixin,
    AiContentMixin,
):
    def __init__(self):
        self.entries = []
        self.last_file_path = None
        self.phonetic_dict = {
            "apple": "æpl", "book": "bʊk", "house": "haʊs", "water": "wɔːtər",
            "happy": "hæpi", "hello": "həˈloʊ", "world": "wɜːrld", "people": "piːpl",
            "time": "taɪm", "good": "gʊd", "make": "meɪk", "work": "wɜːrk",
            "life": "laɪf", "day": "deɪ", "way": "weɪ", "man": "mæn",
            "woman": "wʊmən", "child": "tʃaɪld", "year": "jɪr", "government": "gʌvərnmənt",
            "company": "kʌmpəni", "system": "sɪstəm", "program": "proʊgræm", "question": "kwestʃən",
            "right": "raɪt", "number": "nʌmbər", "point": "pɔɪnt", "home": "hoʊm",
            "school": "skuːl", "place": "pleɪs", "money": "mʌni", "business": "bɪznəs",
            "important": "ɪmˈpɔrtənt", "different": "dɪfərənt", "another": "ənʌðər",
            "because": "bɪkɔz", "through": "θru", "thought": "θɔt", "enough": "ɪnʌf",
            "beautiful": "bjuːtəfəl", "education": "edʒuˈkeɪʃən", "information": "ɪnfərˈmeɪʃən",
            "development": "dɪˈveləpmənt", "experience": "ɪkˈspɪriəns", "environment": "ɪnˈvaɪrənmənt"
        }
        user_safe = {"courage", "lord", "nothing", "prophet", "based", "without",
                     "moreover", "by", "success", "recipe", "our", "find",
                     "before", "one", "institute"}
        phon_keys = set(self.phonetic_dict.keys())
        self.COMMON_WORDS = set(w.lower() for w in (user_safe | phon_keys))
        self.COMMON_WORDS.update(self.load_common_words_from_file())
        logger.info(f"Toplam sık kelime sayısı: {len(self.COMMON_WORDS)}")
        self.DEFAULT_PROPER_NOUNS = set()
        self.user_approved_nouns: dict[str, bool] = {}
        self.load_proper_nouns_from_file()
        self.ai_assistant = AIAssistant()
        self.api_status = "Pasif"
        # API key'ler artık api_keys.toml'dan yükleniyor (AIAssistant içinde)
        self.last_file_hash = None
        self.last_modification_time = None
        self.last_content_hash = None
        # STATS-FIX: LearningStats WordDataLoader'dan kaldırıldı - sadece KelimeOgrenApp'de kullanılır

__all__ = ["WordDataLoader"]
