#!/usr/bin/env python3
"""Ayrılmış data_loader modülleri için doğrudan testler."""

import os
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from src.data_loader import WordDataLoader
from src.data_loader_ai_content import AiContentMixin
from src.data_loader_file_ops import FileOpsMixin
from src.data_loader_proper_nouns import ProperNounsMixin
from src.data_loader_word_validation import WordValidationMixin


class TestDataLoaderFacade(unittest.TestCase):
    def test_facade_inherits_split_mixins(self):
        self.assertTrue(issubclass(WordDataLoader, FileOpsMixin))
        self.assertTrue(issubclass(WordDataLoader, ProperNounsMixin))
        self.assertTrue(issubclass(WordDataLoader, WordValidationMixin))
        self.assertTrue(issubclass(WordDataLoader, AiContentMixin))

class TestFileOpsMixin(unittest.TestCase):
    def test_get_file_hash_changes_with_content(self):
        loader = object.__new__(WordDataLoader)
        with tempfile.NamedTemporaryFile("w", delete=False, encoding="utf-8") as f:
            f.write("hello")
            path = f.name
        try:
            first = loader.get_file_hash(path)
            with open(path, "w", encoding="utf-8") as f:
                f.write("hello world")
            second = loader.get_file_hash(path)
            self.assertIsInstance(first, str)
            self.assertNotEqual(first, second)
        finally:
            os.unlink(path)

    def test_should_reload_file_when_path_changes(self):
        loader = object.__new__(WordDataLoader)
        loader.last_file_path = "/tmp/a.toml"
        loader.last_file_hash = "abc"
        loader.last_modification_time = 1
        self.assertTrue(loader.should_reload_file("/tmp/b.toml"))


class TestProperNounsMixin(unittest.TestCase):
    def test_is_probably_proper_noun_common_word_false(self):
        loader = object.__new__(WordDataLoader)
        loader.user_approved_nouns = {}
        loader.COMMON_WORDS = {"bank"}
        loader.DEFAULT_PROPER_NOUNS = {"tehran"}
        self.assertFalse(loader.is_probably_proper_noun("bank", "The bank was closed."))

    def test_is_probably_proper_noun_default_proper_true(self):
        loader = object.__new__(WordDataLoader)
        loader.user_approved_nouns = {}
        loader.COMMON_WORDS = set()
        loader.DEFAULT_PROPER_NOUNS = {"tehran"}
        self.assertTrue(loader.is_probably_proper_noun("Tehran", "I went to Tehran."))


class TestWordValidationMixin(unittest.TestCase):
    def test_is_valid_word_entry_and_turkish_detection(self):
        loader = object.__new__(WordDataLoader)
        self.assertTrue(loader._is_valid_word_entry("bank"))
        self.assertFalse(loader._is_valid_word_entry("123"))
        self.assertTrue(loader._is_turkish_word("çiçek"))
        self.assertFalse(loader._is_turkish_word("flower"))

    def test_calculate_cefr_returns_question_for_invalid(self):
        loader = object.__new__(WordDataLoader)
        self.assertEqual(loader._calculate_cefr(""), "?")
        self.assertEqual(loader._calculate_cefr("123"), "?")


class TestAiContentMixin(unittest.TestCase):
    def test_save_ai_content_auto_writes_toml(self):
        loader = object.__new__(WordDataLoader)
        with tempfile.TemporaryDirectory() as tmp:
            target = os.path.join(tmp, "ai_aciklamalar.toml")
            # data_path çağrısını hedef dosyaya yönlendir
            from src import data_loader_ai_content as ai_mod
            original = ai_mod.data_path
            ai_mod.data_path = lambda name: target
            try:
                loader.save_ai_content_auto("bank", "kısa açıklama", content_type="explanation")
            finally:
                ai_mod.data_path = original
            with open(target, encoding="utf-8") as f:
                text = f.read()
            self.assertIn("timestamp =", text)
            self.assertIn("content =", text)


if __name__ == "__main__":
    unittest.main()


class TestTomlReadCache(unittest.TestCase):
    def test_cache_misses_when_size_changes_at_same_mtime(self):
        loader = object.__new__(WordDataLoader)
        with tempfile.NamedTemporaryFile("w", delete=False, encoding="utf-8", suffix=".toml") as f:
            f.write("value = 1\n")
            path = f.name
        try:
            first = loader._read_toml_data(path)
            self.assertEqual(first["value"], 1)
            cached_mtime = os.path.getmtime(path)

            # Rewrite with different content and a different file size.
            with open(path, "w", encoding="utf-8") as f:
                f.write("value = 2222222222\n")
            # Keep mtime identical to force the cache to rely on size.
            os.utime(path, (cached_mtime, cached_mtime))

            second = loader._read_toml_data(path)
            self.assertEqual(second["value"], 2222222222)
            self.assertEqual(loader._toml_read_cache[2], os.path.getsize(path))
        finally:
            os.unlink(path)


class TestTomlReadCacheReuse(unittest.TestCase):
    def test_cache_reuses_data_when_path_mtime_size_unchanged(self):
        loader = object.__new__(WordDataLoader)
        with tempfile.NamedTemporaryFile("w", delete=False, encoding="utf-8", suffix=".toml") as f:
            f.write("value = 1\n")
            path = f.name
        try:
            first = loader._read_toml_data(path)
            self.assertEqual(first["value"], 1)
            cached_mtime = os.path.getmtime(path)

            # Rewrite with different content but the same byte size and mtime.
            with open(path, "w", encoding="utf-8") as f:
                f.write("value = 2\n")
            os.utime(path, (cached_mtime, cached_mtime))

            second = loader._read_toml_data(path)
            # Cached (stale) data is reused because key is unchanged.
            self.assertIs(second, first)
            self.assertEqual(second["value"], 1)
        finally:
            os.unlink(path)


class TestTomlReadCacheClear(unittest.TestCase):
    def test_clear_toml_read_cache_resets_cache(self):
        loader = object.__new__(WordDataLoader)
        loader._toml_read_cache = ("path", 1.0, 10, {"value": 1})
        loader._clear_toml_read_cache()
        self.assertIsNone(loader._toml_read_cache)

    def test_clear_alias_resets_cache(self):
        loader = object.__new__(WordDataLoader)
        loader._toml_read_cache = ("path", 1.0, 10, {"value": 1})
        loader.clear_toml_read_cache()
        self.assertIsNone(loader._toml_read_cache)
