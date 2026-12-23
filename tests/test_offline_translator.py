#!/usr/bin/env python3
"""Çevrimdışı OPUS-MT çeviri testi."""

import json
import os
import sys
import tempfile
import threading
import unittest
from unittest.mock import MagicMock, patch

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
        cls.translator = OfflineTranslator(model_path, persist_cache=False)

    def test_translate_hello_world(self):
        result = self.translator.translate("Hello world.")
        self.assertEqual(result.strip(), "Merhaba dünya.")


class TestOfflineTranslatorErrors(unittest.TestCase):
    """Eksik paket/model hataları testleri (model gerekmez)."""

    def test_missing_packages_error_message(self):
        with patch.object(
            OfflineTranslator, "missing_modules", return_value=["ctranslate2", "sentencepiece"]
        ):
            with self.assertRaises(RuntimeError) as ctx:
                OfflineTranslator(persist_cache=False)
        message = str(ctx.exception)
        self.assertIn("Gerekli çevrimdışı çeviri paketleri eksik", message)
        self.assertIn("ctranslate2, sentencepiece", message)
        self.assertIn("pip install ctranslate2 sentencepiece", message)

    def test_missing_model_folder_error_message(self):
        with tempfile.TemporaryDirectory(prefix="offline-missing-model-") as tmp_dir:
            missing_path = os.path.join(tmp_dir, "yok")
            with patch.object(OfflineTranslator, "missing_modules", return_value=[]):
                with self.assertRaises(FileNotFoundError) as ctx:
                    OfflineTranslator(missing_path, persist_cache=False)
        message = str(ctx.exception)
        self.assertIn("Çevrimdışı model klasörü bulunamadı", message)
        self.assertIn(missing_path, message)

    def test_missing_model_files_error_message(self):
        with tempfile.TemporaryDirectory(prefix="offline-incomplete-model-") as tmp_dir:
            with open(os.path.join(tmp_dir, "model.bin"), "w", encoding="utf-8") as f:
                f.write("x")
            with patch.object(OfflineTranslator, "missing_modules", return_value=[]):
                with self.assertRaises(FileNotFoundError) as ctx:
                    OfflineTranslator(tmp_dir, persist_cache=False)
            message = str(ctx.exception)
            self.assertIn("eksik dosyalar var", message)
            self.assertIn("config.json", message)
            self.assertIn("source.spm", message)
            self.assertIn(tmp_dir, message)
            self.assertNotIn("model.bin", message)


class TestOfflineTranslatorCache(unittest.TestCase):
    """Çevrimdışı çeviri önbelleği testleri (model gerekmez)."""

    def setUp(self):
        self.tmp_dir = tempfile.mkdtemp(prefix="offline-cache-test-")
        self.cache_path = os.path.join(self.tmp_dir, "translation-cache.json")
        self.translator = self._make_translator(cache_path=self.cache_path)

    def tearDown(self):
        for name in os.listdir(self.tmp_dir):
            try:
                os.remove(os.path.join(self.tmp_dir, name))
            except OSError:
                pass
        try:
            os.rmdir(self.tmp_dir)
        except OSError:
            pass

    def _make_translator(self, cache_path=None, persist_cache=True):
        translator = OfflineTranslator.__new__(OfflineTranslator)
        translator.model_path = "/tmp/fake-model"
        translator.translator = MagicMock()
        translator.source_spm = MagicMock()
        translator.target_spm = MagicMock()
        translator.eos_token = "</s>"
        translator.auto_add_source_eos = False
        translator._cache = {}
        translator._cache_lock = threading.Lock()
        translator._cache_path = cache_path
        translator._max_cache_entries = None

        translator.source_spm.encode.return_value = ["hello"]
        translator.target_spm.decode.return_value = "merhaba"
        fake_result = MagicMock()
        fake_result.hypotheses = [["merhaba"]]
        translator.translator.translate_batch.return_value = [fake_result]
        return translator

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

    def test_translate_saves_to_disk_cache(self):
        self.translator.translate("Hello")
        self.assertTrue(os.path.isfile(self.cache_path))
        with open(self.cache_path, encoding="utf-8") as f:
            data = json.load(f)
        self.assertEqual(data["/tmp/fake-model"]["Hello"], "merhaba")

    def test_disk_cache_loaded_on_start(self):
        self.translator.translate("Hello")
        # Yeni çevirici aynı disk önbelleğini yüklüyor
        translator2 = self._make_translator(cache_path=self.cache_path)
        translator2._load_disk_cache()
        result = translator2.translate("Hello")
        self.assertEqual(result, "merhaba")
        self.assertEqual(translator2.translator.translate_batch.call_count, 0)

    def test_clear_cache_removes_disk_entry(self):
        self.translator.translate("Hello")
        self.translator.clear_cache()
        with open(self.cache_path, encoding="utf-8") as f:
            data = json.load(f)
        self.assertEqual(data.get("/tmp/fake-model", {}), {})

    def test_invalid_disk_cache_is_ignored(self):
        with open(self.cache_path, "w", encoding="utf-8") as f:
            f.write("not json")
        translator2 = self._make_translator(cache_path=self.cache_path)
        translator2._load_disk_cache()
        self.assertEqual(translator2._cache, {})

    def test_disk_cache_persists_across_model_paths(self):
        # Aynı dosyada farklı model yolu ayrı tutulmalı
        self.translator.translate("Hello")
        other = self._make_translator(cache_path=self.cache_path)
        other.model_path = "/tmp/other-model"
        other.target_spm.decode.return_value = "selam"
        other.translate("Hello")
        with open(self.cache_path, encoding="utf-8") as f:
            data = json.load(f)
        self.assertEqual(data["/tmp/fake-model"]["Hello"], "merhaba")
        self.assertEqual(data["/tmp/other-model"]["Hello"], "selam")

    def test_no_disk_write_when_cache_path_none(self):
        translator = self._make_translator(cache_path=None)
        result = translator.translate("Hello")
        self.assertEqual(result, "merhaba")
        self.assertFalse(os.path.exists(self.cache_path))

    def test_cache_evicts_oldest_when_limit_reached(self):
        translator = self._make_translator(cache_path=None)
        translator._max_cache_entries = 2
        translator.translate("A")
        translator.translate("B")
        translator.translate("C")
        self.assertEqual(translator.translator.translate_batch.call_count, 3)
        self.assertNotIn("A", translator._cache)
        self.assertIn("B", translator._cache)
        self.assertIn("C", translator._cache)
        self.assertEqual(len(translator._cache), 2)

    def test_cache_lru_keeps_recently_used(self):
        translator = self._make_translator(cache_path=None)
        translator._max_cache_entries = 2
        translator.translate("A")
        translator.translate("B")
        # A yeniden kullanılıyor, en güncel olmalı
        translator.translate("A")
        translator.translate("C")
        self.assertNotIn("B", translator._cache)
        self.assertIn("A", translator._cache)
        self.assertIn("C", translator._cache)

    def test_clear_cache_respects_limit_after_reload(self):
        translator = self._make_translator(cache_path=self.cache_path)
        translator._max_cache_entries = 1
        translator.translate("A")
        translator.translate("B")
        self.assertEqual(len(translator._cache), 1)
        self.assertNotIn("A", translator._cache)
        # Diskten yükleme de sınırı uygulamalı
        translator2 = self._make_translator(cache_path=self.cache_path)
        translator2._max_cache_entries = 1
        translator2._load_disk_cache()
        self.assertLessEqual(len(translator2._cache), 1)


if __name__ == "__main__":
    unittest.main()
