#!/usr/bin/env python3
"""Çevrimdışı OPUS-MT çeviri testi."""

import os
import sys
import threading
import unittest
from unittest.mock import MagicMock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "src")
if SRC not in sys.path:
    sys.path.insert(0, SRC)

from offline_translator import OfflineTranslator


class TestOfflineTranslator(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        model_path = OfflineTranslator.resolve_model_path()
        if not os.path.isdir(model_path):
            raise unittest.SkipTest(f"Çevrimdışı model klasörü yok: {model_path}")
        missing = OfflineTranslator.missing_modules()
        if missing:
            raise unittest.SkipTest(
                f"Çevrimdışı çeviri bağımlılığı eksik: {', '.join(missing)}"
            )
        cls.translator = OfflineTranslator(model_path)

    def test_translate_hello_world(self):
        result = self.translator.translate("Hello world.")
        self.assertEqual(result.strip(), "Merhaba dünya.")


class TestOfflineTranslatorCache(unittest.TestCase):
    """Çevrimdışı çeviri önbelleği testleri (model gerekmez)."""

    def setUp(self):
        translator = OfflineTranslator.__new__(OfflineTranslator)
        translator.model_path = "/tmp/fake-model"
        translator.translator = MagicMock()
        translator.source_spm = MagicMock()
        translator.target_spm = MagicMock()
        translator.eos_token = "</s>"
        translator.auto_add_source_eos = False
        translator._cache = {}
        translator._cache_lock = threading.Lock()

        translator.source_spm.encode.return_value = ["hello"]
        translator.target_spm.decode.return_value = "merhaba"
        fake_result = MagicMock()
        fake_result.hypotheses = [["merhaba"]]
        translator.translator.translate_batch.return_value = [fake_result]

        self.translator = translator

    def test_repeated_call_uses_cache(self):
        first = self.translator.translate("Hello")
        second = self.translator.translate("Hello")
        self.assertEqual(first, second)
        self.assertEqual(
            self.translator.translator.translate_batch.call_count, 1
        )

    def test_clear_cache_empties_cache(self):
        self.translator.translate("Hello")
        self.translator.clear_cache()
        self.assertEqual(self.translator._cache, {})

    def test_after_clear_cache_translates_again(self):
        self.translator.translate("Hello")
        self.translator.clear_cache()
        self.translator.translate("Hello")
        self.assertEqual(
            self.translator.translator.translate_batch.call_count, 2
        )


if __name__ == "__main__":
    unittest.main()
