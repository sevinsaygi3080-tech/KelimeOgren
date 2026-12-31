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


@pytest.mark.skipif(not _has_display(), reason="GUI display not available")
def test_theme_applies_to_entry_and_listbox(monkeypatch, tmp_path):
    user_dir = tmp_path / "user"
    user_dir.mkdir()
    monkeypatch.setattr("src.ui_backup.data_path", lambda filename: str(user_dir / filename))

    from src.ui import MainApp

    app = MainApp()
    try:
        app.dark_mode = True
        app.apply_theme()

        entry = tk.Entry(app.root)
        listbox = tk.Listbox(app.root)
        entry.pack()
        listbox.pack()
        app.root.update()

        assert entry.cget("bg") == "#1e1e1e"
        assert entry.cget("fg") == "#f0f0f0"
        assert entry.cget("insertbackground") == "#f0f0f0"
        assert listbox.cget("bg") == "#1e1e1e"
        assert listbox.cget("fg") == "#f0f0f0"
    finally:
        app.root.destroy()


@pytest.mark.skipif(not _has_display(), reason="GUI display not available")
def test_semantic_button_colors_are_preserved(monkeypatch, tmp_path):
    user_dir = tmp_path / "user"
    user_dir.mkdir()
    monkeypatch.setattr("src.ui_backup.data_path", lambda filename: str(user_dir / filename))

    from src.ui import MainApp

    app = MainApp()
    try:
        button = tk.Button(app.root, text="Kaydet", bg="#27ae60", fg="white")
        neutral_button = tk.Button(app.root, text="İptal")
        button.pack()
        neutral_button.pack()

        app.dark_mode = True
        app.apply_theme()

        assert button.cget("bg") == "#27ae60"
        assert neutral_button.cget("bg") == "#1e1e1e"
        assert neutral_button.cget("fg") == "#f0f0f0"
    finally:
        app.root.destroy()


@pytest.mark.skipif(not _has_display(), reason="GUI display not available")
def test_ttk_style_follows_theme(monkeypatch, tmp_path):
    user_dir = tmp_path / "user"
    user_dir.mkdir()
    monkeypatch.setattr("src.ui_backup.data_path", lambda filename: str(user_dir / filename))

    from src.ui import MainApp
    import tkinter.ttk as ttk

    app = MainApp()
    try:
        app.dark_mode = False
        app.apply_theme()
        style = ttk.Style()
        assert style.lookup("TFrame", "background") == "#e8f4fd"
        assert style.lookup("TLabel", "foreground") == "#2c3e50"

        app.dark_mode = True
        app.apply_theme()
        assert style.lookup("TFrame", "background") == "#1e1e1e"
        assert style.lookup("TLabel", "foreground") == "#f0f0f0"
    finally:
        app.root.destroy()


@pytest.mark.skipif(not _has_display(), reason="GUI display not available")
def test_ttk_widgets_follow_theme(monkeypatch, tmp_path):
    user_dir = tmp_path / "user"
    user_dir.mkdir()
    monkeypatch.setattr("src.ui_backup.data_path", lambda filename: str(user_dir / filename))

    from src.ui import MainApp
    import tkinter.ttk as ttk

    app = MainApp()
    try:
        app.dark_mode = True
        app.apply_theme()
        style = ttk.Style()
        assert style.lookup("TFrame", "background") == "#1e1e1e"
        assert style.lookup("TLabel", "background") == "#1e1e1e"
        assert style.lookup("TLabel", "foreground") == "#f0f0f0"
        assert style.lookup("TButton", "background") == "#1e1e1e"
        assert style.lookup("TButton", "foreground") == "#f0f0f0"
        assert style.lookup("TEntry", "fieldbackground") == "#1e1e1e"
        assert style.lookup("TEntry", "foreground") == "#f0f0f0"
        assert style.lookup("TCombobox", "fieldbackground") == "#1e1e1e"
        assert style.lookup("TCombobox", "foreground") == "#f0f0f0"
        assert style.lookup("TScrollbar", "background") == "#1e1e1e"

        app.dark_mode = False
        app.apply_theme()
        assert style.lookup("TFrame", "background") == "#e8f4fd"
        assert style.lookup("TLabel", "foreground") == "#2c3e50"
        assert style.lookup("TEntry", "fieldbackground") == "#e8f4fd"
        assert style.lookup("TCombobox", "fieldbackground") == "#e8f4fd"
        assert style.lookup("TScrollbar", "background") == "#e8f4fd"
    finally:
        app.root.destroy()


@pytest.mark.skipif(not _has_display(), reason="GUI display not available")
def test_menu_follows_theme(monkeypatch, tmp_path):
    user_dir = tmp_path / "user"
    user_dir.mkdir()
    monkeypatch.setattr("src.ui_backup.data_path", lambda filename: str(user_dir / filename))

    from src.ui import MainApp

    app = MainApp()
    try:
        menu = app.root.nametowidget(app.root.cget("menu"))

        app.dark_mode = True
        app.apply_theme()
        assert str(menu.cget("bg")) == "#1e1e1e"
        assert str(menu.cget("fg")) == "#f0f0f0"
        assert str(menu.cget("activebackground")) == "#f0f0f0"
        assert str(menu.cget("activeforeground")) == "#1e1e1e"

        app.dark_mode = False
        app.apply_theme()
        assert str(menu.cget("bg")) == "#e8f4fd"
        assert str(menu.cget("fg")) == "#2c3e50"
        assert str(menu.cget("activebackground")) == "#2c3e50"
    finally:
        app.root.destroy()


@pytest.mark.skipif(not _has_display(), reason="GUI display not available")
def test_toplevel_menu_follows_theme(monkeypatch, tmp_path):
    user_dir = tmp_path / "user"
    user_dir.mkdir()
    monkeypatch.setattr("src.ui_backup.data_path", lambda filename: str(user_dir / filename))

    from src.ui import MainApp

    app = MainApp()
    try:
        app.dark_mode = True
        app.apply_theme()

        dialog = tk.Toplevel(app.root)
        dialog_menu = tk.Menu(dialog, tearoff=0)
        dialog.config(menu=dialog_menu)
        dialog_menu.add_command(label="Öğeler")
        app.root.update()

        assert str(dialog_menu.cget("bg")) == "#1e1e1e"
        assert str(dialog_menu.cget("fg")) == "#f0f0f0"
    finally:
        app.root.destroy()


@pytest.mark.skipif(not _has_display(), reason="GUI display not available")
def test_late_toplevel_with_ttk_and_entry(monkeypatch, tmp_path):
    user_dir = tmp_path / "user"
    user_dir.mkdir()
    monkeypatch.setattr("src.ui_backup.data_path", lambda filename: str(user_dir / filename))

    from src.ui import MainApp
    import tkinter.ttk as ttk

    app = MainApp()
    try:
        app.dark_mode = True
        app.apply_theme()

        dialog = tk.Toplevel(app.root)
        frame = ttk.Frame(dialog)
        label = ttk.Label(frame, text="etiket")
        entry = tk.Entry(frame)
        button = ttk.Button(frame, text="tamam")
        frame.pack(fill="both", expand=True)
        label.pack()
        entry.pack()
        button.pack()
        app.root.update()

        assert str(dialog.cget("bg")) == "#1e1e1e"
        assert str(entry.cget("bg")) == "#1e1e1e"
        assert str(entry.cget("fg")) == "#f0f0f0"
        assert str(entry.cget("insertbackground")) == "#f0f0f0"
        style = ttk.Style()
        assert style.lookup("TFrame", "background") == "#1e1e1e"
        assert style.lookup("TLabel", "foreground") == "#f0f0f0"
        assert style.lookup("TButton", "foreground") == "#f0f0f0"
    finally:
        app.root.destroy()
