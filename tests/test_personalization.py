#!/usr/bin/env python3
"""TTS testleri (espeak/say komutlarının kullanımı)."""

import os
import sys
import types
import unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from src.logic import PersonalizationEngine
from src.ui import MainApp


class TestPersonalizationEngine(unittest.TestCase):
    def test_score_from_stats(self):
        engine = PersonalizationEngine({
            "bank": {"correct": 1, "total": 2},
            "run": {"correct": 2, "total": 2},
        })
        self.assertEqual(engine.score("Bank"), 0.5)
        self.assertEqual(engine.score("run"), 1.0)

    def test_score_without_data_returns_none(self):
        engine = PersonalizationEngine({})
        self.assertIsNone(engine.score("bank"))
        self.assertIsNone(engine.score(None))

    def test_rank_orders_lowest_score_first(self):
        engine = PersonalizationEngine({
            "bank": {"correct": 0, "total": 2},
            "run": {"correct": 2, "total": 2},
        })
        self.assertEqual(engine.rank(["bank", "run"]), ["bank", "run"])

    def test_rank_appends_words_without_data(self):
        engine = PersonalizationEngine({
            "run": {"correct": 2, "total": 2},
        })
        self.assertEqual(engine.rank(["bank", "run"]), ["run", "bank"])


class TestShowPersonalization(unittest.TestCase):
    def test_warns_without_entries(self):
        dummy = types.SimpleNamespace(entries=[])
        with mock.patch("src.ui.messagebox") as messagebox:
            MainApp.show_personalization(dummy)
        messagebox.showwarning.assert_called_once()

    def test_shows_ranked_words_with_scores(self):
        entry = types.SimpleNamespace(english="bank")
        dummy = types.SimpleNamespace(
            entries=[entry],
            learning_stats=types.SimpleNamespace(stats={"bank": {"correct": 1, "total": 2}}),
        )
        with mock.patch("src.ui.messagebox") as messagebox:
            MainApp.show_personalization(dummy)
        args = messagebox.showinfo.call_args[0]
        text = args[1]
        self.assertIn("bank", text)
        self.assertIn("50%", text)
