#!/usr/bin/env python3
"""Paragraf bağlam analizi testleri.

Bu testler:
1. prompts_v99 içindeki paragraf prompt'unun bağlamsal anlam kurallarını içerdiğini,
2. AIAssistant.translate_paragraph_with_context() metodunun prompt'u doğru
   parametrelerle gönderdiğini ve yanıtı döndürdüğünü doğrular.
"""

import importlib.util
import os
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "src")
if SRC not in sys.path:
    sys.path.insert(0, SRC)

from prompts_v99 import build_paragraph_context_prompt


class TestParagraphPrompt(unittest.TestCase):
    """Paragraf prompt'unun içerik testleri."""

    def test_prompt_contains_paragraph(self):
        paragraph = "He runs a small shop near the river."
        prompt = build_paragraph_context_prompt(paragraph)
        self.assertIn(paragraph, prompt)
        self.assertIn("bağlamsal", prompt)
        self.assertIn("parantez", prompt)
        self.assertIn("sözlükteki genel/ilk anlamını DEĞİL", prompt)

    def test_prompt_requires_context_not_dictionary_meaning(self):
        prompt = build_paragraph_context_prompt("The bank was closed.")
        self.assertIn("cümledeki kullanımına uygun", prompt)
        self.assertIn("İngilizce metni koruyarak", prompt)
        self.assertIn("Özel isimlere", prompt)

    def test_prompt_strips_outer_whitespace(self):
        prompt = build_paragraph_context_prompt("   Hello world.   ")
        self.assertIn("PARAGRAF:\nHello world.", prompt)


def _load_app_module():
    """Ana uygulama modülünü izole veri diziniyle yükler.

    Ağır/opsiyonel bağımlılıklar yoksa testler atlanır.
    """
    tmp_dir = tempfile.mkdtemp(prefix="kelimeogren-paragraph-test-")
    old_data_dir = os.environ.get("KELIMEOGREN_DATA_DIR")
    os.environ["KELIMEOGREN_DATA_DIR"] = tmp_dir
    try:
        spec = importlib.util.spec_from_file_location(
            "kelime_ogren_paragraph_app",
            os.path.join(ROOT, "kelime_ogren-v101.py"),
        )
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module
    except (ImportError, SystemExit):
        return None
    finally:
        if old_data_dir is None:
            os.environ.pop("KELIMEOGREN_DATA_DIR", None)
        else:
            os.environ["KELIMEOGREN_DATA_DIR"] = old_data_dir


class TestParagraphAIMethod(unittest.TestCase):
    """AIAssistant.translate_paragraph_with_context davranış testleri."""

    @classmethod
    def setUpClass(cls):
        cls.module = _load_app_module()
        if cls.module is None:
            raise unittest.SkipTest("Uygulama bağımlılıkları eksik")

    def _new_assistant(self):
        # __init__ çalıştırmadan sadece metodu test et
        return object.__new__(self.module.AIAssistant)

    def test_sends_prompt_and_returns_response(self):
        assistant = self._new_assistant()
        captured = {}

        def fake_make_request(prompt, **kwargs):
            captured["prompt"] = prompt
            captured["kwargs"] = kwargs
            return "He runs (işletiyor) a small (küçük) shop (dükkân)."

        assistant.make_request = fake_make_request
        result = assistant.translate_paragraph_with_context("He runs a small shop.")

        self.assertIn("(işletiyor)", result)
        self.assertIn("He runs a small shop.", captured["prompt"])
        self.assertEqual(captured["kwargs"].get("max_tokens"), 3000)
        self.assertEqual(captured["kwargs"].get("temperature"), 0.2)

    def test_empty_paragraph_does_not_call_ai(self):
        assistant = self._new_assistant()

        def unexpected_call(*args, **kwargs):
            raise AssertionError("Boş paragraf için AI çağrılmamalı")

        assistant.make_request = unexpected_call
        result = assistant.translate_paragraph_with_context("   ")
        self.assertIn("boş", result)

    def test_ai_failure_returns_fallback(self):
        assistant = self._new_assistant()
        assistant.make_request = lambda *args, **kwargs: None
        result = assistant.translate_paragraph_with_context("Hello world.")
        self.assertIn("mevcut değil", result)


if __name__ == "__main__":
    unittest.main()
