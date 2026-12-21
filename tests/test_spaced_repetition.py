#!/usr/bin/env python3
"""Aralıklı tekrar planlama testleri."""

import importlib.util
import os
import sys
import tempfile
import time
import types
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "src")
if SRC not in sys.path:
    sys.path.insert(0, SRC)


def _ensure_tenacity_stub():
    """tenacity kurulu değilse import için zararsız bir vekil koy."""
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
    tmp_dir = tempfile.mkdtemp(prefix="kelimeogren-sr-test-")
    old_data_dir = os.environ.get("KELIMEOGREN_DATA_DIR")
    os.environ["KELIMEOGREN_DATA_DIR"] = tmp_dir
    try:
        spec = importlib.util.spec_from_file_location(
            "kelime_ogren_sr_app",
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


class TestSpacedRepetition(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.module = _load_app_module()
        if cls.module is None:
            raise unittest.SkipTest("Uygulama bağımlılıkları eksik")

    def setUp(self):
        self.stats = self.module.LearningStats(current_toml_file=None)
        self.stats.stats = {}

    def test_correct_answers_schedule_next_review(self):
        before = time.time()
        self.stats.update_word_progress("apple", True)
        entry = self.stats.stats["apple"]
        self.assertEqual(entry["repetitions"], 1)
        self.assertEqual(entry["interval_days"], 1.0)
        self.assertGreaterEqual(entry["due"], before + 86400)
        self.assertAlmostEqual(entry["ease"], 2.5)

        self.stats.update_word_progress("apple", True)
        self.assertEqual(self.stats.stats["apple"]["repetitions"], 2)
        self.assertEqual(self.stats.stats["apple"]["interval_days"], 3.0)

        self.stats.update_word_progress("apple", True)
        self.assertEqual(self.stats.stats["apple"]["repetitions"], 3)
        self.assertAlmostEqual(self.stats.stats["apple"]["interval_days"], 7.5)

    def test_wrong_answer_resets_schedule_and_lowers_ease(self):
        self.stats.update_word_progress("banana", True)
        self.stats.update_word_progress("banana", True)
        self.stats.update_word_progress("banana", False)
        entry = self.stats.stats["banana"]
        self.assertEqual(entry["repetitions"], 0)
        self.assertEqual(entry["interval_days"], 0.0)
        self.assertLessEqual(entry["due"], time.time())
        self.assertAlmostEqual(entry["ease"], 2.3)

    def test_ease_never_below_minimum(self):
        for _ in range(10):
            self.stats.update_word_progress("cherry", False)
        self.assertEqual(self.stats.stats["cherry"]["ease"], self.stats._REVIEW_EASE_MIN)

    def test_due_words_include_wrong_and_exclude_scheduled(self):
        self.stats.update_word_progress("date", True)
        self.stats.update_word_progress("elder", False)
        due = self.stats.get_due_words()
        self.assertIn("elder", due)
        self.assertNotIn("date", due)

    def test_old_record_without_due_field_is_due(self):
        self.stats.stats["fig"] = {
            "correct": 1,
            "total": 1,
            "last_review": time.time() - 2 * 86400,
            "avg_time_ms": 0,
        }
        self.assertIn("fig", self.stats.get_due_words())

    def test_schedule_persists_in_toml(self):
        self.stats.update_word_progress("grape", True)
        reloaded = self.module.LearningStats(current_toml_file=None)
        self.assertIn("grape", reloaded.stats)
        entry = reloaded.stats["grape"]
        self.assertEqual(entry["repetitions"], 1)
        self.assertIn("due", entry)
        self.assertIn("ease", entry)

    def test_summary_shows_due_count(self):
        self.stats.update_word_progress("honey", False)
        summary = self.stats.get_stats_summary()
        self.assertIn("Tekrar zamanı: 1", summary)


if __name__ == "__main__":
    unittest.main()
