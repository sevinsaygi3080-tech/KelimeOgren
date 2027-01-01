import os

import pytest

REQUIRE_DISPLAY_ENV = "KELIMEOGREN_REQUIRE_DISPLAY"


def _display_required():
    return os.environ.get(REQUIRE_DISPLAY_ENV) == "1"


def _skip_or_fail(message, exc=None):
    if _display_required():
        detail = f"{message}: {exc}" if exc else message
        pytest.fail(detail, pytrace=False)
    pytest.skip(message)


@pytest.fixture
def tk():
    """Tkinter'i başlatır. CI'da ekran zorunludur (skip yok)."""
    try:
        import tkinter as tk_module
    except Exception as exc:
        _skip_or_fail("tkinter yüklenemedi", exc)
    if not os.environ.get("DISPLAY") and not os.environ.get("WAYLAND_DISPLAY"):
        _skip_or_fail("GUI ekranı yok")
    try:
        root = tk_module.Tk()
        root.destroy()
    except tk_module.TclError as exc:
        _skip_or_fail("Tkinter başlatılamadı", exc)
    return tk_module


def test_main_app_menu_and_study_button(tk, monkeypatch, tmp_path):
    user_dir = tmp_path / "user"
    user_dir.mkdir()
    monkeypatch.setattr("src.ui_backup.data_path", lambda filename: str(user_dir / filename))

    from src.ui import MainApp

    app = MainApp()
    try:
        # Tkinter ana pencere başladı mı?
        assert app.root.winfo_exists()
        assert app.root.title() == "Kelime Öğrenme Uygulaması"

        # Menü çubuğu beklenen sırada ve varlığında mı?
        menubar = app.root.nametowidget(app.root.cget("menu"))
        labels = []
        for i in range(menubar.index("end") + 1):
            try:
                labels.append(menubar.entrycget(i, "label"))
            except tk.TclError:
                pass
        assert labels == ["Dosya", "Öğrenme", "Araçlar", "Ayarlar", "Yardım"]

        # Ana CTA (Öğrenmeye Başla) var ve etkin mi?
        assert app.study_button.cget("text") == "🚀 Öğrenmeye Başla"
        assert str(app.study_button.cget("state")) != "disabled"
        assert app.study_button.cget("command")
    finally:
        app.root.destroy()


def test_auto_load_does_not_show_success_message(tk, monkeypatch, tmp_path):
    user_dir = tmp_path / "user"
    user_dir.mkdir()
    monkeypatch.setattr("src.ui_backup.data_path", lambda filename: str(user_dir / filename))

    from src.ui import MainApp

    shown = []

    def fake_showinfo(*args, **kwargs):
        shown.append(args)

    app = MainApp()
    try:
        monkeypatch.setattr("src.ui_file_loading.messagebox.showinfo", fake_showinfo)
        monkeypatch.setattr(
            app.data_loader,
            "load_file_automatically",
            lambda: setattr(app.data_loader, "entries", []) or True,
        )
        app.data_loader.entries = []
        app.auto_load_last_file()
        assert shown == []
    finally:
        app.root.destroy()
