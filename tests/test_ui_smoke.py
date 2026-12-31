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
def test_main_app_menu_and_study_button():
    from src.ui import MainApp

    app = MainApp()
    try:
        assert hasattr(app, "menubar")
        menubar = app.menubar
        # Menü çubuğu en az Dosya/Araçlar/Ayarlar içerir
        labels = []
        for i in range(menubar.index("end") + 1):
            try:
                labels.append(menubar.entrycget(i, "label"))
            except tk.TclError:
                pass
        assert "Dosya" in labels
        assert "Araçlar" in labels
        assert "Ayarlar" in labels
        assert hasattr(app, "study_button")
    finally:
        app.root.destroy()
