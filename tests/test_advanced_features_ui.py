#!/usr/bin/env python3
"""Gelişmiş AI özellikleri arayüzü için hata durumu testleri.

Sanal ekran (xvfb) altında çalıştırılmalıdır:
    xvfb-run -a python3 -m pytest tests/test_advanced_features_ui.py -q
"""

import os
import sys
import time
import unittest
from unittest.mock import patch

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from src.advanced_features import AdvancedFeaturesWindow


def _walk(widget):
    yield widget
    for child in widget.winfo_children():
        yield from _walk(child)


class _TkTestCase(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import tkinter as tk

        if sys.platform == "darwin":
            raise unittest.SkipTest("macOS'ta pencere sunucusu yok; GUI testleri atlanıyor")
        try:
            cls.root = tk.Tk()
        except tk.TclError as e:
            raise unittest.SkipTest(f"Tk ekranı yok (xvfb gerekli): {e}")
        cls.root.withdraw()

    @classmethod
    def tearDownClass(cls):
        try:
            cls.root.destroy()
        except Exception:
            pass

    def tearDown(self):
        import tkinter as tk

        for widget in list(self.root.winfo_children()):
            if isinstance(widget, tk.Toplevel):
                try:
                    widget.destroy()
                except tk.TclError:
                    pass
        self.root.update()


class _InlineThread:
    def __init__(self, target=None, daemon=None):
        self.target = target

    def start(self):
        self.target()


class _FailingAssistant:
    def reset_provider_status(self):
        pass

    def generate_quiz_questions(self, words_list, difficulty="medium"):
        raise RuntimeError("quiz boom")

    def create_story_with_words(self, word_list):
        raise RuntimeError("story boom")

    def check_story_word_coverage(self, story_text, toml_words):
        return {
            "total_bold_words": 0,
            "matched_from_toml": 0,
            "coverage_percent": 0,
            "unmatched_words": [],
        }

    def suggest_learning_path(self, user_level, weak_areas, known_words_count=0):
        raise RuntimeError("plan boom")

    def provider_model_label(self):
        return "test-model"


class TestAdvancedFeaturesErrorRecovery(_TkTestCase):
    def _make_window(self):
        assistant = _FailingAssistant()
        with patch("src.advanced_features.threading.Thread", _InlineThread):
            window = AdvancedFeaturesWindow(self.root, assistant, ["apple", "book"])
        self.root.update()
        return window

    def _wait_for_error(self, widget, expected_text):
        deadline = time.time() + 5
        while time.time() < deadline:
            self.root.update()
            if expected_text in widget.get("1.0", "end"):
                return True
            time.sleep(0.05)
        return expected_text in widget.get("1.0", "end")

    def test_quiz_button_recovers_after_error(self):
        window = self._make_window()
        with patch("src.advanced_features.threading.Thread", _InlineThread):
            window.quiz_btn.invoke()
        self.assertTrue(self._wait_for_error(window.quiz_text, "quiz boom"))
        self.assertEqual(str(window.quiz_btn.cget("state")), "normal")
        window.window.destroy()

    def test_story_button_recovers_after_error(self):
        window = self._make_window()
        with patch("src.advanced_features.threading.Thread", _InlineThread):
            window.story_btn.invoke()
        self.assertTrue(self._wait_for_error(window.story_text, "story boom"))
        self.assertEqual(str(window.story_btn.cget("state")), "normal")
        window.window.destroy()

    def test_plan_button_recovers_after_error(self):
        window = self._make_window()
        with patch("src.advanced_features.threading.Thread", _InlineThread):
            window.plan_btn.invoke()
        self.assertTrue(self._wait_for_error(window.plan_text, "plan boom"))
        self.assertEqual(str(window.plan_btn.cget("state")), "normal")
        window.window.destroy()


if __name__ == "__main__":
    unittest.main()
