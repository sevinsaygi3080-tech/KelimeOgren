#!/usr/bin/env python3
"""TTS testleri (espeak/say komutlarının kullanımı)."""

import importlib.util
import os
import sys
import tempfile
import types
import unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "src")
if SRC not in sys.path:
    sys.path.insert(0, SRC)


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
    tmp_dir = tempfile.mkdtemp(prefix="kelimeogren-tts-test-")
    old_data_dir = os.environ.get("KELIMEOGREN_DATA_DIR")
    os.environ["KELIMEOGREN_DATA_DIR"] = tmp_dir
    try:
        spec = importlib.util.spec_from_file_location(
            "kelime_ogren_tts_app",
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




class TestMultiLanguage(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.module = _load_app_module()
        if cls.module is None:
            raise unittest.SkipTest("Uygulama bağımlılıkları eksik")

    def test_word_entry_has_default_language(self):
        entry = self.module.WordEntry(english="bank", turkish="banka", sentence="")
        self.assertEqual(entry.language, "İngilizce→Türkçe")

    def test_anki_csv_loader_sets_language(self):
        import tempfile, os
        with tempfile.NamedTemporaryFile("w", suffix=".csv", delete=False, encoding="utf-8") as f:
            f.write("Front;Back;Example\nbank;banka;The bank was closed.\n")
            path = f.name
        try:
            entries = self.module.WordDataLoader().load_entries_from_anki_csv(path)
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
            entries = self.module.WordDataLoader().load_entries_from_quizlet_txt(path)
            self.assertEqual(len(entries), 1)
            self.assertEqual(entries[0].language, "İngilizce→Türkçe")
        finally:
            os.unlink(path)


if __name__ == "__main__":
    unittest.main()
