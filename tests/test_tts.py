#!/usr/bin/env python3
"""TTS testleri (espeak/say komutlarının kullanımı)."""

import importlib.util
import os
import sys
import tempfile
import types
import unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "src")
if SRC not in sys.path:
    sys.path.insert(0, SRC)


def _ensure_tenacity_stub():
    if "tenacity" in sys.modules:
        return
    try:
        import tenacity  # noqa: F401
        return
    except ImportError:
        pass
    stub = types.ModuleType("tenacity")
    stub.retry = lambda *a, **k: (lambda func: func)
    stub.stop_after_attempt = lambda *a, **k: None
    stub.wait_exponential = lambda *a, **k: None
    stub.retry_if_exception_type = lambda *a, **k: None
    sys.modules["tenacity"] = stub


def _load_app_module():
    _ensure_tenacity_stub()
    tmp_dir = tempfile.mkdtemp(prefix="kelimeogren-tts-test-")
    old_data_dir = os.environ.get("KELIMEOGREN_DATA_DIR")
    os.environ["KELIMEOGREN_DATA_DIR"] = tmp_dir
    try:
        spec = importlib.util.spec_from_file_location(
            "kelime_ogren_tts_app",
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


class TestTTSManager(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.module = _load_app_module()
        if cls.module is None:
            raise unittest.SkipTest("Uygulama bağımlılıkları eksik")

    def test_speak_empty_text_returns_false(self):
        tts = self.module.TTSManager()
        self.assertFalse(tts.speak("   "))

    def test_speak_without_tts_command_returns_false(self):
        with mock.patch("shutil.which", return_value=None):
            tts = self.module.TTSManager()
            self.assertFalse(tts.speak("Merhaba"))

    def test_speak_uses_espeak_when_available(self):
        with mock.patch("shutil.which", return_value="/usr/bin/espeak"):
            with mock.patch("subprocess.run") as run:
                tts = self.module.TTSManager()
                result = tts.speak("Merhaba dünya")
                self.assertTrue(result)
                self.assertEqual(run.call_args[0][0][0], "espeak")
                self.assertIn("Merhaba dünya", run.call_args[0][0])

    def test_speak_uses_say_when_espeak_missing(self):
        with mock.patch("shutil.which", side_effect=lambda name: "/usr/bin/say" if name == "say" else None):
            with mock.patch("subprocess.run") as run:
                tts = self.module.TTSManager()
                result = tts.speak("Selam")
                self.assertTrue(result)
                self.assertEqual(run.call_args[0][0][0], "say")


class TestSpeakFirstEntry(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.module = _load_app_module()
        if cls.module is None:
            raise unittest.SkipTest("Uygulama bağıklılıkları eksik")

    def test_speak_first_entry_uses_first_entry_turkish(self):
        entry = types.SimpleNamespace(english="bank", turkish="banka")
        dummy = types.SimpleNamespace(entries=[entry])
        with mock.patch.object(self.module.TTSManager, "speak", return_value=True) as speak:
            self.module.MainApp.speak_first_entry(dummy)
        speak.assert_called_once_with("banka")

    def test_speak_first_entry_warns_without_entries(self):
        dummy = types.SimpleNamespace(entries=[])
        with mock.patch("src.ui.messagebox") as messagebox:
            self.module.MainApp.speak_first_entry(dummy)
        messagebox.showwarning.assert_called_once()


if __name__ == "__main__":
    unittest.main()
