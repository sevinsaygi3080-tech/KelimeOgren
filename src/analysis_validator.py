"""Kelime Öğren - AI cümle analizi doğrulayıcısı."""

import re
from collections import namedtuple

from .analysis_extraction import extract_chunks_from_analysis
from .analysis_spacy import _spacy_helper
from .common import _validate_chunks_language_impl, _zeyrek_analyze_word, logger

ValidationResult = namedtuple('ValidationResult', ['is_valid', 'errors', 'missing_words'])

GRAMMAR_WORDS = {'the', 'of', 'as', 'a', 'an', 'in', 'on', 'at', 'to', 'for', 'with', 'and', 'but', 'or', 'from', 'into'}
INVALID_GRAMMAR_VALUES = ("Unknown", "", "Bilinmiyor")
INVALID_TRANSLATION_VALUES = ("Analiz başarısız", "Analysis failed", "", "Unknown")
TR_CHARS = 'çğışöüÇĞİŞÖÜ'


def _section_text(response: str, section: str):
    match = re.search(rf'\[{section}\](.*?)(?=\[|\Z)', response, re.DOTALL)
    return match.group(1) if match else None


def _check_field(errors: list, section: str, text: str, field: str, invalid: tuple, pattern: str = None) -> None:
    match = re.search(pattern or rf'{field}\s*=\s*"([^"]+)"', text)
    if not match:
        errors.append(f"[{section}] bölümünde {field} alanı eksik")
    elif match.group(1) in invalid:
        errors.append(f"[{section}] {field} değeri geçersiz: '{match.group(1)}'")


class AnalysisValidator:
    """AI yanıtını doğrulayan validator sınıfı"""

    def __init__(
        self,
        original_sentence: str,
        expected_words: list = None,
        root_map: dict = None,
    ):
        self.sentence = original_sentence
        self.expected_words = [w.lower() for w in (expected_words or [])]
        self.root_map = root_map or {}

        # root_map'in tersini oluştur: {orijinal: kökler}
        self.word_to_roots = {}
        for root, originals in self.root_map.items():
            for orig in originals:
                self.word_to_roots.setdefault(orig, set()).add(root)

    def validate(self, response: str) -> ValidationResult:
        """Yanıtı doğrula ve sonuç döndür"""
        errors = []

        # ZORUNLU: [translation] bölümü kontrolü
        translation = _section_text(response, 'translation')
        if translation is None:
            errors.append("[translation] bölümü eksik")
        else:
            _check_field(
                errors, 'translation', translation, 'turkish',
                INVALID_TRANSLATION_VALUES, pattern=r'(?:turkish|tr)\s*=\s*"([^"]+)"',
            )

        # ZORUNLU: [grammar] bölümü kontrolü
        grammar = _section_text(response, 'grammar')
        if grammar is None:
            errors.append("[grammar] bölümü eksik")
        else:
            for field in ('structure', 'tense', 'voice'):
                _check_field(errors, 'grammar', grammar, field, INVALID_GRAMMAR_VALUES)

        # Words doğrulama
        words_errors, missing_words = self._validate_words_complete(response)
        errors.extend(words_errors)

        # Chunk dil doğrulama
        chunks = extract_chunks_from_analysis(response)
        if chunks:
            _, chunk_errors = _validate_chunks_language_impl(chunks, original_sentence=self.sentence)
            errors.extend(chunk_errors)

        # Türkçe kelime denetimi (Zeyrek ile word ve meaning alanları kontrolü - Tek Merkezi Yaklaşım)
        detection_results = self._detect_english_words_in_turkish_translation(response)

        # word alanlarında Türkçe, chunk meaning alanlarında İngilizce kelime tespiti
        checks = (
            ('turkish_in_words', 'word alanlarında Türkçe kelimeler tespit edildi', 'word alanlarında Türkçe kelimeler'),
            ('english_in_chunk_meanings', 'chunk meaning alanlarında İngilizce kelimeler tespit edildi', 'chunk meaning alanlarında İngilizce kelimeler'),
        )
        for key, error_message, log_message in checks:
            items = detection_results[key]
            if items:
                unique_words = list({w[0] for w in items})
                errors.append(f"{error_message}: {', '.join(unique_words)}")
                logger.warning(f"⚠️ {log_message}: {unique_words}")

        return ValidationResult(
            is_valid=len(errors) == 0,
            errors=errors,
            missing_words=missing_words
        )

    def _validate_words_complete(self, response: str) -> tuple:
        """Words dizisinin tam olup olmadığını kontrol et"""
        errors = []

        found_words = {
            m.lower()
            for m in re.findall(r'word\s*=\s*"([^"]+)"', response, re.IGNORECASE)
        }

        if not found_words:
            errors.append("words[] listesi tamamen boş")
            return errors, self.expected_words

        missing = [
            expected for expected in self.expected_words
            if not self._is_word_covered(expected, found_words)
        ]

        if missing:
            errors.append(
                f"words[] eksik kelimeler ({len(missing)}): "
                + ", ".join(f'"{w}"' for w in missing[:6])
                + (" ..." if len(missing) > 6 else "")
            )

        # Dil kontrolü
        for word in found_words:
            if any(c in TR_CHARS for c in word):
                errors.append(f"words[].word Türkçe: '{word}'")

        # GRAMMER KELIMELERI anlam kontrolü - word ve meaning aynıysa HATA
        word_meaning_pairs = re.findall(
            r'\{\s*word\s*=\s*"([^"]+)"[^}]*meaning\s*=\s*"([^"]+)"[^}]*\}',
            response, re.IGNORECASE | re.DOTALL
        )
        for word_val, meaning_val in word_meaning_pairs:
            word_lower = word_val.lower().strip()
            meaning_lower = meaning_val.lower().strip()

            if not meaning_val.strip():
                errors.append(
                    f"BOŞ meaning hatası: word='{word_val}' meaning='' (Anlam alanı boş bırakılmış!)"
                )
            elif word_lower in GRAMMAR_WORDS and word_lower == meaning_lower:
                errors.append(
                    f"GRAMMER KELIMESI hatasi: word='{word_val}' meaning='{meaning_val}' (BAGLAMDAKI anlami yaz, kelimenin kendisi degil!)"
                )

        return errors, missing

    def _is_word_covered(self, expected: str, found_words: set) -> bool:
        """Beklenen kelimenin yanıtta karşılığı var mı?"""
        # 1. Tam eşleşme
        if expected in found_words:
            return True

        # 1.5. Bileşik kelime kontrolü (örn: "endowed" → "well-endowed")
        for found in found_words:
            if "-" in found and expected in found:
                logger.debug(f"  Bileşik kelime eşleşti: '{expected}' ↔ '{found}'")
                return True

        # 2. Kök, lemma ve prefix eşleşmesi
        for found in found_words:
            if self._words_match(expected, found):
                return True

        return False

    def _words_match(self, expected: str, found: str) -> bool:
        """
        İki kelimenin aynı kökten gelip gelmediğini kontrol eder.
        Kontrol sırası (en güvenilirden en az güvenilire):
        1. Tam eşleşme
        2. spaCy lemma eşleşmesi
        3. root_map üzerinden lemma eşleşmesi
        4. Prefix eşleşmesi (son çare)
        """
        if expected == found:
            return True

        # spaCy lemma karşılaştırması
        if _spacy_helper.available and _spacy_helper.lemmas_match(expected, found):
            logger.debug(
                f"  spaCy lemma eşleşti: '{expected}' ↔ '{found}' "
                f"(lemma: '{_spacy_helper.get_lemma(expected)}')"
            )
            return True

        # root_map lemma eşleşmesi
        exp_roots = self.word_to_roots.get(expected, {expected})
        found_roots = self.word_to_roots.get(found, {found})
        if exp_roots & found_roots:
            return True

        # Prefix eşleşmesi (son çare)
        if len(expected) < 5 or len(found) < 5:
            return False

        prefix_len = 0
        for a, b in zip(expected, found):
            if a == b:
                prefix_len += 1
            else:
                break

        if prefix_len < 5:
            return False

        return (prefix_len / len(expected) >= 0.7 or
                prefix_len / len(found) >= 0.7)

    def _detect_english_words_in_turkish_translation(self, response: str) -> dict:
        """
        Tüm Türkçe alanları tek bir metodla kontrol et (Tek Merkezi Yaklaşım).

        Returns:
            {
                'turkish_in_words': [(word, field)],  # word alanında Türkçe kelime (HATA: İngilizce olmalı)
                'english_in_chunk_meanings': [(word, field)]  # chunk meaning alanında İngilizce kelime (HATA: Türkçe olmalı)
            }
        """
        results = {
            'turkish_in_words': [],
            'english_in_chunk_meanings': [],
        }

        # word alanlarında Türkçe kelime tespiti (HATA: İngilizce olmalı)
        word_fields = re.findall(r'word\s*=\s*"([^"]+)"', response, re.IGNORECASE)
        for word in word_fields:
            # Zeyrek ile kontrol et (YN-01: merkezi singleton)
            try:
                zeyrek_results = _zeyrek_analyze_word(word)
                if zeyrek_results and zeyrek_results[0] and hasattr(zeyrek_results[0][0], 'lemma'):
                    lemma = zeyrek_results[0][0].lemma
                    # Lemma Türkçe karakter içeriyorsa Türkçe kabul et
                    if lemma and any(c in TR_CHARS for c in lemma):
                        results['turkish_in_words'].append((word, 'word'))
            except (AttributeError, TypeError, IndexError) as e:
                logger.debug(f"Zeyrek turkish_in_words hatası ({word}): {e}")

        # Tüm meaning alanlarını bul
        all_meanings = re.findall(r'meaning\s*=\s*"([^"]+)"', response, re.IGNORECASE)

        # words dizisindeki meaning sayısını bul
        word_meaning_count = len(re.findall(r'word\s*=\s*"[^"]+"\s+meaning\s*=\s*"', response, re.IGNORECASE))

        # İlk word_meaning_count tanesi word meaning, geri kalanı chunk meaning
        chunk_meanings = all_meanings[word_meaning_count:]

        # chunk meaning alanlarında İngilizce kelime tespiti
        for meaning_text in chunk_meanings:
            for word in re.findall(r'\b[a-zA-Z]+\b', meaning_text):
                # Türkçe karakter varsa, kesinlikle Türkçe
                if any(c in TR_CHARS for c in word):
                    continue

                # Zeyrek ile kontrol et (YN-01: merkezi singleton)
                try:
                    if not _zeyrek_analyze_word(word):
                        results['english_in_chunk_meanings'].append((word, 'chunk_meaning'))
                except (AttributeError, TypeError) as e:
                    logger.debug(f"Zeyrek chunk_meaning hatası ({word}): {e}")

        return results
