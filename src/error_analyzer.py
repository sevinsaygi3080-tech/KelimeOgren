"""Kelime Öğren - TOML dosyasındaki hatalı analizleri tespit eder."""

import os

try:
    import tomllib as tomli
except ImportError:
    import tomli

from .common import _zeyrek_analyze_word, logger


def _error_entry(section_id, toml_name, sentence, error_type, details) -> dict:
    short_sentence = sentence if len(sentence) <= 80 else sentence[:80] + "..."
    return {
        "section_id": section_id,
        "toml_name": toml_name,
        "sentence": short_sentence,
        "error_type": error_type,
        "details": details,
    }


class ErrorAnalyzer:
    """TOML dosyasındaki hatalı analizleri tespit eder"""

    grammar_words = {
        "the", "of", "as", "a", "an", "in", "on", "at",
        "to", "for", "with", "and", "but", "or", "from", "into",
    }

    def scan_toml_file(self, toml_path: str) -> list:
        """TOML dosyasını tarar ve hatalı analizleri döndürür"""
        errors = []
        try:
            with open(toml_path, "rb") as f:
                data = tomli.load(f)
            if not data:
                return errors

            toml_name = os.path.basename(toml_path)

            for section_id, section_data in data.items():
                if not section_id.startswith("s_"):
                    continue

                sentence = section_data.get("original_sentence", "")
                words = section_data.get("words", [])
                translation = section_data.get("translation", {})
                grammar = section_data.get("grammar", {})

                def add(error_type, details):
                    errors.append(
                        _error_entry(section_id, toml_name, sentence, error_type, details)
                    )

                # HATA 1: Boş veya None words listesi
                if not words:
                    add("Boş words[]", "Analiz başarısız - kelime listesi boş")
                    continue  # Bu section için başka kontrol yapma

                # HATA 2: TOML bloğu içeren original_sentence
                if any(marker in sentence for marker in ("toml", "original_sentence", "```", "words = [")):
                    add("Bozuk Sentence", "original_sentence TOML bloğu içeriyor")

                # HATA 3: Başarısız analiz - translation
                if isinstance(translation, dict):
                    turkish = translation.get("turkish", "")
                    if turkish in ("Analiz başarısız", "Analysis failed", "Unknown", ""):
                        add("Başarısız Analiz", f'turkish="{turkish}"')

                # HATA 4: Unknown grammar değerleri
                # Hem [grammar] section formatı hem flat format (grammar_structure, grammar_tense, grammar_voice)
                if isinstance(grammar, dict) and grammar.get("structure"):
                    structure = grammar.get("structure", "")
                    tense = grammar.get("tense", "")
                    voice = grammar.get("voice", "")
                else:
                    structure = section_data.get("grammar_structure", "")
                    tense = section_data.get("grammar_tense", "")
                    voice = section_data.get("grammar_voice", "")

                if any(value in ("Unknown", "") for value in (structure, tense, voice)):
                    add(
                        "Eksik Grammar",
                        f"structure={structure}, tense={tense}, voice={voice}",
                    )

                # HATA 5: words listesi liste değil
                if not isinstance(words, list):
                    add("Hatalı Format", f"words tipi: {type(words).__name__}")
                    continue

                for word_entry in words:
                    word = word_entry.get("word", "")
                    meaning = word_entry.get("meaning", "")

                    if not meaning.strip():
                        add("Boş Meaning", f"word='{word}'")

                    word_lower = word.lower().strip()
                    meaning_lower = meaning.lower().strip()
                    if word_lower in self.grammar_words and word_lower == meaning_lower:
                        add("İngilizce Meaning", f"word='{word}' meaning='{meaning}'")

                    if meaning and not any(c in "çğışöüÇĞİŞÖÜ" for c in meaning):
                        try:
                            if not _zeyrek_analyze_word(meaning):
                                add("İngilizce Meaning", f"word='{word}' meaning='{meaning}'")
                        except (ImportError, AttributeError, TypeError):
                            pass
        except (tomli.TOMLDecodeError, OSError, KeyError, TypeError) as e:
            logger.error(f"TOML tarama hatası: {e}")

        return errors
