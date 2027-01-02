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
    load_quiz_wrong_answers,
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


class TestQuizWrongAnswersSave(unittest.TestCase):
    def test_saves_and_loads_wrong_answers(self):
        entry = {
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


if __name__ == "__main__":
    unittest.main()
