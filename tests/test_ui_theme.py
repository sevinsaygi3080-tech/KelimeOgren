import os
import types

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
def test_apply_theme_uses_dark_palette_and_preserves_semantic_colors(monkeypatch, tmp_path):
    user_dir = tmp_path / "user"
    user_dir.mkdir()
    monkeypatch.setattr("src.ui_backup.data_path", lambda filename: str(user_dir / filename))

    from src.ui import MainApp

    app = MainApp()
    try:
        frame = tk.Frame(app.root)
        neutral_label = tk.Label(frame, text="neutral", fg="#2c3e50")
        semantic_label = tk.Label(frame, text="semantic", fg="#27ae60")
        frame.pack()

        app.dark_mode = True
        app.apply_theme()

        assert app.root.cget("bg") == "#1e1e1e"
        assert neutral_label.cget("bg") == "#1e1e1e"
        assert neutral_label.cget("fg") == "#f0f0f0"
        assert semantic_label.cget("bg") == "#1e1e1e"
        assert semantic_label.cget("fg") == "#27ae60"
    finally:
        app.root.destroy()


@pytest.mark.skipif(not _has_display(), reason="GUI display not available")
def test_apply_theme_light_palette(monkeypatch, tmp_path):
    user_dir = tmp_path / "user"
    user_dir.mkdir()
    monkeypatch.setattr("src.ui_backup.data_path", lambda filename: str(user_dir / filename))

    from src.ui import MainApp

    app = MainApp()
    try:
        frame = tk.Frame(app.root)
        neutral_label = tk.Label(frame, text="neutral", fg="#555555")
        frame.pack()

        app.dark_mode = False
        app.apply_theme()

        assert app.root.cget("bg") == "#e8f4fd"
        assert neutral_label.cget("bg") == "#e8f4fd"
        assert neutral_label.cget("fg") == "#2c3e50"
    finally:
        app.root.destroy()


@pytest.mark.skipif(not _has_display(), reason="GUI display not available")
def test_toggle_theme_flips_mode_and_persists(monkeypatch, tmp_path):
    user_dir = tmp_path / "user"
    user_dir.mkdir()
    monkeypatch.setattr("src.ui_backup.data_path", lambda filename: str(user_dir / filename))

    from src.ui import MainApp

    app = MainApp()
    try:
        app.dark_mode = False
        app.apply_theme()
        assert app.root.cget("bg") == "#e8f4fd"

        app.toggle_theme()

        assert app.dark_mode is True
        assert app.root.cget("bg") == "#1e1e1e"
        settings = app.load_ui_settings()
        assert settings.get("dark_mode") is True
    finally:
        app.root.destroy()


@pytest.mark.skipif(not _has_display(), reason="GUI display not available")
def test_toplevel_created_after_theme_gets_current_palette(monkeypatch, tmp_path):
    user_dir = tmp_path / "user"
    user_dir.mkdir()
    monkeypatch.setattr("src.ui_backup.data_path", lambda filename: str(user_dir / filename))

    from src.ui import MainApp

    app = MainApp()
    try:
        app.dark_mode = True
        app.apply_theme()

        dialog = tk.Toplevel(app.root)
        neutral_label = tk.Label(dialog, text="neutral", fg="#555555")
        semantic_label = tk.Label(dialog, text="semantic", fg="#27ae60")
        neutral_label.pack()
        semantic_label.pack()
        app.root.update()

        assert dialog.cget("bg") == "#1e1e1e"
        assert neutral_label.cget("bg") == "#1e1e1e"
        assert neutral_label.cget("fg") == "#f0f0f0"
        assert semantic_label.cget("bg") == "#1e1e1e"
        assert semantic_label.cget("fg") == "#27ae60"
    finally:
        app.root.destroy()
