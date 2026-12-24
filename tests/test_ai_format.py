#!/usr/bin/env python3
"""
AI Format Engine için birim testler.

Bu test dosyası, AIFormatEngine sınıfının farklı formatlardaki verileri
doğru şekilde işleyip ayıkladığını test eder.
"""

import unittest
import sys
import os

# Tests dizinini path'e ekle
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

try:
    from ai_format_engine import AIFormatEngine
except ImportError:
    from src.ai_format_engine import AIFormatEngine


class TestAIFormatEngine(unittest.TestCase):
    """AIFormatEngine sınıfı için testler."""
    
    def setUp(self):
        """Her test için engine örneği oluştur."""
        self.engine = AIFormatEngine()
    
    def test_parse_words_basic(self):
        """Temel words parsing testi."""
        text = """
        [words]
        words = [
          { word = "example", meaning = "örnek", element = "Noun" },
          { word = "test", meaning = "test", element = "Noun" }
        ]
        """
        words = self.engine.parse_words_from_analysis(text)
        
        self.assertEqual(len(words), 2)
        self.assertEqual(words[0]['word'], 'example')
        self.assertEqual(words[0]['meaning'], 'örnek')
        self.assertEqual(words[0]['element'], 'Noun')
    
    def test_parse_words_empty(self):
        """Boş metin için words parsing testi."""
        words = self.engine.parse_words_from_analysis("")
        self.assertEqual(words, [])
        
        words = self.engine.parse_words_from_analysis(None)
        self.assertEqual(words, [])
    
    def test_parse_chunks(self):
        """Chunk parsing testi."""
        text = """
        [chunks]
        sentence_meaning = "Cümlenin tamamlanması"
        chunks = [
          { number = 1, text = "quick", meaning = "hızlı", type = "adjective" },
          { number = 2, text = "brown", meaning = "kahverengi", type = "adjective" }
        ]
        """
        chunks = self.engine.parse_chunks_from_analysis(text)
        
        self.assertEqual(len(chunks), 2)
        self.assertEqual(chunks[0]['text'], 'quick')
        self.assertEqual(chunks[0]['meaning'], 'hızlı')
        self.assertEqual(chunks[0]['type'], 'adjective')
    
    def test_parse_grammar(self):
        """Grammar parsing testi."""
        text = """
        [grammar]
        structure = "Subject + Verb + Object"
        tense = "Present"
        voice = "Active"
        """
        grammar = self.engine.parse_grammar_from_analysis(text)
        
        self.assertEqual(grammar['structure'], 'Subject + Verb + Object')
        self.assertEqual(grammar['tense'], 'Present')
        self.assertEqual(grammar['voice'], 'Active')
    
    def test_parse_translation(self):
        """Translation parsing testi."""
        text = """
        [translation]
        turkish = "Cümlenin Türkçe çevirisi"
        """
        translation = self.engine.parse_translation_from_analysis(text)
        
        self.assertEqual(translation, 'Cümlenin Türkçe çevirisi')
    
    def test_parse_sentence_elements(self):
        """Sentence elements parsing testi."""
        text = """
        [cümle_öğeleri]
        cümle_ogeleri = [
          { text = "She", type = "NP", function = "Özne", translation = "O" },
          { text = "runs", type = "VP", function = "Yüklem", translation = "koşar" }
        ]
        """
        elements = self.engine.parse_sentence_elements(text)
        
        self.assertEqual(len(elements), 2)
        self.assertEqual(elements[0]['text'], 'She')
        self.assertEqual(elements[0]['type'], 'NP')
        self.assertEqual(elements[0]['function'], 'Özne')
    
    def test_validate_and_clean_valid(self):
        """Geçerli metin doğrulama testi."""
        text = "This is a valid AI response with some content."
        self.assertTrue(self.engine.validate_and_clean(text))
    
    def test_validate_and_clean_invalid(self):
        """Geçersiz metin doğrulama testi."""
        self.assertFalse(self.engine.validate_and_clean(""))
        self.assertFalse(self.engine.validate_and_clean(None))
        self.assertFalse(self.engine.validate_and_clean("   "))


class TestAIFormatEngineIntegration(unittest.TestCase):
    """AIFormatEngine entegrasyon testleri."""
    
    def setUp(self):
        """Her test için engine örneği oluştur."""
        self.engine = AIFormatEngine()
    
    def test_full_analysis_parsing(self):
        """Tam cümle analizi parsing testi."""
        text = """
[words]
words = [
  { word = "The", meaning = "belirli tanımlık", element = "Det" },
  { word = "quick", meaning = "hızlı", element = "Adj" },
  { word = "brown", meaning = "kahverengi", element = "Adj" },
  { word = "fox", meaning = "tilki", element = "Noun" }
]

[grammar]
structure = "Subject + Verb + Object"
tense = "Present"
voice = "Active"

[translation]
turkish = "Hızlı kahverengi tilki."

[chunks]
sentence_meaning = "Cümlenin anlamı"
chunks = [
  { number = 1, text = "The quick brown", meaning = "hızlı kahverengi", type = "noun_phrase" }
]
"""
        
        # Tüm bölümleri ayrıştır
        words = self.engine.parse_words_from_analysis(text)
        grammar = self.engine.parse_grammar_from_analysis(text)
        translation = self.engine.parse_translation_from_analysis(text)
        chunks = self.engine.parse_chunks_from_analysis(text)
        
        # Doğrulamalar
        self.assertEqual(len(words), 4)
        self.assertEqual(grammar['tense'], 'Present')
        self.assertTrue(len(translation) > 0, "Çeviri boş olmamalı")
        self.assertEqual(len(chunks), 1)


if __name__ == '__main__':
    unittest.main(verbosity=2)