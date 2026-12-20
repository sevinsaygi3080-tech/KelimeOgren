#!/usr/bin/env python3
"""Paragraf bağlam analizi arayüz testi.

Sanal ekran (xvfb) altında çalıştırılmalıdır:
    xvfb-run -a python3 -m pytest tests/test_paragraph_ui.py -q
"""

import importlib.util
import os
import sys
import tempfile
import time
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "src")
if SRC not in sys.path:
    sys.path.insert(0, SRC)


def _load_app_module():
    tmp_dir = tempfile.mkdtemp(prefix="kelimeogren-ui-test-")
    old_data_dir = os.environ.get("KELIMEOGREN_DATA_DIR")
    os.environ["KELIMEOGREN_DATA_DIR"] = tmp_dir
    try:
        spec = importlib.util.spec_from_file_location(
            "kelime_ogren_paragraph_ui_app",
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
        cls.module = _load_app_module()
        if cls.module is None:
            raise unittest.SkipTest("Uygulama bağımlılıkları eksik")

        import tkinter as tk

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

        assistant = object.__new__(self.module.AIAssistant)
        assistant.make_request = lambda prompt, **kwargs: (
            "He runs (işletiyor) a small (küçük) shop (dükkân)."
        )

        window = tk.Toplevel(self.root)
        window.withdraw()
        input_text, result_text = self.module.build_paragraph_context_ui(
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


if __name__ == "__main__":
    unittest.main()
