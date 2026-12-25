#!/usr/bin/env python3
"""Anki CSV ve Quizlet TXT içe aktarma testleri."""

import os
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from src.data_loader import WordDataLoader


ANIK_SAMPLE = "Front;Back;Example\nbank;banka;The bank was closed.\nrun;koşmak;They run fast.\n\n"

QUIZLET_SAMPLE = "bank\tbanka\nrun\tkoşmak\n"


class TestImportFormats(unittest.TestCase):
    def setUp(self):
        self.loader = object.__new__(WordDataLoader)

    def test_anki_csv_parses(self):
        path = os.path.join(tempfile.mkdtemp(prefix="kelimeogren-anki-"), "anki.csv")
        with open(path, "w", encoding="utf-8") as f:
            f.write(ANIK_SAMPLE)
        entries = self.loader.load_entries_from_anki_csv(path)
        self.assertEqual(len(entries), 2)
        self.assertEqual(entries[0].english, "bank")
        self.assertEqual(entries[0].turkish, "banka")
        self.assertEqual(entries[0].sentence, "The bank was closed.")
        self.assertEqual(entries[1].english, "run")
        self.assertEqual(entries[1].sentence, "They run fast.")

    def test_anki_csv_rejects_wrong_header(self):
        path = os.path.join(tempfile.mkdtemp(prefix="kelimeogren-anki-"), "bad.csv")
        with open(path, "w", encoding="utf-8") as f:
            f.write("A;B;C\nx;y;z\n")
        with self.assertRaises(ValueError):
            self.loader.load_entries_from_anki_csv(path)

    def test_anki_csv_skips_blank_rows(self):
        path = os.path.join(tempfile.mkdtemp(prefix="kelimeogren-anki-"), "anki.csv")
        with open(path, "w", encoding="utf-8") as f:
            f.write("Front;Back;Example\n;yok\nbank;banka\n")
        entries = self.loader.load_entries_from_anki_csv(path)
        self.assertEqual(len(entries), 1)
        self.assertEqual(entries[0].english, "bank")

    def test_quizlet_txt_parses(self):
        path = os.path.join(tempfile.mkdtemp(prefix="kelimeogren-quizlet-"), "deck.txt")
        with open(path, "w", encoding="utf-8") as f:
            f.write(QUIZLET_SAMPLE)
        entries = self.loader.load_entries_from_quizlet_txt(path)
        self.assertEqual(len(entries), 2)
        self.assertEqual(entries[0].english, "bank")
        self.assertEqual(entries[0].turkish, "banka")
        self.assertEqual(entries[1].english, "run")

    def test_quizlet_txt_rejects_malformed_row(self):
        path = os.path.join(tempfile.mkdtemp(prefix="kelimeogren-quizlet-"), "bad.txt")
        with open(path, "w", encoding="utf-8") as f:
            f.write("bank\n")
        with self.assertRaises(ValueError):
            self.loader.load_entries_from_quizlet_txt(path)

    def test_quizlet_txt_skips_comments(self):
        path = os.path.join(tempfile.mkdtemp(prefix="kelimeogren-quizlet-"), "deck.txt")
        with open(path, "w", encoding="utf-8") as f:
            f.write("# comment line\nbank\tbanka\n")
        entries = self.loader.load_entries_from_quizlet_txt(path)
        self.assertEqual(len(entries), 1)


if __name__ == "__main__":
    unittest.main()
