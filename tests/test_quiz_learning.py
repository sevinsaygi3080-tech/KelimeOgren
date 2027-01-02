#!/usr/bin/env python3
"""Quiz ayrıştırma ve yanlış cevap kaydı testleri."""

import os
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from src.quiz_learning import (
    infer_quiz_word,
    load_quiz_wrong_answers,
    load_quiz_wrong_questions,
    parse_quiz_questions,
    save_quiz_wrong_answers,
)

QUIZ_TEXT = """[soru]
1. Complete the sentence: 'The ___ nature of the problem.'
A- rare
B- ubiquitous
C- hidden
D- unique
Cevap: B
Kısa açıklama: 'Ubiquitous' her yerde bulunan anlamına gelir.

[soru]
**2. Which word means 'found everywhere'?**
**A)** rare
**B)** ubiquitous
Cevap: B
Kısa açıklama: Doğru eş anlamlı.
"""


class TestParseQuizQuestions(unittest.TestCase):
    def test_parses_questions_options_and_answers(self):
        questions = parse_quiz_questions(QUIZ_TEXT)
        self.assertEqual(len(questions), 2)
        first = questions[0]
        self.assertEqual(
            first["question"],
            "Complete the sentence: 'The ___ nature of the problem.'",
        )
        self.assertEqual(
            first["options"],
            {"A": "rare", "B": "ubiquitous", "C": "hidden", "D": "unique"},
        )
        self.assertEqual(first["answer"], "B")
        self.assertIn("her yerde bulunan", first["explanation"])
        second = questions[1]
        self.assertEqual(second["answer"], "B")
        self.assertEqual(second["options"], {"A": "rare", "B": "ubiquitous"})

    def test_skips_incomplete_blocks_and_plain_text(self):
        self.assertEqual(parse_quiz_questions("Quiz oluşturulamadı."), [])
        self.assertEqual(
            parse_quiz_questions("[soru]\n1. Soru?\nA- bir\nB- iki\n"), []
        )


class TestInferQuizWord(unittest.TestCase):
    def test_finds_quoted_word_from_question(self):
        self.assertEqual(
            infer_quiz_word("What is the Turkish meaning of 'apple'?", "elma", ["apple", "book"]),
            "apple",
        )

    def test_finds_correct_text_in_current_words(self):
        self.assertEqual(
            infer_quiz_word(
                "Which word means 'found everywhere'?",
                "ubiquitous",
                ["ubiquitous", "rare"],
            ),
            "ubiquitous",
        )

    def test_finds_word_mentioned_in_question(self):
        self.assertEqual(
            infer_quiz_word("apple kelimesinin anlamı nedir?", "elma", ["apple"]),
            "apple",
        )

    def test_returns_empty_when_no_word_matches(self):
        self.assertEqual(infer_quiz_word("First question?", "two", ["apple"]), "")


class TestQuizWrongAnswersSave(unittest.TestCase):
    def test_saves_and_loads_wrong_answers(self):
        entry = {
            "word": "apple",
            "question": "First question?",
            "options": ["A) one", "B) two"],
            "correct_answer": "B",
            "correct_text": "two",
            "user_answer": "A",
            "user_text": "one",
            "explanation": "two is correct",
        }
        with tempfile.TemporaryDirectory() as tmp:
            with patch("src.quiz_learning.data_path",
                       side_effect=lambda name: os.path.join(tmp, name)):
                self.assertEqual(save_quiz_wrong_answers([entry]), 1)
                self.assertEqual(
                    save_quiz_wrong_answers([{**entry, "question": "Second question?"}]), 1
                )
                saved = load_quiz_wrong_answers()
        self.assertEqual(len(saved), 2)
        questions = {item["question"] for item in saved}
        self.assertEqual(questions, {"First question?", "Second question?"})
        first = [item for item in saved if item["question"] == "First question?"][0]
        self.assertEqual(first["correct_answer"], "B")
        self.assertEqual(first["user_answer"], "A")
        self.assertEqual(first["options"], ["A) one", "B) two"])
        self.assertEqual(first["word"], "apple")

    def test_wrong_questions_keep_word_for_review(self):
        entry = {
            "word": "book",
            "question": "Second question?",
            "options": ["A) one", "B) two"],
            "correct_answer": "B",
            "correct_text": "two",
            "user_answer": "A",
            "user_text": "one",
            "explanation": "two is correct",
        }
        with tempfile.TemporaryDirectory() as tmp:
            with patch("src.quiz_learning.data_path",
                       side_effect=lambda name: os.path.join(tmp, name)):
                save_quiz_wrong_answers([entry])
                questions = load_quiz_wrong_questions()
        self.assertEqual(questions[0]["word"], "book")


if __name__ == "__main__":
    unittest.main()
