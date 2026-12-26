#!/usr/bin/env python3
"""Bağlam önbelleği testleri.

Aynı kelimenin farklı cümlelerdeki açıklamaları ayrı önbellek girdilerine
yazılmalı ve aynı cümle tekrar sorulduğunda önbellekten dönmelidir.
"""

import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from src.explanation_ai import ExplanationAIMixin


class _FakeAssistant:
    def __init__(self):
        self.calls = []

    def has_available_provider(self):
        return True

    def make_request(self, prompt, **kwargs):
        self.calls.append(prompt)
        # Her istek için farklı yanıt dön
        return f"yanıt-{len(self.calls)}"


class _FakeUI(ExplanationAIMixin):
    EXPLANATION_CACHE_FILE = "explanations_cache.toml"

    def __init__(self):
        self.cache = {}
        self.ai_assistant = _FakeAssistant()

    def load_explanations_cache(self, filename):
        return dict(self.cache)

    def save_explanations_cache(self, cache, filename):
        self.cache = dict(cache)


class TestContextCacheKey(unittest.TestCase):
    def test_same_word_different_sentences_use_separate_entries(self):
        ui = _FakeUI()
        first = ui.get_ai_explanation_for_word_in_context(
            "bank", "The bank was closed yesterday."
        )
        second = ui.get_ai_explanation_for_word_in_context(
            "bank", "He sat on the river bank."
        )

        self.assertNotEqual(first, second)
        self.assertEqual(len(ui.ai_assistant.calls), 2)
        self.assertEqual(len(ui.cache), 2)

        keys = list(ui.cache.keys())
        self.assertTrue(all(key.startswith("ctx_bank_") for key in keys))
        sentences = {entry["sentence"] for entry in ui.cache.values()}
        self.assertEqual(
            sentences,
            {"The bank was closed yesterday.", "He sat on the river bank."},
        )

    def test_same_word_same_sentence_uses_cache(self):
        ui = _FakeUI()
        first = ui.get_ai_explanation_for_word_in_context(
            "bank", "The bank was closed yesterday."
        )
        second = ui.get_ai_explanation_for_word_in_context(
            "bank", "The bank was closed yesterday."
        )

        self.assertEqual(len(ui.ai_assistant.calls), 1)
        self.assertEqual(len(ui.cache), 1)
        self.assertTrue(second.startswith(first))
        self.assertIn("Önbellekten", second)


if __name__ == "__main__":
    unittest.main()
