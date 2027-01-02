#!/usr/bin/env python3
"""Paragraf bağlam analizi arayüz testi.

Sanal ekran (xvfb) altında çalıştırılmalıdır:
    xvfb-run -a python3 -m pytest tests/test_paragraph_ui.py -q
"""

import os
import sys
import time
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from src.advanced_features import build_paragraph_context_ui
from src.ai_providers import AIAssistant


def _find_button(widget, text):
    """Widget ağacında metni eşleşen ilk Button'u bulur."""
    import tkinter as tk

    if isinstance(widget, tk.Button) and text in widget.cget("text"):
        return widget
    for child in widget.winfo_children():
        found = _find_button(child, text)
        if found is not None:
            return found
    return None


class TestParagraphContextUI(unittest.TestCase):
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

    def test_ui_renders_contextual_meanings(self):
        import tkinter as tk

        assistant = object.__new__(AIAssistant)
        assistant.make_request = lambda prompt, **kwargs: (
            "He runs (işletiyor) a small (küçük) shop (dükkân)."
        )

        window = tk.Toplevel(self.root)
        window.withdraw()
        input_text, result_text = build_paragraph_context_ui(
            window, assistant, window
        )
        input_text.insert("1.0", "He runs a small shop.")

        button = _find_button(window, "Bağlamsal Anlamları Yaz")
        self.assertIsNotNone(button, "Analiz butonu bulunamadı")
        button.invoke()

        deadline = time.time() + 5
        content = ""
        while time.time() < deadline:
            self.root.update()
            content = result_text.get("1.0", tk.END)
            if "(işletiyor)" in content:
                break
            time.sleep(0.05)

        self.assertIn("(işletiyor)", content)
        self.assertIn("(küçük)", content)
        self.assertIn("(dükkân)", content)
        self.assertEqual(str(button.cget("state")), "normal")
        window.destroy()

    def test_ui_uses_offline_paragraph_when_ai_has_no_credit(self):
        import tkinter as tk
        from unittest.mock import patch

        from src.offline_fallback import OFFLINE_MODE_NOTICE

        class _CreditAssistant:
            last_request_fallback = False
            client_preference = "ollama"

            def reset_provider_status(self):
                pass

            def provider_model_label(self):
                return "Ollama | test-model"

            def translate_paragraph_with_context(self, paragraph):
                return "Kredi veya kota yetersiz (OLLAMA)"

        window = tk.Toplevel(self.root)
        window.withdraw()
        assistant = _CreditAssistant()
        input_text, result_text = build_paragraph_context_ui(window, assistant, window)
        input_text.insert("1.0", "He runs a small shop.")
        button = _find_button(window, "Bağlamsal Anlamları Yaz")

        class _InlineThread:
            def __init__(self, target=None, daemon=None):
                self.target = target

            def start(self):
                self.target()

        with patch(
            "src.advanced_features.build_offline_paragraph",
            return_value="He (o) runs (koşar) a shop (dükkân).",
        ), patch("src.advanced_features.threading.Thread", _InlineThread):
            button.invoke()
        deadline = time.time() + 5
        content = ""
        while time.time() < deadline:
            self.root.update()
            content = result_text.get("1.0", tk.END)
            if OFFLINE_MODE_NOTICE in content:
                break
            time.sleep(0.05)

        self.assertIn(OFFLINE_MODE_NOTICE, content)
        self.assertIn("Ollama", content)
        self.assertIn("Kredi veya kota yetersiz", content)
        self.assertIn("kredi yükleyin", content)
        self.assertIn("runs (koşar)", content)
        self.assertEqual(str(button.cget("state")), "normal")
        window.destroy()


if __name__ == "__main__":
    unittest.main()
