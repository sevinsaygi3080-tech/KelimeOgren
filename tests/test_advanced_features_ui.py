#!/usr/bin/env python3
"""Gelişmiş AI özellikleri arayüzü için hata durumu testleri.

Sanal ekran (xvfb) altında çalıştırılmalıdır:
    xvfb-run -a python3 -m pytest tests/test_advanced_features_ui.py -q
"""

import os
import sys
import tempfile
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


class _StoryAssistant:
    story = "Once upon a time there was an apple."

    def __init__(self):
        self.story_calls = 0

    def reset_provider_status(self):
        pass

    def create_story_with_words(self, word_list):
        self.story_calls += 1
        return self.story

    def check_story_word_coverage(self, story, word_list):
        return {
            "total_bold_words": 1,
            "matched_from_toml": 1,
            "coverage_percent": 100,
            "unmatched_words": [],
        }

    def provider_model_label(self):
        return "test-model"


class _QuizAssistant:
    quiz = (
        "**Soru 1:** Which word means 'ubiquitous'?\n"
        "A) rare\nB) found everywhere\n"
        "Cevap: B\n"
        "Kısa açıklama: 'Ubiquitous' her yerde bulunan anlamına gelir.\n"
    )

    def reset_provider_status(self):
        pass

    def generate_quiz_questions(self, words_list, difficulty="medium"):
        return self.quiz

    def provider_model_label(self):
        return "test-model"


class TestQuizAnswerToggle(_TkTestCase):
    def _make_window(self):
        window = AdvancedFeaturesWindow(self.root, _QuizAssistant(), ["apple"])
        self.root.update()
        return window

    def _wait_for_text(self, text_widget, expected_text):
        deadline = time.time() + 5
        while time.time() < deadline:
            self.root.update()
            if expected_text in text_widget.get("1.0", "end"):
                return
            time.sleep(0.05)
        self.fail(f"Metin beklenen sürede gelmedi: {expected_text}")

    def test_quiz_hides_and_shows_answers(self):
        window = self._make_window()
        with tempfile.TemporaryDirectory() as tmp:
            with patch("src.advanced_features.data_path",
                       side_effect=lambda name: os.path.join(tmp, name)):
                with patch("src.advanced_features.threading.Thread", _InlineThread):
                    window.generate_quiz()
                self._wait_for_text(window.quiz_text, "Soru 1")
        content = window.quiz_text.get("1.0", "end")
        self.assertIn("Soru 1", content)
        self.assertNotIn("Cevap:", content)
        self.assertNotIn("Kısa açıklama:", content)

        window.quiz_show_answers_var.set(True)
        window._refresh_quiz_view()
        self.root.update()
        content_with_answers = window.quiz_text.get("1.0", "end")
        self.assertIn("Cevap: B", content_with_answers)
        self.assertIn("Kısa açıklama:", content_with_answers)

        window.quiz_show_answers_var.set(False)
        window._refresh_quiz_view()
        self.root.update()
        self.assertNotIn("Cevap:", window.quiz_text.get("1.0", "end"))

    def test_quiz_saves_answers_even_when_hidden(self):
        window = self._make_window()
        with tempfile.TemporaryDirectory() as tmp:
            with patch("src.advanced_features.data_path",
                       side_effect=lambda name: os.path.join(tmp, name)):
                with patch("src.advanced_features.threading.Thread", _InlineThread):
                    window.generate_quiz()
                self._wait_for_text(window.quiz_text, "Soru 1")
                with open(os.path.join(tmp, "ai_quiz_icerikleri.toml"), "r", encoding="utf-8") as f:
                    saved = f.read()
        self.assertIn("Cevap: B", saved)
        self.assertIn("Kısa açıklama:", saved)


class _StudyQuizAssistant:
    quiz = (
        "[soru]\n"
        "1. First question?\n"
        "A- one\nB- two\n"
        "Cevap: B\n"
        "Kısa açıklama: two is correct\n\n"
        "[soru]\n"
        "2. Second question?\n"
        "A- three\nB- four\n"
        "Cevap: A\n"
        "Kısa açıklama: three is correct\n"
    )

    def reset_provider_status(self):
        pass

    def generate_quiz_questions(self, words_list, difficulty="medium"):
        return self.quiz

    def provider_model_label(self):
        return "test-model"


class TestQuizStudyMode(_TkTestCase):
    def _wait_for_text(self, text_widget, expected_text):
        deadline = time.time() + 5
        while time.time() < deadline:
            self.root.update()
            if expected_text in text_widget.get("1.0", "end"):
                return
            time.sleep(0.05)
        self.fail(f"Metin beklenen sürede gelmedi: {expected_text}")

    def test_study_mode_select_answer_score_and_saves_wrongs(self):
        with tempfile.TemporaryDirectory() as tmp:
            with patch("src.advanced_features.data_path",
                       side_effect=lambda name: os.path.join(tmp, name)), \
                 patch("src.quiz_learning.data_path",
                       side_effect=lambda name: os.path.join(tmp, name)):
                window = AdvancedFeaturesWindow(self.root, _StudyQuizAssistant(), ["apple"])
                self.root.update()
                with patch("src.advanced_features.threading.Thread", _InlineThread):
                    window.generate_quiz()
                self._wait_for_text(window.quiz_text, "First question?")

                window.study_btn.invoke()
                self.assertEqual(window.study_question_label.cget("text"), "First question?")
                self.assertEqual(len(window._study_option_buttons), 2)

                window.study_answer_var.set("A")
                window.study_next_btn.invoke()
                feedback = window.study_feedback_label.cget("text")
                self.assertIn("Yanlış", feedback)
                self.assertIn("Doğru cevap: B) two", feedback)
                self.assertIn("Puan: 0", window.study_progress_var.get())

                window.study_next_btn.invoke()
                self.assertEqual(window.study_question_label.cget("text"), "Second question?")
                window.study_answer_var.set("A")
                window.study_next_btn.invoke()
                self.assertIn("Doğru", window.study_feedback_label.cget("text"))

                window.study_next_btn.invoke()
                self.assertIn("Puan: 1/2", window.study_progress_var.get())
                self.assertIn("kaydedildi", window.study_feedback_label.cget("text"))
                self.root.update()

                with open(os.path.join(tmp, "quiz_yanlislari.toml"), "r", encoding="utf-8") as f:
                    saved = f.read()
                self.assertIn("First question?", saved)
                self.assertIn('user_answer = "A"', saved)
                self.assertNotIn("Second question?", saved)

                window.study_exit_btn.invoke()
                self.assertEqual(window.quiz_text.winfo_manager(), "pack")
                self.assertEqual(window.study_btn.winfo_manager(), "pack")

                window.wrong_review_btn.invoke()
                self.assertEqual(window.study_question_label.cget("text"), "First question?")
                window.study_answer_var.set("B")
                window.study_next_btn.invoke()
                self.assertIn("Doğru", window.study_feedback_label.cget("text"))
                window.study_next_btn.invoke()
                self.assertIn("Puan: 1/1", window.study_progress_var.get())
                window.study_exit_btn.invoke()

                with open(os.path.join(tmp, "quiz_yanlislari.toml"), "r", encoding="utf-8") as f:
                    remaining = f.read()
                self.assertNotIn("First question?", remaining)


class TestAdvancedFeaturesErrorRecovery(_TkTestCase):
    def _wait_for_text(self, text_widget, expected_text):
        deadline = time.time() + 5
        while time.time() < deadline:
            self.root.update()
            if expected_text in text_widget.get("1.0", "end"):
                break
            time.sleep(0.05)
        self.assertIn(expected_text, text_widget.get("1.0", "end"))

    def _assert_error_recovers(self, action, text_attr, button_attr, expected_text):
        window = AdvancedFeaturesWindow(self.root, _FailingAssistant(), ["apple", "book"])
        self.root.update()
        text_widget = getattr(window, text_attr)
        with patch("src.advanced_features.threading.Thread", _InlineThread):
            getattr(window, action)()
        self._wait_for_text(text_widget, expected_text)
        self.assertEqual(str(getattr(window, button_attr).cget("state")), "normal")

    def test_quiz_button_recovers_after_error(self):
        self._assert_error_recovers("generate_quiz", "quiz_text", "quiz_btn", "quiz boom")

    def test_story_button_recovers_after_error(self):
        self._assert_error_recovers("create_story", "story_text", "story_btn", "story boom")

    def test_plan_button_recovers_after_error(self):
        self._assert_error_recovers("create_plan", "plan_text", "plan_btn", "plan boom")

    def test_update_text_scrolls_quiz_to_end(self):
        window = AdvancedFeaturesWindow(self.root, _StoryAssistant(), ["apple"])
        self.root.update()
        content = "\n".join(f"Soru {i}: son cevap" for i in range(60))
        window.update_text(window.quiz_text, content)
        self.root.update()
        self.assertAlmostEqual(window.quiz_text.yview()[1], 1.0, places=2)
        self.assertIsNone(window.quiz_text.bbox("1.0"))

    def test_one_story_request_produces_one_story(self):
        assistant = _StoryAssistant()
        with tempfile.TemporaryDirectory() as tmp:
            with patch("src.advanced_features.data_path",
                       side_effect=lambda name: os.path.join(tmp, name)):
                window = AdvancedFeaturesWindow(self.root, assistant, ["apple"])
                self.root.update()
                with patch("src.advanced_features.threading.Thread", _InlineThread):
                    window.create_story()
                self._wait_for_text(window.story_text, _StoryAssistant.story)
        self.assertEqual(assistant.story_calls, 1)
        story_text = window.story_text.get("1.0", "end")
        self.assertEqual(story_text.count(_StoryAssistant.story), 1)
        self.assertEqual(str(window.story_btn.cget("state")), "normal")


if __name__ == "__main__":
    unittest.main()
