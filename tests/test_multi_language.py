#!/usr/bin/env python3
"""TTS testleri (espeak/say komutlarının kullanımı)."""

import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from src.data_loader import WordDataLoader
from src.models import WordEntry


class TestMultiLanguage(unittest.TestCase):
    def test_word_entry_has_default_language(self):
        entry = WordEntry(english="bank", turkish="banka", sentence="")
        self.assertEqual(entry.language, "İngilizce→Türkçe")

    def test_anki_csv_loader_sets_language(self):
        import tempfile, os
        with tempfile.NamedTemporaryFile("w", suffix=".csv", delete=False, encoding="utf-8") as f:
            f.write("Front;Back;Example\nbank;banka;The bank was closed.\n")
            path = f.name
        try:
            entries = WordDataLoader().load_entries_from_anki_csv(path)
            self.assertEqual(len(entries), 1)
            self.assertEqual(entries[0].language, "İngilizce→Türkçe")
        finally:
            os.unlink(path)

    def test_quizlet_loader_sets_language(self):
        import tempfile, os
        with tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False, encoding="utf-8") as f:
            f.write("bank\tbanka\n")
            path = f.name
        try:
            entries = WordDataLoader().load_entries_from_quizlet_txt(path)
            self.assertEqual(len(entries), 1)
            self.assertEqual(entries[0].language, "İngilizce→Türkçe")
        finally:
            os.unlink(path)


class TestWordValidation(unittest.TestCase):
    def _new_loader(self):
        return object.__new__(WordDataLoader)

    def test_is_turkish_word_detects_turkish_chars(self):
        loader = self._new_loader()
        self.assertTrue(loader._is_turkish_word("çalışmak"))
        self.assertTrue(loader._is_turkish_word("öğrenmek"))
        self.assertFalse(loader._is_turkish_word("study"))
        self.assertFalse(loader._is_turkish_word(""))

    def test_is_valid_word_entry_rejects_numbers_and_empty(self):
        loader = self._new_loader()
        self.assertFalse(loader._is_valid_word_entry(""))
        self.assertFalse(loader._is_valid_word_entry("   "))
        self.assertFalse(loader._is_valid_word_entry("123"))
        self.assertTrue(loader._is_valid_word_entry("bank"))

    def test_punctuation_meaning_known_and_unknown(self):
        loader = self._new_loader()
        self.assertIn("nokta", loader.get_punctuation_meaning("."))
        self.assertIn("noktalama", loader.get_punctuation_meaning("§"))

    def test_calculate_cefr_returns_question_for_invalid(self):
        loader = self._new_loader()
        self.assertEqual(loader._calculate_cefr(""), "?")
        self.assertEqual(loader._calculate_cefr("123"), "?")


class TestOfflineTranslatorSmoke(unittest.TestCase):
    def test_missing_modules_is_list(self):
        from src.offline_translator import OfflineTranslator
        self.assertIsInstance(OfflineTranslator.missing_modules(), list)


if __name__ == "__main__":
    unittest.main()
