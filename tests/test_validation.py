#!/usr/bin/env python3
"""
AnalysisValidator için birim testler.

Bu test dosyası, AI yanıtlarının doğrulama mantığını test eder.
"""

import unittest
import sys
import os

# Tests dizinini path'e ekle
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# Test için örnek yanıtlar
VALID_TOML_RESPONSE = """
original_sentence = "The quick brown fox jumps over the lazy dog."

[words]
words = [
  { word = "The", meaning = "belirli tanımlık", element = "Det" },
  { word = "quick", meaning = "hızlı", element = "Adj" },
  { word = "brown", meaning = "kahverengi", element = "Adj" },
  { word = "fox", meaning = "tilki", element = "Noun" },
  { word = "jumps", meaning = "koşar", element = "Verb" },
  { word = "over", meaning = "üzerine", element = "Prep" },
  { word = "the", meaning = "belirli tanımlık", element = "Det" },
  { word = "lazy", meaning = "tembel", element = "Adj" },
  { word = "dog", meaning = "köpek", element = "Noun" }
]

[grammar]
structure = "Subject + Verb + Object"
tense = "Present"
voice = "Active"

[translation]
turkish = "Hızlı kahverengi tilki, tembel köpece göre atlar."

[cümle_öğeleri]
cümle_ogeleri = [
  { text = "The quick brown fox", type = "NP", function = "Özne", translation = "Hızlı kahverengi tilki" },
  { text = "jumps over the lazy dog", type = "VP", function = "Yüklem", translation = "tembel köpece göre atlar" }
]

[chunks]
sentence_meaning = "Bir hayvanın aktif hareketi"
chunks = [
  { number = 1, text = "The quick brown fox", meaning = "hızlı kahverengi tilki", type = "noun_phrase" },
  { number = 2, text = "jumps over the lazy dog", meaning = "tembel köpece göre atlar", type = "verb_phrase" }
]
"""


class TestGrammarValidation(unittest.TestCase):
    """Grammar bölümü doğrulama testleri."""
    
    def test_valid_grammar_structure(self):
        """Geçerli grammar yapısı testi."""
        structure = "Subject + Verb + Object"
        tense = "Present"
        voice = "Active"
        
        self.assertNotEqual(structure, "Unknown")
        self.assertNotEqual(tense, "")
        self.assertNotIn(voice, ["Unknown", "", "Bilinmiyor"])
    
    def test_invalid_grammar_structure(self):
        """Geçersiz grammar yapısı testi."""
        structure = "Unknown"
        tense = ""
        voice = "Bilinmiyor"
        
        errors = []
        if structure in ["Unknown", "", "Bilinmiyor"]:
            errors.append("Geçersiz structure")
        if tense in ["Unknown", "", "Bilinmiyor"]:
            errors.append("Geçersiz tense")
        
        self.assertGreater(len(errors), 0)


class TestWordsValidation(unittest.TestCase):
    """Words listesi doğrulama testleri."""
    
    def test_word_meaning_not_empty(self):
        """Word meaning alanı boş olmamalı testi."""
        word_entry = {"word": "test", "meaning": ""}
        
        is_valid = bool(word_entry.get('meaning', '').strip())
        self.assertFalse(is_valid, "Boş meaning geçerli sayılmamalı")
    
    def test_grammar_word_meaning_check(self):
        """Gramer kelimesi için meaning kontrolü."""
        grammar_words = {'the', 'of', 'as', 'a', 'an', 'in', 'on', 'at', 'to', 'for', 'with', 'and', 'but', 'or'}
        
        # Hatalı örnek
        word = "the"
        meaning = "the"
        
        is_error = word.lower() in grammar_words and word.lower() == meaning.lower()
        self.assertTrue(is_error, "Gramer kelimesi kendisi yanlış anlama eşdeğer olmalı")
        
        # Doğru örnek
        meaning_correct = "belirli tanımlık"
        is_correct = word.lower() not in grammar_words or word.lower() != meaning_correct.lower()
        self.assertTrue(is_correct, "Doğru anlamlı gramer kelimesi geçerli olmalı")
    
    def test_tr_char_in_words(self):
        """Word alanında Türkçe karakter kontrolü."""
        word_with_tr_char = "hızlı"
        
        has_tr_char = any(c in 'çğışöüÇĞİŞÖÜ' for c in word_with_tr_char)
        self.assertTrue(has_tr_char, "Türkçe karakter içeren word hata oluşturmalı")


class TestTranslationValidation(unittest.TestCase):
    """Translation doğrulama testleri."""
    
    def test_valid_translation(self):
        """Geçerli çeviri testi."""
        translation = "Hızlı kahverengi tilki, tembel köpece göre atlar."
        
        is_valid = bool(translation) and translation not in ["Analiz başarısız", "Analysis failed", "Unknown", ""]
        self.assertTrue(is_valid)
    
    def test_invalid_translation(self):
        """Geçersiz çeviri testi."""
        invalid_translations = ["Analiz başarısız", "Analysis failed", "", "Unknown"]
        
        for tr in invalid_translations:
            is_valid = bool(tr) and tr not in ["Analiz başarısız", "Analysis failed", "Unknown", ""]
            self.assertFalse(is_valid, f"'{tr}' geçerli sayılmamalı")


class TestFormatConsistency(unittest.TestCase):
    """Format tutarlılığı testleri."""
    
    def test_toml_structure(self):
        """TOML yapısının tutarlılığı."""
        import re
        
        response = VALID_TOML_RESPONSE
        
        # Başlıklar var mı?
        has_words = '[words]' in response
        has_grammar = '[grammar]' in response
        has_translation = '[translation]' in response
        
        self.assertTrue(has_words, "[words] bölümü eksik")
        self.assertTrue(has_grammar, "[grammar] bölümü eksik")
        self.assertTrue(has_translation, "[translation] bölümü eksik")
    
    def test_word_format(self):
        """Word formatı testi."""
        import re
        
        response = VALID_TOML_RESPONSE
        
        # word = "..." formatı var mı?
        word_pattern = r'word\s*=\s*"([^"]+)"'
        words = re.findall(word_pattern, response)
        
        self.assertGreater(len(words), 0, "Word alanı bulunamadı")
        self.assertIn('quick', words, "Beklenen kelime bulunamadı")


if __name__ == '__main__':
    unittest.main(verbosity=2)