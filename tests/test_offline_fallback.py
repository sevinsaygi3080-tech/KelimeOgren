#!/usr/bin/env python3
"""Çevrimdışı yedek çıktı testleri (yerel sözlük, çeviri, yerel analiz)."""

import os
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from src.offline_fallback import (
    OFFLINE_MODE_NOTICE,
    build_offline_paragraph,
    build_offline_plan,
    build_offline_quiz,
    build_offline_sentence_analysis,
    build_offline_story,
    format_local_word_content,
    is_ai_error_response,
    load_local_dictionary,
    with_offline_notice,
)
from src.quiz_learning import parse_quiz_questions


class _FakeTranslator:
    def translate(self, text):
        return f"TR: {text}"


DICTIONARY = {
    "apple": {"english": "apple", "turkish": "elma", "sentence": "I eat an apple.", "hint": ""},
    "book": {"english": "book", "turkish": "kitap", "sentence": "I read a book.", "hint": ""},
    "run": {"english": "run", "turkish": "koşmak", "sentence": "", "hint": ""},
}


class TestOfflineErrorDetection(unittest.TestCase):
    def test_detects_credit_and_error_responses(self):
        self.assertTrue(is_ai_error_response("❌ Ollama client aktif değil"))
        self.assertTrue(is_ai_error_response("Kredi veya kota yetersiz (OLLAMA)"))
        self.assertTrue(is_ai_error_response(""))
        self.assertTrue(is_ai_error_response(None))

    def test_accepts_normal_content(self):
        self.assertFalse(is_ai_error_response("What is the meaning of 'apple'?"))
        self.assertFalse(is_ai_error_response("Haftalık plan hazır."))


class TestLocalDictionary(unittest.TestCase):
    def test_loads_sozluk_toml_and_entries(self):
        with tempfile.TemporaryDirectory() as tmp:
            with open(os.path.join(tmp, "sozluk.toml"), "w", encoding="utf-8") as f:
                f.write(
                    '[[word_pairs]]\nenglish = "apple"\nturkish = "elma"\n'
                    'sentence = "I eat an apple."\n\n'
                )
            entry = type("Entry", (), {
                "english": "book", "turkish": "kitap", "sentence": "", "hint": ""
            })()
            loader = type("Loader", (), {"entries": [entry]})()
            with patch("src.offline_fallback.data_path",
                       side_effect=lambda name: os.path.join(tmp, name)):
                dictionary = load_local_dictionary(loader)
        self.assertEqual(dictionary["apple"]["turkish"], "elma")
        self.assertEqual(dictionary["book"]["turkish"], "kitap")


class TestOfflineOutputs(unittest.TestCase):
    def test_offline_quiz_parses_and_has_answers(self):
        text = build_offline_quiz(["apple", "book"], DICTIONARY)
        questions = parse_quiz_questions(text)
        self.assertEqual(len(questions), 2)
        meanings = {"apple": "elma", "book": "kitap"}
        for question in questions:
            word = question["question"].split("'")[1]
            self.assertEqual(question["options"][question["answer"]], meanings[word])

    def test_offline_quiz_without_dictionary_returns_message(self):
        self.assertIn("yeterli kelime yok", build_offline_quiz([], {}))

    def test_offline_story_uses_dictionary_and_translator(self):
        text = build_offline_story(["apple"], DICTIONARY, translator=_FakeTranslator())
        self.assertIn("**apple** (elma)", text)
        self.assertIn("TR: I eat an apple.", text)
        self.assertIn("Özet:", text)

    def test_offline_plan_has_seven_days(self):
        text = build_offline_plan("beginner", ["apple", "book"], DICTIONARY)
        for day in range(1, 8):
            self.assertIn(f"Gün {day}", text)
        self.assertIn("apple = elma", text)

    def test_offline_paragraph_adds_meanings_and_translation(self):
        text = build_offline_paragraph(
            "I eat an apple.", DICTIONARY, translator=_FakeTranslator()
        )
        self.assertIn("apple (elma)", text)
        self.assertIn("Türkçe çeviri:", text)
        self.assertIn("TR: I eat an apple.", text)

    def test_offline_sentence_analysis_builds_words(self):
        tokens = [{"original": "eat", "lemma": "eat", "pos": "VERB"}]
        with patch("src.offline_fallback._spacy_helper") as helper:
            helper.get_content_words.return_value = tokens
            helper.available = False
            analysis = build_offline_sentence_analysis(
                "I eat an apple.", DICTIONARY, translator=_FakeTranslator()
            )
        self.assertEqual(analysis["translation"], "TR: I eat an apple.")
        self.assertEqual(analysis["words"][0]["word"], "eat")
        self.assertEqual(analysis["words"][0]["meaning"], "-")
        self.assertEqual(analysis["sentence"], "I eat an apple.")

    def test_local_word_content_and_notice(self):
        with patch("src.offline_fallback.load_local_dictionary", return_value=DICTIONARY):
            text = format_local_word_content("apple", translator=_FakeTranslator())
        self.assertIn(OFFLINE_MODE_NOTICE, text)
        self.assertIn("apple = elma", text)
        self.assertIn("TR: I eat an apple.", text)
        self.assertTrue(with_offline_notice("içerik").startswith(OFFLINE_MODE_NOTICE))
        self.assertEqual(
            with_offline_notice(OFFLINE_MODE_NOTICE + "\niçerik").count(OFFLINE_MODE_NOTICE),
            1,
        )


if __name__ == "__main__":
    unittest.main()
