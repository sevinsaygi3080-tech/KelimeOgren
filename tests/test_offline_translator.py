#!/usr/bin/env python3
"""Çevrimdışı OPUS-MT çeviri testi."""

import importlib.util
import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "src")
if SRC not in sys.path:
    sys.path.insert(0, SRC)

from offline_translator import OfflineTranslator


class TestOfflineTranslator(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        model_path = os.environ.get("KELIMEOGREN_OFFLINE_MODEL")
        if not model_path:
            raise unittest.SkipTest("KELIMEOGREN_OFFLINE_MODEL ayarlı değil")
        for module in ("ctranslate2", "sentencepiece"):
            if importlib.util.find_spec(module) is None:
                raise unittest.SkipTest(f"Çevrimdışı çeviri bağımlılığı eksik: {module}")
        cls.translator = OfflineTranslator(model_path)

    def test_translate_hello_world(self):
        result = self.translator.translate("Hello world.")
        self.assertEqual(result.strip(), "Merhaba dünya.")


if __name__ == "__main__":
    unittest.main()
