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
        cls.root.destroy()

    def tearDown(self):
        import tkinter as tk

        for widget in list(self.root.winfo_children()):
            if isinstance(widget, tk.Toplevel):
                widget.destroy()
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

    def suggest_learning_path(self, user_level, weak_areas, known_words_count=0):
        raise RuntimeError("plan boom")

    def provider_model_label(self):
        return "test-model"


class TestAdvancedFeaturesErrorRecovery(_TkTestCase):
    def _assert_error_recovers(self, action, text_attr, button_attr, expected_text):
        window = AdvancedFeaturesWindow(self.root, _FailingAssistant(), ["apple", "book"])
        self.root.update()
        text_widget = getattr(window, text_attr)
        with patch("src.advanced_features.threading.Thread", _InlineThread):
            getattr(window, action)()
        deadline = time.time() + 5
        while time.time() < deadline:
            self.root.update()
            if expected_text in text_widget.get("1.0", "end"):
                break
            time.sleep(0.05)
        self.assertIn(expected_text, text_widget.get("1.0", "end"))
        self.assertEqual(str(getattr(window, button_attr).cget("state")), "normal")

    def test_quiz_button_recovers_after_error(self):
        self._assert_error_recovers("generate_quiz", "quiz_text", "quiz_btn", "quiz boom")

    def test_story_button_recovers_after_error(self):
        self._assert_error_recovers("create_story", "story_text", "story_btn", "story boom")

    def test_plan_button_recovers_after_error(self):
        self._assert_error_recovers("create_plan", "plan_text", "plan_btn", "plan boom")


if __name__ == "__main__":
    unittest.main()
