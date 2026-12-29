#!/usr/bin/env python3
"""Geri alma (rollback) bildirimi için odaklı UI testleri."""

import os
import sys
import types
import unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from src.ui import MainApp


class TestRollbackNotification(unittest.TestCase):
    def _dummy(self):
        return types.SimpleNamespace(
            root=types.SimpleNamespace(mainloop=lambda: None)
        )

    def test_message_box_shown_when_rollback_occurred(self):
        dummy = self._dummy()
        with mock.patch("src.update_checker.startup_health_check") as shc, \
             mock.patch("src.update_checker.rollback_did_occur", return_value=True) as rdo, \
             mock.patch("tkinter.messagebox.showinfo") as showinfo:
            MainApp.run(dummy)
        shc.assert_called_once()
        rdo.assert_called_once()
        showinfo.assert_called_once()
        self.assertEqual(showinfo.call_args.args[0], "Güncelleme")
        self.assertIn("başarısız oldu", showinfo.call_args.args[1])
        self.assertIn("önceki sürüme dönüldü", showinfo.call_args.args[1])

    def test_no_message_box_when_no_rollback(self):
        dummy = self._dummy()
        with mock.patch("src.update_checker.startup_health_check") as shc, \
             mock.patch("src.update_checker.rollback_did_occur", return_value=False) as rdo, \
             mock.patch("tkinter.messagebox.showinfo") as showinfo:
            MainApp.run(dummy)
        shc.assert_called_once()
        rdo.assert_called_once()
        showinfo.assert_not_called()


if __name__ == "__main__":
    unittest.main()
