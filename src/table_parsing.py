"""Kelime Öğren - tablo ve AI analizi ayrıştırma yardımcıları (mixin)."""

import re

from .analysis import (
    extract_chunks_from_analysis,
    extract_sentence_elements_from_analysis,
)
from .common import ZEYREK_AVAILABLE, logger

_EN_MARKERS = frozenset({
    'the', 'and', 'is', 'are', 'was', 'were', 'with', 'from',
    'this', 'that', 'for', 'have', 'has', 'been', 'will', 'would',
    'could', 'should', 'may', 'might', 'must',
})
_TR_SUFFIXES = (
    'lık', 'lik', 'luk', 'lük', 'lar', 'ler', 'dan', 'den', 'tan', 'ten',
    'da', 'de', 'ta', 'te', 'ın', 'in', 'un', 'ün', 'yor', 'mak', 'mek',
    'dı', 'di', 'du', 'dü', 'tı', 'ti', 'tu', 'tü',
    'mış', 'miş', 'muş', 'müş', 'acak', 'ecek', 'arak', 'erek',
    'ince', 'unca', 'ünce', 'nca', 'nce',
)


def _has_tr_suffix(word: str) -> bool:
    w = word.lower()
    return any(w.endswith(suf) and len(w) > len(suf) + 1 for suf in _TR_SUFFIXES)


def _extract_words_section(ai_result: str):
    """KELİME tablosu bölümünü bulur; format tanınmazsa None döner."""
    if '[words]' in ai_result:
        match = re.search(r'\[words\].*?(?=\[grammar\]|\[translation\]|\[chunks\]|\Z)', ai_result, re.DOTALL | re.IGNORECASE)
        return match.group(0) if match else ai_result
    if 'words = [' in ai_result:
        match = re.search(r'words\s*=\s*\[.*?\](?=\s*(?:grammar|translation|chunks|\[|$))', ai_result, re.DOTALL | re.IGNORECASE)
        if match:
            return match.group(0)
        start = ai_result.find('words = [')
        depth = 0
        for i in range(start, len(ai_result)):
            if ai_result[i] == '[':
                depth += 1
            elif ai_result[i] == ']':
                depth -= 1
                if depth == 0:
                    return ai_result[start:i + 1]
        return ""
    if 'word = "' in ai_result:
        return ai_result
    return None


def _parse_word_blocks(section: str) -> list:
    rows = []
    for block in re.findall(r'\{([^}]+)\}', section, re.DOTALL):
        w = re.search(r'word\s*=\s*"([^"]*)"', block)
        m = re.search(r'meaning\s*=\s*"([^"]*)"', block)
        e = re.search(r'element\s*=\s*"([^"]*)"', block)
        if w and m:
            rows.append({'word': w.group(1), 'meaning': m.group(1), 'element': e.group(1) if e else ''})
    if rows:
        return rows
    # Fallback: satır bazlı parse (blok parse başarısız olursa)
    for line in section.split('\n'):
        line = line.strip()
        if 'word = "' in line and 'meaning = "' in line:
            w = re.search(r'word\s*=\s*"([^"]+)"', line)
            m = re.search(r'meaning\s*=\s*"([^"]+)"', line)
            e = re.search(r'element\s*=\s*"([^"]+)"', line)
            if w and m:
                rows.append({'word': w.group(1), 'meaning': m.group(1), 'element': e.group(1) if e else ''})
    return rows


class TableParsingMixin:
    def extract_table_from_ai_result(self, ai_result) -> str:
        """AI sonucundan KELİME tablosunu çıkar - SADECE TOML format"""
        if not ai_result:
            return None
        words_section = _extract_words_section(ai_result)
        if words_section is None:
            return None
        return _parse_word_blocks(words_section) or None

    def extract_translation_from_ai_result(self, ai_result) -> str:
        """Türkçe çeviriyi TOML formatindan çıkar - SADECE TOML"""
        if not ai_result:
            return None

        translation_match = re.search(
            r'\[translation\].*?turkish\s*=\s*"([^"]+)"',
            ai_result, re.IGNORECASE | re.DOTALL
        )

        if translation_match:
            translation = translation_match.group(1).strip()
            if translation and len(translation) > 5:
                if not self.looks_like_english(translation):
                    logger.info(f"✅ TOML Türkçe çeviri bulundu: {translation[:50]}...")
                    return translation
                logger.warning(f"⚠️ TOML çeviri Türkçe değil: {translation[:50]}...")

        logger.warning("❌ TOML Türkçe çeviri bulunamadı")
        return "Çeviri bulunamadı"

    def looks_like_english(self, text: str) -> bool:
        """True → İngilizce, False → Türkçe.

        Karar sırası:
        1. Türkçe özel karakter → kesin Türkçe
        2. İki+ İngilizce işlev kelimesi → kesin İngilizce
        3. ZEYREK analiz sonucu VAR + Türkçe ek VAR → Türkçe
        4. Yalnızca Türkçe ek → Türkçe (ZEYREK yoksa)
        5. Varsayılan → İngilizce
        """
        if not text or len(text.strip()) < 2:
            return True

        clean = re.sub(r'[^\w\s]', '', text).strip()
        if not clean:
            return True

        # 1. Türkçeye özgü karakterler — hızlı karar, ZEYREK gereksiz
        if any(ch in 'çğışöüÇĞİŞÖÜ' for ch in clean):
            return False

        all_words = clean.lower().split()

        # 2. İngilizce işlev kelimeleri — iki veya daha fazlası → İngilizce
        if sum(1 for w in all_words if w in _EN_MARKERS) >= 2:
            return True

        analyzer = None
        if ZEYREK_AVAILABLE and getattr(self, '_zeyrek_analyzer', None):
            analyzer = self._zeyrek_analyzer

        turkish_count = 0
        for word in all_words:
            if len(word) < 3:
                continue
            try:
                # ZEYREK varsa analiz sonucu da kanıt olmalı
                matched = _has_tr_suffix(word) and (analyzer is None or bool(analyzer.analyze(word)))
            except Exception as e:
                logger.debug(f"_looks_like_english Zeyrek hatası: {e}")
                matched = False
            if matched:
                turkish_count += 1
                if turkish_count >= 2:
                    return False

        # 5. Yeterli Türkçe kanıt yok → İngilizce kabul et
        return True

    def extract_grammar_analysis(self, ai_result) -> dict:
        """Dilbilgisi analizini çıkarır."""
        if not ai_result:
            return {}
        section = re.search(r'\[grammar\](.*?)(?=\[|\Z)', ai_result, re.DOTALL | re.IGNORECASE)
        if not section:
            return {}
        content = section.group(1)
        out = {}
        for key, label in (("structure", "Yapı"), ("tense", "Zaman"), ("voice", "Çatı")):
            m = re.search(rf'{key}\s*=\s*"([^"]+)"', content, re.IGNORECASE)
            if m:
                out[label] = re.sub(r'\s+', ' ', m.group(1).strip())
        return out

    def extract_sentence_elements(self, ai_result) -> dict:
        """Cümle öğelerini çıkarır - cümle_öğeleri için"""
        return extract_sentence_elements_from_analysis(ai_result)

    def extract_chunks_from_analysis(self, ai_result) -> list:
        """Yeni chunk analizi formatını çıkarır - chunk için"""
        return extract_chunks_from_analysis(ai_result)

    def get_sentence_from_ai_result(self, ai_result) -> str:
        """AI sonucundan orijinal cümleyi çıkar."""
        if not ai_result:
            return "Cümle bulunamadı"

        sentence_patterns = [
            r'Cümle:\s*\*\*"([^"]+)"\*\*',
            r'Cümle:\s*"([^"]+)"',
            r'İngilizce Cümle[:\s]*"([^"]+)"',
            r'Orijinal Cümle[:\s]*"([^"]+)"',
            r'Sentence[:\s]*"([^"]+)"',
            r'\[words\].*?original_sentence\s*=\s*"([^"]+)"',
            r'Analiz Edilen Cümle[:\s]*"([^"]+)"',
            # TOML format: original_sentence comes before [words]
            r'original_sentence\s*=\s*"([^"]+)"',
        ]

        for pattern in sentence_patterns:
            match = re.search(pattern, ai_result, re.IGNORECASE)
            if match:
                sentence = match.group(1).strip()
                if len(sentence) > 10:  # Anlamlı bir cümle uzunluğu kontrolü
                    return sentence

        # Ollama formatı için ek kontrol - [SENTENCE_ANALYSIS_START] ile başlayan format
        if "[SENTENCE_ANALYSIS_START]" in ai_result:
            for line in ai_result.split('\n'):
                line = line.strip()
                if line and not line.startswith('[') and not line.startswith('-') and len(line) > 10:
                    if not any(keyword in line.lower() for keyword in ['yapı:', 'anlam:', 'dilbilgisi:', 'structure:', 'meaning:', 'grammar:']):
                        return line[:200]

        # Bölüm başlığından sonraki ilk tırnak içini ara
        section_match = re.search(r'\[words\](.*?)(?=\[|\Z)', ai_result, re.IGNORECASE | re.DOTALL)
        if section_match:
            quote_match = re.search(r'"([^"]{15,})"', section_match.group(1))
            if quote_match:
                potential_sentence = quote_match.group(1).strip()
                if (len(potential_sentence.split()) >= 3 and
                    any(word in potential_sentence.lower() for word in ['the', 'is', 'are', 'was', 'were', 'and', 'but', 'for'])):
                    return potential_sentence

        # Son çare: tüm metindeki en uzun tırnak içi İngilizce metni bul
        all_quotes = re.findall(r'"([^"]{20,})"', ai_result)
        if all_quotes:
            longest_quote = max(all_quotes, key=len)
            english_indicators = ['the', 'is', 'are', 'was', 'were', 'and', 'but', 'for', 'with', 'that', 'this']
            if any(indicator in longest_quote.lower() for indicator in english_indicators):
                return longest_quote.strip()

        return "Cümle bulunamadı"
