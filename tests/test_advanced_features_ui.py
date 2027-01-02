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
from src.offline_fallback import OFFLINE_MODE_NOTICE
from src.quiz_learning import parse_quiz_questions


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
    story = (
        "Once upon a time there was an apple. An apple grew on a tree.\n\n"
        "Özet: Bu hikaye elma kelimesini kullanır."
    )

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


class _ReviewQuizAssistant:
    quiz = (
        "[soru]\n"
        "1. What is the meaning of 'apple'?\n"
        "A- elma\nB- kitap\n"
        "Cevap: A\n"
        "Kısa açıklama: apple = elma\n\n"
        "[soru]\n"
        "2. What is the meaning of 'book'?\n"
        "A- elma\nB- kitap\n"
        "Cevap: B\n"
        "Kısa açıklama: book = kitap\n"
    )

    def reset_provider_status(self):
        pass

    def generate_quiz_questions(self, words_list, difficulty="medium"):
        return self.quiz

    def provider_model_label(self):
        return "test-model"


class _RecordingLearningStats:
    def __init__(self):
        self.updates = []

    def update_word_progress(self, word, is_correct):
        self.updates.append((word, is_correct))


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


class _CreditErrorAssistant:
    client_preference = "ollama"

    def reset_provider_status(self):
        pass

    def generate_quiz_questions(self, words_list, difficulty="medium"):
        return "Kredi veya kota yetersiz (OLLAMA)"

    def provider_model_label(self):
        return "Ollama | test-model"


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


class TestQuizReviewSchedule(_TkTestCase):
    def _wait_for_text(self, text_widget, expected_text):
        deadline = time.time() + 5
        while time.time() < deadline:
            self.root.update()
            if expected_text in text_widget.get("1.0", "end"):
                return
            time.sleep(0.05)
        self.fail(f"Metin beklenen sürede gelmedi: {expected_text}")

    def test_wrong_answer_schedules_word_and_right_review_clears_it(self):
        with tempfile.TemporaryDirectory() as tmp:
            with patch("src.advanced_features.data_path",
                       side_effect=lambda name: os.path.join(tmp, name)), \
                 patch("src.quiz_learning.data_path",
                       side_effect=lambda name: os.path.join(tmp, name)):
                window = AdvancedFeaturesWindow(
                    self.root, _ReviewQuizAssistant(), ["apple", "book"]
                )
                recorder = _RecordingLearningStats()
                window.learning_stats = recorder
                self.root.update()
                with patch("src.advanced_features.threading.Thread", _InlineThread):
                    window.generate_quiz()
                self._wait_for_text(window.quiz_text, "meaning of 'apple'")

                window.study_btn.invoke()
                window.study_answer_var.set("B")
                window.study_next_btn.invoke()
                self.assertEqual(recorder.updates, [("apple", False)])

                with open(os.path.join(tmp, "quiz_yanlislari.toml"), "r", encoding="utf-8") as f:
                    saved = f.read()
                self.assertIn('word = "apple"', saved)

                window.exit_quiz_study()
                window.wrong_review_btn.invoke()
                self.assertEqual(window.study_question_label.cget("text"), "What is the meaning of 'apple'?")
                window.study_answer_var.set("A")
                window.study_next_btn.invoke()
                self.assertIn("Doğru", window.study_feedback_label.cget("text"))
                self.assertEqual(
                    recorder.updates,
                    [("apple", False), ("apple", True)],
                )
                window.study_next_btn.invoke()
                self.assertIn("Puan: 1/1", window.study_progress_var.get())
                window.exit_quiz_study()

                with open(os.path.join(tmp, "quiz_yanlislari.toml"), "r", encoding="utf-8") as f:
                    remaining = f.read()
                self.assertNotIn("apple", remaining)


class TestAdvancedFeaturesErrorRecovery(_TkTestCase):
    def _wait_for_text(self, text_widget, expected_text):
        deadline = time.time() + 5
        while time.time() < deadline:
            self.root.update()
            if expected_text in text_widget.get("1.0", "end"):
                return
            time.sleep(0.05)
        self.fail(f"Metin beklenen sürede gelmedi: {expected_text}")

    def _assert_error_recovers(self, action, text_attr, button_attr):
        window = AdvancedFeaturesWindow(self.root, _FailingAssistant(), ["apple", "book"])
        self.root.update()
        text_widget = getattr(window, text_attr)
        dictionary = {
            "apple": {"english": "apple", "turkish": "elma", "sentence": "", "hint": ""},
            "book": {"english": "book", "turkish": "kitap", "sentence": "", "hint": ""},
        }
        with tempfile.TemporaryDirectory() as tmp, \
             patch("src.advanced_features.data_path",
                   side_effect=lambda name: os.path.join(tmp, name)), \
             patch("src.advanced_features.load_local_dictionary", return_value=dictionary), \
             patch("src.advanced_features.threading.Thread", _InlineThread):
            getattr(window, action)()
        self._wait_for_text(text_widget, OFFLINE_MODE_NOTICE)
        self.assertEqual(str(getattr(window, button_attr).cget("state")), "normal")
        return window

    def test_quiz_button_recovers_after_error(self):
        window = self._assert_error_recovers("generate_quiz", "quiz_text", "quiz_btn")
        content = window.quiz_text.get("1.0", "end")
        self.assertEqual(len(parse_quiz_questions(window._quiz_raw)), 2)
        self.assertIn("elma", content)

    def test_story_button_recovers_after_error(self):
        window = self._assert_error_recovers("create_story", "story_text", "story_btn")
        self.assertIn("Çevrimdışı Kelime Metni", window.story_text.get("1.0", "end"))

    def test_plan_button_recovers_after_error(self):
        window = self._assert_error_recovers("create_plan", "plan_text", "plan_btn")
        self.assertIn("Haftalık Kelime Öğrenme Planı", window.plan_text.get("1.0", "end"))

    def test_credit_error_response_uses_offline_quiz(self):
        window = AdvancedFeaturesWindow(
            self.root, _CreditErrorAssistant(), ["apple", "book"]
        )
        self.root.update()
        dictionary = {
            "apple": {"english": "apple", "turkish": "elma", "sentence": "", "hint": ""},
            "book": {"english": "book", "turkish": "kitap", "sentence": "", "hint": ""},
        }
        with tempfile.TemporaryDirectory() as tmp, \
             patch("src.advanced_features.data_path",
                   side_effect=lambda name: os.path.join(tmp, name)), \
             patch("src.advanced_features.load_local_dictionary", return_value=dictionary), \
             patch("src.advanced_features.threading.Thread", _InlineThread):
            window.generate_quiz()
        self._wait_for_text(window.quiz_text, OFFLINE_MODE_NOTICE)
        self.assertEqual(len(parse_quiz_questions(window._quiz_raw)), 2)
        content = window.quiz_text.get("1.0", "end")
        self.assertIn("elma", content)
        self.assertIn("Ollama", content)
        self.assertIn("Kredi veya kota yetersiz", content)
        self.assertIn("kredi yükleyin", content)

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


class TestAiTaskCancelTimeout(_TkTestCase):
    def _pump_until(self, predicate, timeout=5):
        deadline = time.time() + timeout
        while time.time() < deadline:
            self.root.update()
            if predicate():
                return
            time.sleep(0.05)
        self.fail("Koşul zamanında sağlanmadı")

    def test_timeout_uses_offline_fallback(self):
        import tkinter as tk
        from src.advanced_features import _run_ai_task

        button = tk.Button(self.root, text="run")
        cancel = tk.Button(self.root, text="cancel", state="disabled")
        result = {}

        def action():
            time.sleep(1)
            return "gec sonuc"

        _run_ai_task(
            self.root, button, "Test", action,
            on_success=lambda v: result.setdefault("ok", v),
            on_error=lambda e: result.setdefault("err", e),
            offline_fallback=lambda: "yerel sonuc",
            timeout_seconds=0.01,
            cancel_button=cancel,
        )
        self._pump_until(lambda: "ok" in result or "err" in result)
        self.assertIn("ok", result)
        self.assertIn("zaman aşımına uğradı", result["ok"].lower())
        self.assertIn(OFFLINE_MODE_NOTICE, result["ok"])
        self.assertIn("yerel sonuc", result["ok"])
        self.assertEqual(str(button["state"]), "normal")
        self.assertEqual(str(cancel["state"]), "disabled")

    def test_cancel_uses_offline_fallback(self):
        import threading
        import tkinter as tk
        from src.advanced_features import _run_ai_task

        button = tk.Button(self.root, text="run")
        cancel = tk.Button(self.root, text="cancel", state="disabled")
        result = {}
        started = threading.Event()
        release = threading.Event()

        def action():
            started.set()
            release.wait(timeout=5)
            return "gec sonuc"

        _run_ai_task(
            self.root, button, "Test", action,
            on_success=lambda v: result.setdefault("ok", v),
            on_error=lambda e: result.setdefault("err", e),
            offline_fallback=lambda: "yerel sonuc",
            timeout_seconds=30,
            cancel_button=cancel,
        )
        self._pump_until(lambda: started.is_set())
        self.assertEqual(str(cancel["state"]), "normal")
        cancel.invoke()
        self._pump_until(lambda: "ok" in result or "err" in result)
        release.set()
        self.assertIn("ok", result)
        self.assertIn("iptal ettiniz", result["ok"].lower())
        self.assertIn("yerel sonuc", result["ok"])
        self.assertEqual(str(button["state"]), "normal")
        self.assertEqual(str(cancel["state"]), "disabled")

    def test_timeout_without_fallback_returns_error(self):
        import tkinter as tk
        from src.advanced_features import _run_ai_task

        button = tk.Button(self.root, text="run")
        result = {}

        def action():
            time.sleep(1)
            return "gec sonuc"

        _run_ai_task(
            self.root, button, "Test", action,
            on_success=lambda v: result.setdefault("ok", v),
            on_error=lambda e: result.setdefault("err", e),
            offline_fallback=None,
            timeout_seconds=0.01,
        )
        self._pump_until(lambda: "ok" in result or "err" in result)
        self.assertIn("err", result)
        self.assertIn("zaman aşım", result["err"].lower())
        self.assertEqual(str(button["state"]), "normal")

    def test_cancel_without_fallback_returns_error(self):
        import threading
        import tkinter as tk
        from src.advanced_features import _run_ai_task

        button = tk.Button(self.root, text="run")
        cancel = tk.Button(self.root, text="cancel", state="disabled")
        result = {}
        started = threading.Event()
        release = threading.Event()

        def action():
            started.set()
            release.wait(timeout=5)
            return "gec sonuc"

        _run_ai_task(
            self.root, button, "Test", action,
            on_success=lambda v: result.setdefault("ok", v),
            on_error=lambda e: result.setdefault("err", e),
            offline_fallback=None,
            timeout_seconds=30,
            cancel_button=cancel,
        )
        self._pump_until(lambda: started.is_set())
        cancel.invoke()
        self._pump_until(lambda: "ok" in result or "err" in result)
        release.set()
        self.assertIn("err", result)
        self.assertIn("iptal", result["err"].lower())
        self.assertEqual(str(button["state"]), "normal")
        self.assertEqual(str(cancel["state"]), "disabled")

    def test_invalid_output_retries_once_without_fallback(self):
        import tkinter as tk
        from src.advanced_features import _run_ai_task

        button = tk.Button(self.root, text="run")
        result = {}
        calls = []
        prepared = []

        def action():
            calls.append("call")
            return "❌ hata" if len(calls) == 1 else "ikinci sonuc"

        _run_ai_task(
            self.root, button, "Test", action,
            on_success=lambda v: result.setdefault("ok", v),
            on_error=lambda e: result.setdefault("err", e),
            offline_fallback=None,
            validator=None,
            prepare_retry=lambda: prepared.append(True),
            timeout_seconds=5,
        )
        self._pump_until(lambda: "ok" in result or "err" in result)
        self.assertIn("ok", result)
        self.assertEqual(result["ok"], "ikinci sonuc")
        self.assertEqual(len(calls), 2)
        self.assertEqual(len(prepared), 1)
        self.assertEqual(str(button["state"]), "normal")

    def test_validator_retry_without_fallback_returns_second_result(self):
        import tkinter as tk
        from src.advanced_features import _run_ai_task

        button = tk.Button(self.root, text="run")
        result = {}
        calls = []
        prepared = []

        def action():
            calls.append("call")
            return "bad output" if len(calls) == 1 else "good output"

        _run_ai_task(
            self.root, button, "Test", action,
            on_success=lambda v: result.setdefault("ok", v),
            on_error=lambda e: result.setdefault("err", e),
            offline_fallback=None,
            validator=lambda value: value == "good output",
            prepare_retry=lambda: prepared.append(True),
            timeout_seconds=5,
        )
        self._pump_until(lambda: "ok" in result or "err" in result)
        self.assertIn("ok", result)
        self.assertEqual(result["ok"], "good output")
        self.assertEqual(len(calls), 2)
        self.assertEqual(len(prepared), 1)
        self.assertEqual(str(button["state"]), "normal")

    def test_invalid_twice_uses_offline_fallback(self):
        import tkinter as tk
        from src.advanced_features import _run_ai_task

        button = tk.Button(self.root, text="run")
        result = {}
        calls = []
        prepared = []

        def action():
            calls.append("call")
            return "❌ invalid"

        _run_ai_task(
            self.root, button, "Test", action,
            on_success=lambda v: result.setdefault("ok", v),
            on_error=lambda e: result.setdefault("err", e),
            offline_fallback=lambda: "yerel sonuc",
            validator=None,
            prepare_retry=lambda: prepared.append(True),
            timeout_seconds=5,
        )
        self._pump_until(lambda: "ok" in result or "err" in result)
        self.assertIn("ok", result)
        self.assertIn("yerel sonuc", result["ok"])
        self.assertEqual(len(calls), 2)
        self.assertEqual(len(prepared), 1)
        self.assertEqual(str(button["state"]), "normal")

    def test_invalid_twice_without_fallback_returns_second_result(self):
        import tkinter as tk
        from src.advanced_features import _run_ai_task

        button = tk.Button(self.root, text="run")
        result = {}
        calls = []
        prepared = []

        def action():
            calls.append("call")
            return f"❌ invalid {len(calls)}"

        _run_ai_task(
            self.root, button, "Test", action,
            on_success=lambda v: result.setdefault("ok", v),
            on_error=lambda e: result.setdefault("err", e),
            offline_fallback=None,
            validator=None,
            prepare_retry=lambda: prepared.append(True),
            timeout_seconds=5,
        )
        self._pump_until(lambda: "ok" in result or "err" in result)
        self.assertIn("ok", result)
        self.assertEqual(result["ok"], "❌ invalid 2")
        self.assertEqual(len(calls), 2)
        self.assertEqual(len(prepared), 1)
        self.assertEqual(str(button["state"]), "normal")

    def test_cancel_wins_when_result_arrives_during_cancel(self):
        import queue
        import tkinter as tk
        from src.advanced_features import _run_ai_task

        button = tk.Button(self.root, text="run")
        cancel = tk.Button(self.root, text="cancel", state="disabled")
        result = {}
        real_queue = queue.Queue

        class RaceQueue(real_queue):
            def get_nowait(self):
                value = super().get_nowait()
                # Cancel happens at the same moment as result is read.
                cancel.invoke()
                return value

        with patch("src.ai_task_runner.queue.Queue", RaceQueue):
            _run_ai_task(
                self.root, button, "Test", lambda: "arrived result",
                on_success=lambda v: result.setdefault("ok", v),
                on_error=lambda e: result.setdefault("err", e),
                offline_fallback=lambda: "yerel sonuc",
                timeout_seconds=30,
                cancel_button=cancel,
            )
            self._pump_until(lambda: "ok" in result or "err" in result)

        self.assertIn("ok", result)
        self.assertIn("iptal ettiniz", result["ok"].lower())
        self.assertIn("yerel sonuc", result["ok"])
        self.assertNotIn("arrived result", result["ok"])

    def test_late_result_from_old_request_is_ignored(self):
        import threading
        import tkinter as tk
        from src.advanced_features import _run_ai_task

        button = tk.Button(self.root, text="run")
        result = {"values": []}
        started = threading.Event()
        release = threading.Event()

        def slow_action():
            started.set()
            release.wait(timeout=5)
            return "old result"

        def fast_action():
            return "new result"

        _run_ai_task(
            self.root, button, "Old", slow_action,
            on_success=lambda v: result["values"].append(("old-ok", v)),
            on_error=lambda e: result["values"].append(("old-err", e)),
            offline_fallback=None,
            timeout_seconds=30,
        )
        self._pump_until(lambda: started.is_set())

        _run_ai_task(
            self.root, button, "New", fast_action,
            on_success=lambda v: result["values"].append(("new-ok", v)),
            on_error=lambda e: result["values"].append(("new-err", e)),
            offline_fallback=None,
            timeout_seconds=30,
        )
        self._pump_until(lambda: any(name == "new-ok" for name, _ in result["values"]))

        release.set()
        # Give the old worker time to finish; old result must not appear.
        deadline = time.time() + 1
        while time.time() < deadline:
            self.root.update()
            time.sleep(0.05)

        self.assertEqual(result["values"], [("new-ok", "new result")])
        self.assertEqual(str(button["state"]), "normal")

    def test_invalid_twice_without_fallback_returns_second(self):
        import tkinter as tk
        from src.advanced_features import _run_ai_task

        button = tk.Button(self.root, text="run")
        result = {}
        calls = []

        def action():
            calls.append("call")
            return "❌ hata"

        _run_ai_task(
            self.root, button, "Test", action,
            on_success=lambda v: result.setdefault("ok", v),
            on_error=lambda e: result.setdefault("err", e),
            offline_fallback=None,
            validator=None,
            timeout_seconds=5,
        )
        self._pump_until(lambda: "ok" in result or "err" in result)
        self.assertIn("ok", result)
        self.assertEqual(result["ok"], "❌ hata")
        self.assertEqual(len(calls), 2)
        self.assertEqual(str(button["state"]), "normal")

    def test_invalid_twice_with_fallback_uses_offline(self):
        import tkinter as tk
        from src.advanced_features import _run_ai_task

        button = tk.Button(self.root, text="run")
        result = {}
        calls = []

        def action():
            calls.append("call")
            return "❌ hata"

        def offline():
            return "OFFLINE"

        _run_ai_task(
            self.root, button, "Test", action,
            on_success=lambda v: result.setdefault("ok", v),
            on_error=lambda e: result.setdefault("err", e),
            offline_fallback=offline,
            validator=None,
            timeout_seconds=5,
        )
        self._pump_until(lambda: "ok" in result or "err" in result)
        self.assertIn("ok", result)
        self.assertIn("OFFLINE", result["ok"])
        self.assertEqual(len(calls), 2)
        self.assertEqual(str(button["state"]), "normal")

if __name__ == "__main__":
    unittest.main()

