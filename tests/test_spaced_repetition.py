#!/usr/bin/env python3
"""Aralıklı tekrar planlama testleri."""

import os
import sys
import time
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from src.learning_stats import LearningStats


class TestSpacedRepetition(unittest.TestCase):
    def setUp(self):
        self.stats = LearningStats(current_toml_file=None)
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
        reloaded = LearningStats(current_toml_file=None)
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
