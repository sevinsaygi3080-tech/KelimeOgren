import os
import types
from pathlib import Path

import pytest

from src.ui_backup import UiBackupMixin


class FakeApp(UiBackupMixin):
    def __init__(self, root):
        self.root = root
        self.dark_mode = False


def _data_path(user_dir):
    def data_path(filename):
        return str(Path(user_dir) / filename)

    return data_path


def test_load_ui_settings_missing_file_returns_empty(monkeypatch, tmp_path):
    user_dir = tmp_path / "user"
    user_dir.mkdir()
    monkeypatch.setattr("src.ui_backup.data_path", _data_path(user_dir))
    monkeypatch.setattr("src.ui_backup.os.path.expanduser", lambda _: str(tmp_path / "home"))

    app = FakeApp(types.SimpleNamespace(state=lambda: "normal", geometry=lambda: "1x1+0+0"))
    assert app.load_ui_settings() == {}


def test_save_and_load_ui_settings_roundtrip(monkeypatch, tmp_path):
    user_dir = tmp_path / "user"
    user_dir.mkdir()
    monkeypatch.setattr("src.ui_backup.data_path", _data_path(user_dir))
    monkeypatch.setattr("src.ui_backup.os.path.expanduser", lambda _: str(tmp_path / "home"))

    root = types.SimpleNamespace(state=lambda: "zoomed", geometry=lambda: "800x600+10+20")
    app = FakeApp(root)
    app.dark_mode = True
    app.save_ui_settings()

    settings = app.load_ui_settings()
    assert settings["dark_mode"] is True
    assert settings["window_state"] == "zoomed"
    assert settings["window_geometry"] == "800x600+10+20"


def test_load_ui_settings_falls_back_to_old_theme_file(monkeypatch, tmp_path):
    user_dir = tmp_path / "user"
    user_dir.mkdir()
    home_dir = tmp_path / "home"
    home_dir.mkdir()
    (home_dir / ".kelimeogren_theme").write_text("dark", encoding="utf-8")

    monkeypatch.setattr("src.ui_backup.data_path", _data_path(user_dir))
    monkeypatch.setattr("src.ui_backup.os.path.expanduser", lambda _: str(home_dir))

    app = FakeApp(types.SimpleNamespace(state=lambda: "normal", geometry=lambda: "1x1+0+0"))
    settings = app.load_ui_settings()
    assert settings.get("dark_mode") is True


def test_load_ui_settings_old_theme_light(monkeypatch, tmp_path):
    user_dir = tmp_path / "user"
    user_dir.mkdir()
    home_dir = tmp_path / "home"
    home_dir.mkdir()
    (home_dir / ".kelimeogren_theme").write_text("light", encoding="utf-8")

    monkeypatch.setattr("src.ui_backup.data_path", _data_path(user_dir))
    monkeypatch.setattr("src.ui_backup.os.path.expanduser", lambda _: str(home_dir))

    app = FakeApp(types.SimpleNamespace(state=lambda: "normal", geometry=lambda: "1x1+0+0"))
    settings = app.load_ui_settings()
    assert settings.get("dark_mode") is False
