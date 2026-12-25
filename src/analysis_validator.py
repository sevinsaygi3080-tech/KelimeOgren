"""Kelime Öğren - AI cümle analizi doğrulayıcısı."""

import re
from collections import namedtuple

from .analysis_extraction import extract_chunks_from_analysis
from .analysis_spacy import _spacy_helper
from .common import _validate_chunks_language_impl, _zeyrek_analyze_word, logger

ValidationResult = namedtuple('ValidationResult', ['is_valid', 'errors', 'missing_words'])


class AnalysisValidator:
    """AI yanıtını doğrulayan validator sınıfı"""

    def __init__(
        self,
        original_sentence: str,
        expected_words: list = None,
        root_map: dict = None,
    ):
        self.sentence = original_sentence
        self.sentence_lower = original_sentence.lower()
        self.expected_words = [w.lower() for w in (expected_words or [])]
        self.root_map = root_map or {}

        # root_map'in tersini oluştur: {orijinal: kökler}
        self.word_to_roots = {}
        for root, originals in self.root_map.items():
            for orig in originals:
                self.word_to_roots.setdefault(orig, set()).add(root)

    def validate(self, response: str) -> object:
        """Yanıtı doğrula ve sonuç döndür"""
        errors = []

        # ZORUNLU: [translation] bölümü kontrolü
        if '[translation]' not in response:
            errors.append("[translation] bölümü eksik")
        else:
            translation_match = re.search(r'\[translation\](.*?)(?=\[|\Z)', response, re.DOTALL)
            if translation_match:
                tr_text = translation_match.group(1)
                turkish_match = re.search(r'(turkish|tr)\s*=\s*"([^"]+)"', tr_text)
                if not turkish_match:
                    errors.append("[translation] bölümünde turkish alanı eksik")
                else:
                    turkish_value = turkish_match.group(2)
                    # İçerik kalite kontrolü - fallback/hata mesajlarını reddet
                    if turkish_value in ("Analiz başarısız", "Analysis failed", "", "Unknown"):
                        errors.append(f"[translation] turkish değeri geçersiz: '{turkish_value}'")

        # ZORUNLU: [grammar] bölümü kontrolü
        if '[grammar]' not in response:
            errors.append("[grammar] bölümü eksik")
        else:
            grammar_match = re.search(r'\[grammar\](.*?)(?=\[|\Z)', response, re.DOTALL)
            if grammar_match:
                gr_text = grammar_match.group(1)
                structure_match = re.search(r'structure\s*=\s*"([^"]+)"', gr_text)
                if not structure_match:
                    errors.append("[grammar] bölümünde structure alanı eksik")
                else:
                    structure_value = structure_match.group(1)
                    if structure_value in ("Unknown", "", "Bilinmiyor"):
                        errors.append(f"[grammar] structure değeri geçersiz: '{structure_value}'")

                tense_match = re.search(r'tense\s*=\s*"([^"]+)"', gr_text)
                if not tense_match:
                    errors.append("[grammar] bölümünde tense alanı eksik")
                else:
                    tense_value = tense_match.group(1)
                    if tense_value in ("Unknown", "", "Bilinmiyor"):
                        errors.append(f"[grammar] tense değeri geçersiz: '{tense_value}'")

                voice_match = re.search(r'voice\s*=\s*"([^"]+)"', gr_text)
                if not voice_match:
                    errors.append("[grammar] bölümünde voice alanı eksik")
                else:
                    voice_value = voice_match.group(1)
                    if voice_value in ("Unknown", "", "Bilinmiyor"):
                        errors.append(f"[grammar] voice değeri geçersiz: '{voice_value}'")

        # Words doğrulama
        words_errors, missing_words = self._validate_words_complete(response)
        errors.extend(words_errors)

        # Chunk dil doğrulama
        chunks = extract_chunks_from_analysis(response)
        if chunks:
            is_valid, chunk_errors = self._validate_chunks_language(chunks, self.sentence)
            if not is_valid:
                errors.extend(chunk_errors)

        # Türkçe kelime denetimi (Zeyrek ile word ve meaning alanları kontrolü - Tek Merkezi Yaklaşım)
        detection_results = self._detect_english_words_in_turkish_translation(response)

        # word alanlarında Türkçe kelime tespit edildi (HATA: İngilizce olmalı)
        if detection_results['turkish_in_words']:
            unique_words = list(set(w[0] for w in detection_results['turkish_in_words']))
            errors.append(
                f"word alanlarında Türkçe kelimeler tespit edildi: {', '.join(unique_words)}"
            )
            logger.warning(f"⚠️ word alanlarında Türkçe kelimeler: {unique_words}")

        # word meaning alanlarında İngilizce kelime tespit edildi (HATA: Türkçe olmalı)
        if detection_results['english_in_word_meanings']:
            unique_words = list(set(w[0] for w in detection_results['english_in_word_meanings']))
            errors.append(
                f"word meaning alanlarında İngilizce kelimeler tespit edildi: {', '.join(unique_words)}"
            )
            logger.warning(f"⚠️ word meaning alanlarında İngilizce kelimeler: {unique_words}")

        # chunk meaning alanlarında İngilizce kelime tespit edildi (HATA: Türkçe olmalı)
        if detection_results['english_in_chunk_meanings']:
            unique_words = list(set(w[0] for w in detection_results['english_in_chunk_meanings']))
            errors.append(
                f"chunk meaning alanlarında İngilizce kelimeler tespit edildi: {', '.join(unique_words)}"
            )
            logger.warning(f"⚠️ chunk meaning alanlarında İngilizce kelimeler: {unique_words}")

        return ValidationResult(
            is_valid=len(errors) == 0,
            errors=errors,
            missing_words=missing_words
        )

    def _validate_words_complete(self, response: str) -> tuple:
        """Words dizisinin tam olup olmadığını kontrol et"""
        errors = []
        missing = []

        found_words = set(
            m.lower()
            for m in re.findall(r'word\s*=\s*"([^"]+)"', response, re.IGNORECASE)
        )

        if not found_words:
            errors.append("words[] listesi tamamen boş")
            return errors, self.expected_words

        for expected in self.expected_words:
            if self._is_word_covered(expected, found_words):
                continue
            missing.append(expected)

        if missing:
            errors.append(
                f"words[] eksik kelimeler ({len(missing)}): "
                + ", ".join(f'"{w}"' for w in missing[:6])
                + (" ..." if len(missing) > 6 else "")
            )

        # Dil kontrolü
        for word in found_words:
            if any(c in 'çğışöüÇĞİŞÖÜ' for c in word):
                errors.append(f"words[].word Türkçe: '{word}'")

        # GRAMMER KELIMELERI anlam kontrolü - word ve meaning aynıysa HATA
        GRAMMER_WORDS_CHECK = {'the', 'of', 'as', 'a', 'an', 'in', 'on', 'at', 'to', 'for', 'with', 'and', 'but', 'or', 'from', 'into'}
        # word = "...", meaning = "..." çiftlerini bul
        word_meaning_pairs = re.findall(
            r'\{\s*word\s*=\s*"([^"]+)"[^}]*meaning\s*=\s*"([^"]+)"[^}]*\}',
            response, re.IGNORECASE | re.DOTALL
        )
        for word_val, meaning_val in word_meaning_pairs:
            word_lower = word_val.lower().strip()
            meaning_lower = meaning_val.lower().strip()

            # Boş meaning kontrolü
            if not meaning_val or meaning_val.strip() == "":
                errors.append(
                    f"BOŞ meaning hatası: word='{word_val}' meaning='' (Anlam alanı boş bırakılmış!)"
                )
            # Gramer kelimesi kontrolü
            elif word_lower in GRAMMER_WORDS_CHECK and word_lower == meaning_lower:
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
            if f"well-{expected}" in found or f"better-{expected}" in found:
                logger.debug(f"  Bileşik kelime eşleşti: '{expected}' ↔ '{found}'")
                return True
            if expected in found and "-" in found:
                logger.debug(f"  Bileşik kelime parçası eşleşti: '{expected}' ↔ '{found}'")
                return True

        # 2. Kök eşleşmesi
        expected_roots = self.word_to_roots.get(expected, {expected})
        for found in found_words:
            found_roots = self.word_to_roots.get(found, {found})
            if expected_roots & found_roots:
                return True

        # 3. Prefix eşleşmesi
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
        if _spacy_helper.available:
            if _spacy_helper.lemmas_match(expected, found):
                logger.debug(
                    f"  spaCy lemma eşleşti: '{expected}' ↔ '{found}' "
                    f"(lemma: '{_spacy_helper.get_lemma(expected)}')"
                )
                return True

        # root_map lemma eşleşmesi
        exp_roots   = self.word_to_roots.get(expected, {expected})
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
                prefix_len / len(found)    >= 0.7)

    def _validate_chunks_language(self, chunks, original_sentence):
        """Modül seviyesi merkezi implementasyona delege et."""
        return _validate_chunks_language_impl(
            chunks,
            original_sentence=original_sentence,
        )

    def _detect_english_words_in_turkish_translation(self, response: str) -> dict:
        """
        Tüm Türkçe alanları tek bir metodla kontrol et (Tek Merkezi Yaklaşım).

        Returns:
            {
                'turkish_in_words': [(word, field)],  # word alanında Türkçe kelime (HATA: İngilizce olmalı)
                'english_in_word_meanings': [(word, field)],  # word meaning alanında İngilizce kelime (HATA: Türkçe olmalı)
                'english_in_chunk_meanings': [(word, field)]  # chunk meaning alanında İngilizce kelime (HATA: Türkçe olmalı)
            }
        """
        results = {
            'turkish_in_words': [],
            'english_in_word_meanings': [],
            'english_in_chunk_meanings': []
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
                    if lemma and any(c in 'çğışöüÇĞİŞÖÜ' for c in lemma):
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
            words = re.findall(r'\b[a-zA-Z]+\b', meaning_text)
            for word in words:
                # Türkçe karakter varsa, kesinlikle Türkçe
                if any(c in 'çğışöüÇĞİŞÖÜ' for c in word):
                    continue

                # Zeyrek ile kontrol et (YN-01: merkezi singleton)
                try:
                    zeyrek_results = _zeyrek_analyze_word(word)
                    if zeyrek_results:
                        continue  # Türkçe, geç
                    else:
                        results['english_in_chunk_meanings'].append((word, 'chunk_meaning'))
                except (AttributeError, TypeError) as e:
                    logger.debug(f"Zeyrek chunk_meaning hatası ({word}): {e}")

        return results

    def _apply_post_processing(self, response: str) -> str:
        """
        Post-processing rules uygula:
        - Cümle başındaki kelimelerin büyük harfi korunmalı (AI karışmasın diye)
        """
        # Lowercase zorlaması kaldırıldı - AI'nın verdiği orijinal hali korunacak
        return response
