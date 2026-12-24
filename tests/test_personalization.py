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


class TestPersonalizationEngine(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.module = _load_app_module()
        if cls.module is None:
            raise unittest.SkipTest("Uygulama bağımlılıkları eksik")

    def test_score_from_stats(self):
        engine = self.module.PersonalizationEngine({
            "bank": {"correct": 1, "total": 2},
            "run": {"correct": 2, "total": 2},
        })
        self.assertEqual(engine.score("Bank"), 0.5)
        self.assertEqual(engine.score("run"), 1.0)

    def test_score_without_data_returns_none(self):
        engine = self.module.PersonalizationEngine({})
        self.assertIsNone(engine.score("bank"))
        self.assertIsNone(engine.score(None))

    def test_rank_orders_lowest_score_first(self):
        engine = self.module.PersonalizationEngine({
            "bank": {"correct": 0, "total": 2},
            "run": {"correct": 2, "total": 2},
        })
        self.assertEqual(engine.rank(["bank", "run"]), ["bank", "run"])

    def test_rank_appends_words_without_data(self):
        engine = self.module.PersonalizationEngine({
            "run": {"correct": 2, "total": 2},
        })
        self.assertEqual(engine.rank(["bank", "run"]), ["run", "bank"])


class TestShowPersonalization(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.module = _load_app_module()
        if cls.module is None:
            raise unittest.SkipTest("Uygulama bağıklılıkları eksik")

    def test_warns_without_entries(self):
        dummy = types.SimpleNamespace(entries=[])
        with mock.patch("src.ui.messagebox") as messagebox:
            self.module.MainApp.show_personalization(dummy)
        messagebox.showwarning.assert_called_once()

    def test_shows_ranked_words_with_scores(self):
        entry = types.SimpleNamespace(english="bank")
        dummy = types.SimpleNamespace(
            entries=[entry],
            learning_stats=types.SimpleNamespace(stats={"bank": {"correct": 1, "total": 2}}),
        )
        with mock.patch("src.ui.messagebox") as messagebox:
            self.module.MainApp.show_personalization(dummy)
        args = messagebox.showinfo.call_args[0]
        text = args[1]
        self.assertIn("bank", text)
        self.assertIn("50%", text)
