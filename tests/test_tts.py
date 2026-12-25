#!/usr/bin/env python3
"""TTS testleri (espeak/say komutlarının kullanımı)."""

import os
import sys
import types
import unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from src.tts import TTSManager
from src.ui import MainApp


class TestTTSManager(unittest.TestCase):
    def test_speak_empty_text_returns_false(self):
        tts = TTSManager()
        self.assertFalse(tts.speak("   "))

    def test_speak_without_tts_command_returns_false(self):
        with mock.patch("shutil.which", return_value=None):
            tts = TTSManager()
            self.assertFalse(tts.speak("Merhaba"))

    def test_speak_uses_espeak_when_available(self):
        with mock.patch("shutil.which", return_value="/usr/bin/espeak"):
            with mock.patch("subprocess.run") as run:
                tts = TTSManager()
                result = tts.speak("Merhaba dünya")
                self.assertTrue(result)
                self.assertEqual(run.call_args[0][0][0], "espeak")
                self.assertIn("Merhaba dünya", run.call_args[0][0])

    def test_speak_uses_say_when_espeak_missing(self):
        with mock.patch("shutil.which", side_effect=lambda name: "/usr/bin/say" if name == "say" else None):
            with mock.patch("subprocess.run") as run:
                tts = TTSManager()
                result = tts.speak("Selam")
                self.assertTrue(result)
                self.assertEqual(run.call_args[0][0][0], "say")


class TestSpeakFirstEntry(unittest.TestCase):
    def test_speak_first_entry_uses_first_entry_turkish(self):
        entry = types.SimpleNamespace(english="bank", turkish="banka")
        dummy = types.SimpleNamespace(entries=[entry])
        with mock.patch.object(TTSManager, "speak", return_value=True) as speak:
            MainApp.speak_first_entry(dummy)
        speak.assert_called_once_with("banka")

    def test_speak_first_entry_warns_without_entries(self):
        dummy = types.SimpleNamespace(entries=[])
        with mock.patch("src.ui.messagebox") as messagebox:
            MainApp.speak_first_entry(dummy)
        messagebox.showwarning.assert_called_once()


if __name__ == "__main__":
    unittest.main()
