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


if __name__ == "__main__":
    unittest.main()
