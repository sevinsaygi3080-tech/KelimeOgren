#!/usr/bin/env python3
"""Sağlayıcı ayar dialogu ve yedek sağlayıcı uyarı ekranları için headless UI testleri.

Sanal ekran (xvfb) altında çalıştırılmalıdır:
    xvfb-run -a python3 -m pytest tests/test_provider_ui.py -q
"""

import os
import sys
import time
import types
import unittest
from unittest.mock import patch

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from src.ai_providers import FALLBACK_PROVIDER_NOTICE
from src.table_viewer import EnhancedTableViewer
from src.ui_provider_settings import UiProviderSettingsMixin
from src.ui_updates import UiUpdatesMixin


def _walk(widget):
    yield widget
    for child in widget.winfo_children():
        yield from _walk(child)


def _widgets(root, cls, predicate=None):
    return [
        widget
        for widget in _walk(root)
        if isinstance(widget, cls) and (predicate is None or predicate(widget))
    ]


def _exists(window):
    import tkinter as tk

    try:
        return bool(window.winfo_exists())
    except tk.TclError:
        return False


def _label_value(label):
    text = str(label.cget("text"))
    var = str(label.cget("textvariable"))
    if var:
        text = str(label.getvar(var))
    return text


def _find_toplevel(root, title_part):
    import tkinter as tk

    for widget in _walk(root):
        if isinstance(widget, tk.Toplevel) and title_part in widget.title():
            return widget
    return None


class _TkTestCase(unittest.TestCase):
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

    def tearDown(self):
        import tkinter as tk

        for widget in list(self.root.winfo_children()):
            if isinstance(widget, tk.Toplevel):
                try:
                    widget.grab_release()
                except tk.TclError:
                    pass
                try:
                    widget.destroy()
                except tk.TclError:
                    pass
        self.root.update()

    def _assert_inside_screen(self, window):
        window.update_idletasks()
        self.root.update()
        screen_w = window.winfo_screenwidth()
        screen_h = window.winfo_screenheight()
        width = window.winfo_width()
        height = window.winfo_height()
        x = window.winfo_rootx()
        y = window.winfo_rooty()
        self.assertGreaterEqual(x, 0)
        self.assertGreaterEqual(y, 0)
        self.assertLessEqual(x + width, screen_w)
        self.assertLessEqual(y + height, screen_h)


class _SettingsAssistant:
    def __init__(self, keys=None):
        self.client_preference = "groq"
        self.provider = "groq"
        self._keys = dict(keys or {})
        for provider in UiProviderSettingsMixin.PROVIDER_DISPLAY:
            setattr(self, f"{provider}_api_key", self._keys.get(provider, ""))
            setattr(self, f"{provider}_model", self._keys.get(f"{provider}_model", ""))
        self.saved = []
        self.init_calls = []
        self.selected = []

    def load_api_keys(self):
        return dict(self._keys)

    def save_api_keys(self, keys):
        self.saved.append(dict(keys))
        self._keys = dict(keys)
        return True

    def select_provider(self, provider):
        self.client_preference = provider
        self.provider = provider
        self.selected.append(provider)

    def provider_model_label(self, provider=""):
        current = provider or self.client_preference
        return f"{UiProviderSettingsMixin.PROVIDER_DISPLAY[current]} | test-model"

    def _validate_provider_model_compatibility(self):
        return True

    def _init_groq_client(self):
        self.init_calls.append("groq")
        self.groq_client = object()

    def _init_cohere_client(self):
        self.init_calls.append("cohere")
        self.cohere_client = object()

    def _init_ollama_client(self):
        self.init_calls.append("ollama")
        self.ollama_client = object()

    def _init_nim_client(self):
        self.init_calls.append("nim")
        self.nim_client = object()


class _SettingsHost(UiProviderSettingsMixin):
    def __init__(self, root, assistant):
        self.root = root
        self.data_loader = types.SimpleNamespace(ai_assistant=assistant)
        self.explanation_viewer = types.SimpleNamespace(
            set_ai_assistant=lambda assistant: None
        )
        self._has_ai_client = lambda: False


class _CoreMeaningAssistant:
    def __init__(self):
        self.last_request_fallback = False

    def reset_provider_status(self):
        self.last_request_fallback = False

    def has_available_provider(self):
        return True

    def provider_model_label(self):
        return "Groq | test-model"

    def get_core_meaning(self, word):
        self.last_request_fallback = True
        return "temel anlam"


class TestProviderSettingsDialog(_TkTestCase):
    def _open_dialog(self, assistant):
        host = _SettingsHost(self.root, assistant)
        host.set_api_key()
        self.root.update()
        dialog = _find_toplevel(self.root, "AI Ayarları")
        self.assertIsNotNone(dialog, "Ayar dialogu açılmadı")
        return host, dialog

    def _provider_frames(self, dialog):
        import tkinter as tk

        frames = _widgets(dialog, tk.LabelFrame)
        return {str(frame.cget("text")): frame for frame in frames}

    def test_dialog_renders_providers_and_fits_screen(self):
        import tkinter as tk

        assistant = _SettingsAssistant(
            {
                "groq": "gsk-existing-secret",
                "groq_model": "llama-test",
                "provider": "groq",
            }
        )
        _host, dialog = self._open_dialog(assistant)

        self._assert_inside_screen(dialog)

        frames = self._provider_frames(dialog)
        self.assertIn("Aktif Sağlayıcı", frames)
        for label in UiProviderSettingsMixin.PROVIDER_DISPLAY.values():
            self.assertIn(label, frames)

        radios = _widgets(dialog, tk.Radiobutton)
        self.assertEqual(len(radios), 4)

        for key, label in UiProviderSettingsMixin.PROVIDER_DISPLAY.items():
            entries = _widgets(frames[label], tk.Entry)
            self.assertEqual(len(entries), 2, f"{key} için key/model alanı yok")
            self.assertEqual(entries[0].cget("show"), "*")
            if key == "groq":
                self.assertTrue(entries[0].get().endswith("..."))
                self.assertEqual(entries[1].get(), "llama-test")

        canvases = _widgets(dialog, tk.Canvas)
        self.assertTrue(canvases, "Kaydırmalı gövde bulunamadı")
        self.assertTrue(canvases[0].cget("yscrollcommand"))

        buttons = {str(b.cget("text")): b for b in _widgets(dialog, tk.Button)}
        self.assertIn("💾 Kaydet", buttons)
        self.assertIn("İptal", buttons)

    def test_save_preserves_masked_key_and_updates_provider(self):
        import tkinter as tk

        assistant = _SettingsAssistant(
            {
                "groq": "gsk-existing-secret",
                "groq_model": "llama-test",
                "provider": "groq",
            }
        )
        _host, dialog = self._open_dialog(assistant)
        frames = self._provider_frames(dialog)

        groq_entries = _widgets(
            frames[UiProviderSettingsMixin.PROVIDER_DISPLAY["groq"]], tk.Entry
        )
        self.assertTrue(groq_entries[0].get().endswith("..."))
        groq_entries[1].delete(0, tk.END)
        groq_entries[1].insert(0, "groq-new-model")

        nim_label = UiProviderSettingsMixin.PROVIDER_DISPLAY["nim"]
        nim_entries = _widgets(frames[nim_label], tk.Entry)
        nim_entries[0].insert(0, "nim-new-key")
        nim_entries[1].delete(0, tk.END)
        nim_entries[1].insert(0, "meta/test-model")

        nim_radio = next(
            r for r in _widgets(dialog, tk.Radiobutton) if r.cget("text") == nim_label
        )
        nim_radio.invoke()

        save_button = next(
            b for b in _widgets(dialog, tk.Button) if b.cget("text") == "💾 Kaydet"
        )
        with patch("src.ui_provider_settings.messagebox.showinfo") as showinfo:
            save_button.invoke()
            self.root.update()

        self.assertEqual(len(assistant.saved), 1)
        saved = assistant.saved[0]
        self.assertEqual(saved["groq"], "gsk-existing-secret")
        self.assertEqual(saved["groq_model"], "groq-new-model")
        self.assertEqual(saved["nim"], "nim-new-key")
        self.assertEqual(saved["nim_model"], "meta/test-model")
        self.assertEqual(saved["provider"], "nim")
        self.assertEqual(assistant.selected, ["nim"])
        self.assertEqual(
            sorted(assistant.init_calls), ["cohere", "groq", "nim", "ollama"]
        )
        showinfo.assert_called_once()
        self.assertEqual(showinfo.call_args.args[0], "Başarılı")
        self.assertFalse(_exists(dialog))

    def test_empty_keys_warn_and_cancel_closes_dialog(self):
        import tkinter as tk

        _host, dialog = self._open_dialog(_SettingsAssistant())
        save_button = next(
            b for b in _widgets(dialog, tk.Button) if b.cget("text") == "💾 Kaydet"
        )
        with patch("src.ui_provider_settings.messagebox.showwarning") as showwarning:
            save_button.invoke()
            self.root.update()
        showwarning.assert_called_once()
        self.assertIn("API key", showwarning.call_args.args[1])
        self.assertTrue(_exists(dialog))

        cancel_button = next(
            b for b in _widgets(dialog, tk.Button) if b.cget("text") == "İptal"
        )
        cancel_button.invoke()
        self.root.update()
        self.assertFalse(_exists(dialog))


class TestFallbackProviderWarningScreens(_TkTestCase):
    def test_table_viewer_shows_fallback_warning(self):
        import tkinter as tk

        assistant = types.SimpleNamespace(last_request_fallback=True)
        loader = types.SimpleNamespace(ai_assistant=assistant)
        ai_result = "Cümle: Bu uzun bir yedek sağlayıcı analiz yanıtıdır. " * 4
        viewer = EnhancedTableViewer(
            self.root, table_html="", sentence=ai_result, data_loader=loader
        )
        self.root.update()
        try:
            self._assert_inside_screen(viewer.window)
            notices = _widgets(
                viewer.window,
                tk.Label,
                lambda label: _label_value(label) == FALLBACK_PROVIDER_NOTICE,
            )
            self.assertTrue(notices, "Tablo görüntüleyicide yedek uyarısı yok")
        finally:
            viewer.window.destroy()

    def test_flashcard_core_meaning_popup_shows_fallback_warning(self):
        import tkinter as tk

        from src.flashcard_ai import FlashcardAIMixin

        window = tk.Toplevel(self.root)
        assistant = _CoreMeaningAssistant()
        host = types.SimpleNamespace(
            window=window,
            explanation_viewer=types.SimpleNamespace(
                ai_assistant=assistant,
                save_ai_content_auto=lambda *args, **kwargs: None,
            ),
        )
        class _InlineThread:
            def __init__(self, target=None, daemon=None):
                self.target = target

            def start(self):
                self.target()

        with patch("src.flashcard_ai.threading.Thread", _InlineThread):
            FlashcardAIMixin.show_core_meaning(host, "hope")

        deadline = time.time() + 5
        popup = None
        while time.time() < deadline:
            self.root.update()
            popup = _find_toplevel(self.root, "Temel Anlamı")
            if popup is not None:
                break
            time.sleep(0.05)

        self.assertIsNotNone(popup, "Temel anlam popup'ı açılmadı")
        self._assert_inside_screen(popup)
        notices = _widgets(
            popup,
            tk.Label,
            lambda label: _label_value(label) == FALLBACK_PROVIDER_NOTICE,
        )
        self.assertTrue(notices, "Kart AI popup'ında yedek uyarısı yok")
        self.assertEqual(assistant.last_request_fallback, True)

    def test_explanation_popup_prefixes_fallback_warning(self):
        import tkinter as tk

        from src.explanation_viewer import WordExplanationViewer

        viewer = WordExplanationViewer(self.root)
        viewer.save_ai_content_auto = lambda *args, **kwargs: True
        viewer.ai_assistant = types.SimpleNamespace(
            last_request_fallback=True,
            provider_model_label=lambda: "Groq | test-model",
        )
        loading = tk.Frame(self.root)
        viewer._show_core_meaning_result(loading, "hope", "Umut")
        self.root.update()

        popup = _find_toplevel(self.root, "Temel Anlamı")
        self.assertIsNotNone(popup, "Açıklama popup'ı açılmadı")
        self._assert_inside_screen(popup)
        text_widgets = _widgets(popup, tk.Text)
        self.assertTrue(text_widgets, "Açıklama metin alanı yok")
        content = text_widgets[0].get("1.0", tk.END).strip()
        self.assertTrue(content.startswith(FALLBACK_PROVIDER_NOTICE))

    def test_paragraph_context_shows_fallback_warning_in_status(self):
        import tkinter as tk

        from src.advanced_features import build_paragraph_context_ui

        class _ParagraphAssistant:
            def __init__(self):
                self.last_request_fallback = False

            def reset_provider_status(self):
                self.last_request_fallback = False

            def provider_model_label(self):
                return "Groq | test-model"

            def translate_paragraph_with_context(self, paragraph):
                self.last_request_fallback = True
                return "He runs (işletiyor) a shop (dükkân)."

        window = tk.Toplevel(self.root)
        assistant = _ParagraphAssistant()
        input_text, result_text = build_paragraph_context_ui(
            window, assistant, window
        )
        input_text.insert("1.0", "He runs a shop.")
        button = next(
            b
            for b in _widgets(window, tk.Button)
            if "Bağlamsal Anlamları Yaz" in str(b.cget("text"))
        )
        button.invoke()

        deadline = time.time() + 5
        shown = False
        while time.time() < deadline:
            self.root.update()
            labels = [_label_value(w) for w in _widgets(window, tk.Label)]
            if any(FALLBACK_PROVIDER_NOTICE in text for text in labels):
                shown = True
                break
            time.sleep(0.05)

        self.assertTrue(shown, "Paragraf ekranında yedek uyarısı yok")
        self.assertEqual(str(button.cget("state")), "normal")
        self.assertIn("(işletiyor)", result_text.get("1.0", tk.END))


if __name__ == "__main__":
    unittest.main()


class TestUpdateRestartPrompt(_TkTestCase):
    def _make(self):
        class Dummy(UiUpdatesMixin):
            def __init__(self, root):
                self.root = root
                self._restarted = False

            def _restart_after_update(self):
                self._restarted = True

        return Dummy(self.root)

    def test_in_place_message_offers_restart(self):
        from tkinter import messagebox

        dummy = self._make()
        with patch.object(messagebox, "askyesno", return_value=True) as ask, \
             patch.object(messagebox, "showinfo"):
            dummy._handle_update_done(None, {}, True, "Güncelleme kuruldu: /tmp/app")
        self.assertTrue(dummy._restarted)
        ask.assert_called_once()

    def test_staged_message_does_not_offer_restart(self):
        from tkinter import messagebox
        from src import ui_updates

        dummy = self._make()
        with patch.object(ui_updates.sys, "platform", "linux"), \
             patch.object(messagebox, "askyesno", return_value=True) as ask, \
             patch.object(messagebox, "showinfo") as info:
            dummy._handle_update_done(None, {}, True, "Güncelleme indirildi: /tmp/app.new")
        self.assertFalse(dummy._restarted)
        ask.assert_not_called()
        shown = info.call_args[0][1]
        self.assertIn("/tmp/app.new", shown)
        self.assertIn("uygulamayı kapatın", shown)
        self.assertIn(".new ekini kaldırın", shown)

    def test_windows_staged_update_starts_helper(self):
        from tkinter import messagebox
        from src import ui_updates

        dummy = self._make()
        destroyed = []
        dummy.root = types.SimpleNamespace(destroy=lambda: destroyed.append(True))
        with patch.object(ui_updates.sys, "platform", "win32"), \
             patch.object(ui_updates.sys, "executable", "/tmp/app.exe"), \
             patch.object(ui_updates.subprocess, "Popen") as popen, \
             patch.object(messagebox, "askyesno", return_value=True), \
             patch.object(messagebox, "showinfo") as info:
            dummy._handle_update_done(None, {}, True, "Güncelleme indirildi: /tmp/app.exe.new")
        popen.assert_called_once_with(
            ["/tmp/app.exe.new", "--finish-update", "/tmp/app.exe"], close_fds=True
        )
        self.assertEqual(destroyed, [True])
        info.assert_not_called()

    def _run_release_notes_case(self, info, ask):
        from tkinter import messagebox
        from src import ui_updates

        dummy = self._make()

        class FakeChecker:
            def __init__(self, parent):
                pass

            def check_async(self, callback):
                callback({"ok": True, "available": True, "info": info})

            def apply_update(self, info, on_done=None, on_progress=None, **kwargs):
                pass

        with patch.object(ui_updates, "UpdateChecker", FakeChecker), \
             patch.object(ui_updates, "installed_package_type", return_value="deb"), \
             patch.object(messagebox, "askyesno", ask), \
             patch.object(messagebox, "showinfo"):
            dummy.check_for_updates()
        return ask

    def test_release_notes_shown_when_present(self):
        from unittest.mock import MagicMock
        from tkinter import messagebox

        ask = MagicMock(return_value=False)
        info = {"tag": "v1.0.18", "body": "Yeni kelime listesi eklendi."}
        self._run_release_notes_case(info, ask)
        message = ask.call_args[0][1]
        self.assertIn("Yeni kelime listesi eklendi.", message)

    def test_release_notes_fallback_when_empty(self):
        from unittest.mock import MagicMock
        from tkinter import messagebox

        ask = MagicMock(return_value=False)
        info = {"tag": "v1.0.18", "body": "   "}
        self._run_release_notes_case(info, ask)
        message = ask.call_args[0][1]
        self.assertIn("Sürüm notu bulunamadı.", message)

    def test_release_notes_fallback_when_missing(self):
        from unittest.mock import MagicMock
        from tkinter import messagebox

        ask = MagicMock(return_value=False)
        info = {"tag": "v1.0.18"}
        self._run_release_notes_case(info, ask)
        message = ask.call_args[0][1]
        self.assertIn("Sürüm notu bulunamadı.", message)

    def test_cancel_button_aborts_download(self):
        from tkinter import messagebox
        from src import ui_updates

        dummy = self._make()
        captured = {}

        class FakeChecker:
            def __init__(self, parent):
                self.parent = parent

            def check_async(self, callback):
                callback(
                    {
                        "ok": True,
                        "available": True,
                        "info": {"tag": "v1.0.18", "body": "Notlar"},
                    }
                )

            def apply_update(self, info, on_done=None, on_progress=None, should_cancel=None):
                captured["on_done"] = on_done
                captured["should_cancel"] = should_cancel

        with patch.object(ui_updates, "UpdateChecker", FakeChecker), \
             patch.object(ui_updates, "installed_package_type", return_value="appimage"), \
             patch.object(messagebox, "askyesno", return_value=True), \
             patch.object(messagebox, "showinfo") as info_mock:
            dummy.check_for_updates()

            progress_win = _find_toplevel(self.root, "Güncelleme")
            self.assertIsNotNone(progress_win)
            buttons = [b for b in _widgets(progress_win, __import__("tkinter").Button)
                       if str(b.cget("text")) == "İptal"]
            self.assertEqual(len(buttons), 1)

            self.assertFalse(captured["should_cancel"]())
            buttons[0].invoke()
            self.root.update()
            self.assertTrue(captured["should_cancel"]())
            self.assertEqual(str(buttons[0].cget("state")), "disabled")

            captured["on_done"](False, "Güncelleme iptal edildi.")
            self.assertTrue(info_mock.called)
            self.assertIn("iptal", info_mock.call_args[0][1].lower())

            try:
                progress_win.destroy()
            except Exception:
                pass

    def test_windows_uses_in_app_download(self):
        from tkinter import messagebox
        from src import ui_updates

        dummy = self._make()
        applied = []

        class FakeChecker:
            def __init__(self, parent):
                pass

            def check_async(self, callback):
                callback(
                    {
                        "ok": True,
                        "available": True,
                        "info": {"tag": "v1.0.18", "windows_url": "https://x/app.exe"},
                    }
                )

            def apply_update(self, info, on_done=None, on_progress=None, **kwargs):
                applied.append(info)

        with patch.object(ui_updates, "UpdateChecker", FakeChecker), \
             patch.object(ui_updates, "installed_package_type", return_value="windows"), \
             patch.object(messagebox, "askyesno", return_value=True), \
             patch.object(messagebox, "showinfo"):
            dummy.check_for_updates()
        self.assertEqual(len(applied), 1)

    def test_progress_window_shows_determinate_and_indeterminate(self):
        from tkinter import messagebox, ttk
        from src import ui_updates

        dummy = self._make()
        captured = {}

        class FakeChecker:
            def __init__(self, parent):
                pass

            def check_async(self, callback):
                callback(
                    {
                        "ok": True,
                        "available": True,
                        "info": {"tag": "v1.0.18", "body": "Notlar"},
                    }
                )

            def apply_update(self, info, on_done=None, on_progress=None, should_cancel=None):
                captured["on_progress"] = on_progress
                captured["on_done"] = on_done

        with patch.object(ui_updates, "UpdateChecker", FakeChecker), \
             patch.object(ui_updates, "installed_package_type", return_value="appimage"), \
             patch.object(messagebox, "askyesno", return_value=True):
            dummy.check_for_updates()

        self.assertIn("on_progress", captured)
        progress_win = _find_toplevel(self.root, "Güncelleme")
        self.assertIsNotNone(progress_win, "İndirme penceresi açılmadı")

        bars = _widgets(progress_win, ttk.Progressbar)
        labels = _widgets(progress_win, ttk.Label) + _widgets(progress_win, __import__("tkinter").Label)
        self.assertEqual(len(bars), 1)
        bar = bars[0]

        captured["on_progress"](5 * 1024 * 1024, 10 * 1024 * 1024)
        self.root.update()
        self.assertEqual(str(bar.cget("mode")), "determinate")
        self.assertAlmostEqual(float(bar.cget("value")), 50.0, delta=0.1)
        texts = [_label_value(l) for l in labels]
        self.assertTrue(any("5.0 MB / 10.0 MB" in t for t in texts), texts)

        captured["on_progress"](2 * 1024 * 1024, 0)
        self.root.update()
        self.assertEqual(str(bar.cget("mode")), "indeterminate")
        texts = [_label_value(l) for l in labels]
        self.assertTrue(any("2.0 MB indirildi" in t for t in texts), texts)

        try:
            bar.stop()
        except Exception:
            pass
        try:
            progress_win.destroy()
        except Exception:
            pass
