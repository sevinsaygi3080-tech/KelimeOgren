import os

import pytest

tk = pytest.importorskip("tkinter")


def _has_display():
    if not os.environ.get("DISPLAY") and not os.environ.get("WAYLAND_DISPLAY"):
        return False
    try:
        root = tk.Tk()
        root.destroy()
        return True
    except tk.TclError:
        return False


@pytest.mark.skipif(not _has_display(), reason="GUI display not available")
def test_main_app_menu_and_study_button(monkeypatch, tmp_path):
    user_dir = tmp_path / "user"
    user_dir.mkdir()
    monkeypatch.setattr("src.ui_backup.data_path", lambda filename: str(user_dir / filename))

    from src.ui import MainApp

    app = MainApp()
    try:
        menubar = app.root.nametowidget(app.root.cget("menu"))
        labels = []
        for i in range(menubar.index("end") + 1):
            try:
                labels.append(menubar.entrycget(i, "label"))
            except tk.TclError:
                pass
        assert labels == ["Dosya", "Öğrenme", "Araçlar", "Ayarlar", "Yardım"]
        assert hasattr(app, "study_button")
    finally:
        app.root.destroy()


@pytest.mark.skipif(not _has_display(), reason="GUI display not available")
def test_auto_load_does_not_show_success_message(monkeypatch, tmp_path):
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
        monkeypatch.setattr(app.data_loader, "load_file_automatically", lambda: setattr(app.data_loader, "entries", []) or True)
        app.data_loader.entries = []
        app.auto_load_last_file()
        assert shown == []
    finally:
        app.root.destroy()
