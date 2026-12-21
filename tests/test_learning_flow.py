#!/usr/bin/env python3
"""Kart seçimi ve öğrenme istatistikleri akış testleri."""

import importlib.util
import os
import sys
import tempfile
import time
import types
import unittest
from datetime import datetime, timedelta
from types import SimpleNamespace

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
    tmp_dir = tempfile.mkdtemp(prefix="kelimeogren-learning-test-")
    old_data_dir = os.environ.get("KELIMEOGREN_DATA_DIR")
    os.environ["KELIMEOGREN_DATA_DIR"] = tmp_dir
    try:
        spec = importlib.util.spec_from_file_location(
            "kelime_ogren_learning_app",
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


class TestLearningStats(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.module = _load_app_module()
        if cls.module is None:
            raise unittest.SkipTest("Uygulama bağımlılıkları eksik")

    def setUp(self):
        self.stats = self.module.LearningStats(current_toml_file=None)
        self.stats.stats = {}

    def test_mastery_and_weak_words(self):
        self.stats.update_word_progress("apple", True)
        self.stats.update_word_progress("banana", False)
        self.assertEqual(self.stats.get_mastery_level("apple"), 100.0)
        self.assertEqual(self.stats.get_mastery_level("banana"), 0.0)
        self.assertEqual(self.stats.get_mastery_level("unknown"), 0)
        weak = self.stats.get_weak_words()
        self.assertIn("banana", weak)
        self.assertNotIn("apple", weak)
        self.assertNotIn("unknown", weak)

    def test_update_ignores_reserved_short_and_non_string_words(self):
        self.stats.update_word_progress("_streak", True)
        self.stats.update_word_progress("a", True)
        self.stats.update_word_progress(None, True)
        self.stats.update_word_progress(123, True)
        self.stats.update_word_progress("   ", True)
        self.assertEqual(self.stats.stats, {})

    def test_response_time_average_is_tracked(self):
        self.stats.update_word_progress("apple", True, response_time_ms=1000)
        self.stats.update_word_progress("apple", False, response_time_ms=2000)
        entry = self.stats.stats["apple"]
        self.assertEqual(entry["total"], 2)
        self.assertEqual(entry["correct"], 1)
        self.assertEqual(entry["avg_time_ms"], 1500)

    def test_streak_first_day(self):
        self.stats._update_daily_streak()
        self.assertEqual(self.stats.stats["_streak"], 1)
        self.assertEqual(
            self.stats.stats["_last_study_date"],
            datetime.now().date().isoformat(),
        )

    def test_streak_continues_and_resets(self):
        yesterday = (datetime.now().date() - timedelta(days=1)).isoformat()
        self.stats.stats["_last_study_date"] = yesterday
        self.stats.stats["_streak"] = 4
        self.stats._update_daily_streak()
        self.assertEqual(self.stats.stats["_streak"], 5)

        self.stats.stats["_last_study_date"] = (
            datetime.now().date() - timedelta(days=3)
        ).isoformat()
        self.stats.stats["_streak"] = 9
        self.stats._update_daily_streak()
        self.assertEqual(self.stats.stats["_streak"], 1)

    def test_same_day_keeps_streak(self):
        today = datetime.now().date().isoformat()
        self.stats.stats["_last_study_date"] = today
        self.stats.stats["_streak"] = 6
        self.stats._update_daily_streak()
        self.assertEqual(self.stats.stats["_streak"], 6)

    def test_stats_persist_and_reload(self):
        self.stats.update_word_progress("apple", True)
        reloaded = self.module.LearningStats(current_toml_file=None)
        self.assertIn("apple", reloaded.stats)
        self.assertEqual(reloaded.stats["apple"]["total"], 1)
        self.assertIn("_streak", reloaded.stats)
        self.assertIn("_last_study_date", reloaded.stats)

    def test_summary_counts_mastered_and_weak(self):
        self.stats.update_word_progress("apple", True)
        self.stats.update_word_progress("banana", False)
        summary = self.stats.get_stats_summary()
        self.assertIn("Toplam: 2 | Öğrenilen: 1 | Zayıf: 1", summary)
        self.assertIn("Seri: 1", summary)


class TestCardSelection(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.module = _load_app_module()
        if cls.module is None:
            raise unittest.SkipTest("Uygulama bağımlılıkları eksik")

    def setUp(self):
        self.stats = self.module.LearningStats(current_toml_file=None)
        self.stats.stats = {}
        self.flashcard = object.__new__(self.module.FlashcardMode)
        self.flashcard.learning_stats = self.stats
        self.flashcard.mode = None

    @staticmethod
    def _entry(english, sentence="Test sentence.", level="A1"):
        return SimpleNamespace(
            english=english,
            turkish=f"{english} anlam",
            sentence=sentence,
            cefr_level=level,
        )

    def test_weak_mode_selects_studied_weak_words_weakest_first(self):
        self.stats.update_word_progress("apple", True)
        self.stats.update_word_progress("banana", True)
        self.stats.update_word_progress("banana", False)   # %50
        self.stats.update_word_progress("cherry", False)   # %0
        entries = [
            self._entry("apple"),
            self._entry("banana"),
            self._entry("cherry"),
            self._entry("unstudied"),
        ]
        selected = self.flashcard._filter_entries_by_mode(entries, "weak")
        self.assertEqual([e.english for e in selected], ["cherry", "banana"])

    def test_review_mode_returns_only_due_studied_words_oldest_first(self):
        now = time.time()
        self.stats.stats = {
            "overdue": {"correct": 1, "total": 1, "last_review": now - 200, "avg_time_ms": 0, "due": now - 100},
            "newer": {"correct": 1, "total": 1, "last_review": now - 50, "avg_time_ms": 0, "due": now - 10},
            "future": {"correct": 1, "total": 1, "last_review": now, "avg_time_ms": 0, "due": now + 86400},
        }
        entries = [
            self._entry("future"),
            self._entry("newer"),
            self._entry("unstudied"),
            self._entry("overdue"),
        ]
        selected = self.flashcard._filter_entries_by_mode(entries, "review")
        self.assertEqual([e.english for e in selected], ["overdue", "newer"])

    def test_mode_filter_ignores_invalid_entries(self):
        entries = [self._entry(""), self._entry("a"), self._entry("valid")]
        selected = self.flashcard._filter_entries_by_mode(entries, "review")
        self.assertEqual(selected, [])

    def test_session_selection_includes_all_and_prioritizes_due(self):
        now = time.time()
        self.stats.stats = {
            "mastered": {"correct": 5, "total": 5, "last_review": now, "avg_time_ms": 0, "due": now + 86400, "ease": 2.5, "repetitions": 1, "interval_days": 1},
            "dueword": {"correct": 0, "total": 1, "last_review": now - 50, "avg_time_ms": 0, "due": now - 1, "ease": 2.3, "repetitions": 0, "interval_days": 0},
        }
        entries = [
            self._entry("mastered"),
            self._entry("dueword"),
            self._entry("unseen"),
        ]
        selected = self.flashcard._select_words_by_session(entries, None)
        self.assertEqual(len(selected), 3)
        self.assertEqual({e.english for e in selected}, {"mastered", "dueword", "unseen"})
        self.assertEqual(selected[-1].english, "mastered")
        self.assertEqual(selected[0].english, "unseen")
        self.assertEqual(selected[1].english, "dueword")

    def test_cefr_filter_levels(self):
        entries = [
            self._entry("easy1", level="A1"),
            self._entry("easy2", level="A2"),
            self._entry("mid", level="B1"),
            self._entry("hard", level="C1"),
            self._entry("nolevel", level=None),
        ]
        easy = self.flashcard._filter_by_cefr_level(entries, "easy")
        self.assertEqual({e.english for e in easy}, {"easy1", "easy2"})
        hard = self.flashcard._filter_by_cefr_level(entries, "hard")
        self.assertEqual([e.english for e in hard], ["hard"])
        no_filter = self.flashcard._filter_by_cefr_level(entries, None)
        self.assertEqual(len(no_filter), len(entries))


if __name__ == "__main__":
    unittest.main()
