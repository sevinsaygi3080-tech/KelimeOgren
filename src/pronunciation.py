"""Telaffuz yardımcıları (mixin)."""

try:
    from wordfreq import zipf_frequency
    WORDFREQ_AVAILABLE = True
except ImportError:
    zipf_frequency = None
    WORDFREQ_AVAILABLE = False

from .analysis import _spacy_helper


class PronunciationMixin:
    def get_enhanced_phonetic_pronunciation(self, word) -> str:
        """Gelişmiş fonetik telaffuz sistemi"""
        word_lower = word.lower().strip()
        # Tek birleşik sözlük kullan
        if word_lower in self.phonetic_dict:
            return self.phonetic_dict[word_lower]
        return f"/{word}/"

    def advanced_approximate_pronunciation(self, word) -> str:
        """Gelişmiş yaklaşık telaffuz algoritması"""
        pronunciation = word.lower()
        # Gelişmiş değiştirme kuralları
        advanced_replacements = {
            # Özel kombinasyonlar
            'ch': 'ç', 'sh': 'ş', 'th': 't', 'ph': 'f', 'gh': 'f',
            'tion': 'şın', 'sion': 'jın', 'cial': 'şıl', 'tial': 'şıl',
            'ough': 'of', 'augh': 'of', 'eigh': 'ey', 'igh': 'ay',
            # Sesli harf kalıpları
            'ai': 'ey', 'ay': 'ey', 'ea': 'i', 'ee': 'i', 'ei': 'ay',
            'ie': 'ay', 'oa': 'o', 'oe': 'o', 'ue': 'u', 'ui': 'u',
            'ey': 'i', 'oy': 'oy', 'oi': 'oy',
            # Ünsüz kalıpları
            'ck': 'k', 'dg': 'c', 'tch': 'ç', 'dge': 'c',
            'kn': 'n', 'gn': 'n', 'pn': 'n', 'ps': 's',
            'rh': 'r', 'wr': 'r', 'wh': 'v', 'mb': 'm'
        }
        # Özel kelimeler için öncelikli kontrol
        for pattern, replacement in advanced_replacements.items():
            if pattern in pronunciation:
                pronunciation = pronunciation.replace(pattern, replacement)
        # Temel kurallar (mevcut sistem)
        basic_replacements = {
            'tion': 'şın', 'sion': 'jın', 'ch': 'ç', 'sh': 'ş', 'th': 't',
            'ph': 'f', 'gh': 'f', 'ck': 'k', 'qu': 'kv', 'x': 'ks',
            'y': 'i', 'ee': 'i', 'ea': 'i', 'oo': 'u', 'ou': 'av',
            'ow': 'ov', 'ay': 'ey', 'ai': 'ey', 'ey': 'i', 'ie': 'ay',
            'igh': 'ay', 'oy': 'oy', 'oi': 'oy', 'ar': 'ar', 'er': 'ır',
            'ir': 'ır', 'or': 'or', 'ur': 'ır'
        }
        for eng, phon in basic_replacements.items():
            pronunciation = pronunciation.replace(eng, phon)
        return f"/{pronunciation}/"

    def generate_approximate_pronunciation(self, word) -> str:
        """Yaklaşık telaffuz oluştur - advanced kullan"""
        return self.advanced_approximate_pronunciation(word)

    def get_phonetic_pronunciation(self, word, context="") -> str:
        """Gelişmiş fonetik telaffuz (mevcut fonksiyonun güncellenmiş hali)"""
        word_lower = word.lower().strip()
        
        # 0. Context-aware telaffuz (spaCy POS ile)
        if context and _spacy_helper.available:
            pos = _spacy_helper.get_pos(word, context)
            # Context-aware özel sözlük
            context_pronunciations = {
                ("read", "VERB"): "/riːd/",
                ("read", "NOUN"): "/red/",
                ("tear", "VERB"): "/teər/",
                ("tear", "NOUN"): "/tɪər/",
                ("wind", "VERB"): "/waɪnd/",
                ("wind", "NOUN"): "/wɪnd/",
                ("bow", "VERB"): "/baʊ/",
                ("bow", "NOUN"): "/boʊ/",
                ("sow", "VERB"): "/saʊ/",
                ("sow", "NOUN"): "/soʊ/",
                ("close", "VERB"): "/kloʊz/",
                ("close", "ADJ"): "/kloʊs/",
                ("use", "VERB"): "/juːz/",
                ("use", "NOUN"): "/juːs/",
            }
            key = (word_lower, pos)
            if key in context_pronunciations:
                return context_pronunciations[key]
        
        # 1. Önce gelişmiş IPA sözlüğünde ara
        enhanced_result = self.get_enhanced_phonetic_pronunciation(word_lower)
        if enhanced_result and enhanced_result != "/" + word_lower + "/":
            return enhanced_result
        # 2. Mevcut sistemle devam et
        if word_lower in self.phonetic_dict:
            return self.phonetic_dict[word_lower]
        # 3. Gelişmiş yaklaşık telaffuz
        return self.advanced_approximate_pronunciation(word_lower)

    def get_turkish_approximation(self, word) -> str:
        """Türkçe yaklaşık okunuş"""
        word_lower = word.lower()
        # Özel kelimeler için hazır okunuşlar
        turkish_approx_dict = {
            "apple": "epıl", "book": "buk", "house": "havs", 
            "water": "votır", "beautiful": "bütiful", 
            "information": "informeyşın", "development": "divelıpmınt",
            "experience": "ekspiriıns", "environment": "envayrınmınt",
            "government": "gavırnmınt", "company": "kampıni",
            "system": "sistım", "program": "progırem",
            "question": "kuvesçın", "people": "pipıl",
            "important": "importınt", "different": "difırınt",
            "another": "ınadır", "because": "bikoz",
            "through": "tıru", "thought": "tot", "enough": "inaf",
            "though": "do", "although": "oldou", "throughout": "tıruaut",
            "thorough": "torou", "weather": "vedır", "clothes": "klovz",
            "months": "mants", "sixth": "sikst", "twelfth": "tvelft"
        }
        if word_lower in turkish_approx_dict:
            return turkish_approx_dict[word_lower]
        # Dinamik yaklaşık okunuş
        return self.dynamic_turkish_approximation(word_lower)

    def dynamic_turkish_approximation(self, word) -> str:
        """Dinamik Türkçe yaklaşık okunuş"""
        approx = word
        # Türkçe ses kuralları
        turkish_rules = {
            'th': 't', 'ph': 'f', 'gh': 'f', 'sh': 'ş', 'ch': 'ç',
            'tion': 'şın', 'sion': 'jın', 'cial': 'şıl', 'tial': 'şıl',
            'ough': 'of', 'augh': 'of', 'eigh': 'ey',
            'ai': 'ey', 'ay': 'ey', 'ea': 'i', 'ee': 'i',
            'ie': 'ay', 'oa': 'o', 'oo': 'u', 'ou': 'av',
            'ow': 'ov', 'oy': 'oy', 'ur': 'ör', 'ir': 'ör',
            'er': 'ır', 'ar': 'ar', 'or': 'or'
        }
        for eng, tur in turkish_rules.items():
            approx = approx.replace(eng, tur)
        return approx

    def get_pronunciation_with_details(self, word, context="") -> dict:
        """Detaylı telaffuz bilgisi - telaffuz araçlarını kullanır"""
        word_lower = word.lower().strip()
        
        # 1. IPA (context-aware telaffuz ile)
        ipa = self.get_phonetic_pronunciation(word, context)
        
        # 2. Türkçe yaklaşık okunuş
        turkish_approx = self.get_turkish_approximation(word)
        
        # 3. spaCy POS (context-aware)
        pos = "UNKNOWN"
        if _spacy_helper.available:
            pos = _spacy_helper.get_pos(word, context)
        
        # 4. wordfreq Zipf skoru (zorluk)
        zipf_score = 0.0
        cefr_level = "N/A"
        if WORDFREQ_AVAILABLE:
            zipf_score = zipf_frequency(word_lower, 'en')
            # Zipf'ten CEFR tahmini - _calculate_cefr() ile aynı eşikler
            if zipf_score >= 5.5:
                cefr_level = "A1"
            elif zipf_score >= 4.5:
                cefr_level = "A2"
            elif zipf_score >= 3.5:
                cefr_level = "B1"
            elif zipf_score >= 2.5:
                cefr_level = "B2"
            elif zipf_score >= 1.5:
                cefr_level = "C1"
            elif zipf_score > 0:
                cefr_level = "C2"
            else:
                cefr_level = "?"
        
        # 5. Kural tabanlı yaklaşık telaffuz
        rule_based = self.advanced_approximate_pronunciation(word)
        
        # 6. AI telaffuz zorluğu analizi
        ai_difficulty = "N/A"
        try:
            ai_difficulty = self.ai_assistant.analyze_pronunciation_difficulty(word)
        except (ConnectionError, TimeoutError, ValueError, AttributeError):
            pass  # ignore intentionally
        
        return {
            'word': word,
            'ipa': ipa,
            'turkish_approx': turkish_approx,
            'audio_available': word_lower in self.phonetic_dict,
            'pos': pos,
            'zipf_score': round(zipf_score, 2),
            'cefr_level': cefr_level,
            'rule_based': rule_based,
            'ai_difficulty': ai_difficulty,
            'context': context
        }


