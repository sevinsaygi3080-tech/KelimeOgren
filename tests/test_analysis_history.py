#!/usr/bin/env python3
"""Cümle analizi geçmişi testleri (veri katmanı)."""

import importlib.util
import os
import sys
import tempfile
import types
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "src")
if SRC not in sys.path:
    sys.path.insert(0, SRC)

try:
    import tomllib
except ImportError:
    import tomli as tomllib


def _ensure_tenacity_stub():
    if "tenacity" in sys.modules:
        return
    try:
        import tenacity  # noqa: F401
        return
    except ImportError:
        pass
    stub = types.ModuleType("tenacity")
    stub.retry = lambda *a, **k: (lambda func: func)
    stub.stop_after_attempt = lambda *a, **k: None
    stub.wait_exponential = lambda *a, **k: None
    stub.retry_if_exception_type = lambda *a, **k: None
    sys.modules["tenacity"] = stub


def _load_app_module():
    _ensure_tenacity_stub()
    tmp_dir = tempfile.mkdtemp(prefix="kelimeogren-history-test-")
    old_data_dir = os.environ.get("KELIMEOGREN_DATA_DIR")
    os.environ["KELIMEOGREN_DATA_DIR"] = tmp_dir
    try:
        spec = importlib.util.spec_from_file_location(
            "kelime_ogren_history_app",
            os.path.join(ROOT, "kelime_ogren-v101.py"),
        )
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module
    except (ImportError, SystemExit):
        return None
    finally:
        if old_data_dir is None:
            os.environ.pop("KELIMEOGREN_DATA_DIR", None)
        else:
            os.environ["KELIMEOGREN_DATA_DIR"] = old_data_dir


SAMPLE = (
    '[s_old111]\n'
    'original_sentence = "Old sentence here."\n'
    'timestamp = "2026-01-01 09:00:00"\n'
    'type = "sentence_analysis"\n'
    'grammar_structure = "Subject + Verb"\n'
    'grammar_tense = "Past Simple"\n'
    'grammar_voice = "Active"\n'
    'translation = "Eski cümle."\n'
    'ai_provider = "groq"\n\n'
    '[[s_old111.words]]\n'
    'word = "old"\n'
    'meaning = "eski"\n'
    'element = "sıfat"\n\n'
    '[s_new222]\n'
    'original_sentence = "New sentence here."\n'
    'timestamp = "2026-02-02 10:00:00"\n'
    'type = "sentence_analysis"\n'
    'translation = "Yeni cümle."\n\n'
    '[[s_new222.words]]\n'
    'word = "new"\n'
    'meaning = "yeni"\n\n'
    '[[s_new222.words]]\n'
    'word = "sentence"\n'
    'meaning = "cümle"\n\n'
    '[[s_mid333]]\n'
    'original_sentence = "Middle array style."\n'
    'timestamp = "2026-01-15 12:00:00"\n'
    'translation = "Orta cümle."\n\n'
    '[[s_mid333.words]]\n'
    'word = "middle"\n'
    'meaning = "orta"\n'
)


class TestAnalysisHistoryData(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.module = _load_app_module()
        if cls.module is None:
            raise unittest.SkipTest("Uygulama bağımlılıkları eksik")

    def setUp(self):
        loader = object.__new__(self.module.WordDataLoader)
        self.loader = loader
        self.path = self.module.data_path("kelimeler.toml")
        if os.path.exists(self.path):
            os.remove(self.path)
        with open(self.path, "w", encoding="utf-8") as f:
            f.write(SAMPLE)

    def test_list_returns_all_sections_newest_first(self):
        items = self.loader.list_saved_sentence_analyses()
        self.assertEqual([i["key"] for i in items], ["s_new222", "s_mid333", "s_old111"])
        self.assertEqual(items[0]["sentence"], "New sentence here.")
        self.assertEqual(items[0]["word_count"], 2)
        self.assertEqual(items[1]["sentence"], "Middle array style.")
        self.assertEqual(items[2]["word_count"], 1)
        self.assertEqual(items[2]["translation"], "Eski cümle.")

    def test_list_empty_when_file_missing(self):
        self.assertEqual(self.loader.list_saved_sentence_analyses(filename="yok.toml"), [])

    def test_get_by_key(self):
        saved = self.loader.get_saved_sentence_analysis_by_key("s_old111")
        self.assertIsNotNone(saved)
        self.assertEqual(saved["sentence"], "Old sentence here.")
        self.assertEqual(saved["grammar"]["tense"], "Past Simple")
        self.assertIsNone(self.loader.get_saved_sentence_analysis_by_key("s_missing"))

    def test_delete_removes_whole_section_with_words(self):
        self.assertTrue(self.loader.delete_sentence_analysis("s_old111"))

        # Dosya hâlâ geçerli TOML olmalı ve silinen kayıt tümüyle gitmeli
        with open(self.path, "rb") as f:
            data = tomllib.load(f)
        self.assertNotIn("s_old111", data)
        self.assertIn("s_new222", data)
        self.assertIn("s_mid333", data)

        items = self.loader.list_saved_sentence_analyses()
        self.assertEqual([i["key"] for i in items], ["s_new222", "s_mid333"])
        self.assertEqual(len(items[0]["words"]), 2)

    def test_delete_middle_and_last_sections(self):
        self.assertTrue(self.loader.delete_sentence_analysis("s_mid333"))
        self.assertTrue(self.loader.delete_sentence_analysis("s_new222"))
        items = self.loader.list_saved_sentence_analyses()
        self.assertEqual([i["key"] for i in items], ["s_old111"])

    def test_delete_unknown_key_returns_false(self):
        self.assertFalse(self.loader.delete_sentence_analysis("s_unknown"))


if __name__ == "__main__":
    unittest.main()
