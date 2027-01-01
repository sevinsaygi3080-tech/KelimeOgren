import logging

from src import data_loader_file_ops as file_ops
from src.data_loader_file_ops import FileOpsMixin
from src.ui_file_loading import (
    AUTO_LOAD_FAILURE_MESSAGES,
    AUTO_LOAD_NO_FILE_MESSAGE,
    AUTO_LOAD_UNKNOWN_FAILURE_MESSAGE,
    UiFileLoadingMixin,
)


class FakeLoader(FileOpsMixin):
    def __init__(self):
        self.entries = []
        self.saved = []

    def parse_kelimeler_toml_native(self, filepath):
        return []

    def parse_toml_content_universal(self, content):
        return []

    def save_recent_file(self, filepath):
        self.saved.append(filepath)


def _make_loader(monkeypatch, tmp_path):
    monkeypatch.setattr(
        "src.data_loader_file_ops.ui_backup.data_path",
        lambda filename: str(tmp_path / filename),
    )
    monkeypatch.setattr(file_ops.time, "sleep", lambda _seconds: None)
    return FakeLoader()


class FakeLabel:
    def __init__(self):
        self.configs = []

    def config(self, **kwargs):
        self.configs.append(kwargs)


class FakeDataLoader:
    def __init__(self, result=False, status=None, error=None):
        self.result = result
        self.auto_load_status = status
        self.auto_load_error = error
        self.entries = []

    def load_file_automatically(self):
        return self.result


class FakeApp(UiFileLoadingMixin):
    def __init__(self, result=False, status=None, error=None):
        self.data_loader = FakeDataLoader(result=result, status=status, error=error)
        self.last_file_path = None
        self.entries = []
        self.file_status_label = FakeLabel()
        self.saved_last_paths = []

    def save_last_file_path(self, file_path):
        self.saved_last_paths.append(file_path)


def test_missing_auto_load_file_sets_no_file_status(monkeypatch, tmp_path):
    loader = _make_loader(monkeypatch, tmp_path)

    result = loader.load_file_automatically()

    assert result is False
    assert loader.auto_load_status == file_ops.AUTO_LOAD_NO_FILE
    assert loader.auto_load_error is None
    assert loader.saved == []


def test_locked_auto_load_file_sets_read_error_status(monkeypatch, tmp_path):
    loader = _make_loader(monkeypatch, tmp_path)
    (tmp_path / "kelimeler.toml").write_text("x", encoding="utf-8")
    calls = {"count": 0}

    def locked(_filepath):
        calls["count"] += 1
        raise PermissionError("locked")

    loader.parse_kelimeler_toml_native = locked

    result = loader.load_file_automatically()

    assert result is False
    assert calls["count"] == 3
    assert loader.auto_load_status == file_ops.AUTO_LOAD_READ_ERROR
    assert loader.auto_load_error == "locked"
    assert loader.saved == []


def test_empty_auto_load_file_sets_empty_status(monkeypatch, tmp_path):
    loader = _make_loader(monkeypatch, tmp_path)
    (tmp_path / "kelimeler.toml").write_text("", encoding="utf-8")

    result = loader.load_file_automatically()

    assert result is False
    assert loader.auto_load_status == file_ops.AUTO_LOAD_EMPTY
    assert loader.saved == []


def test_parse_error_auto_load_file_sets_parse_error_status(monkeypatch, tmp_path):
    loader = _make_loader(monkeypatch, tmp_path)
    (tmp_path / "kelimeler.toml").write_text("x", encoding="utf-8")

    def bad_parse(_filepath):
        raise ValueError("bozuk toml")

    loader.parse_kelimeler_toml_native = bad_parse

    result = loader.load_file_automatically()

    assert result is False
    assert loader.auto_load_status == file_ops.AUTO_LOAD_PARSE_ERROR
    assert loader.auto_load_error == "bozuk toml"
    assert loader.saved == []


def test_ui_reports_read_error_with_status_label_and_log(caplog):
    app = FakeApp(status=file_ops.AUTO_LOAD_READ_ERROR, error="locked")

    with caplog.at_level(logging.WARNING):
        app.auto_load_last_file()

    last = app.file_status_label.configs[-1]
    assert last["text"] == AUTO_LOAD_FAILURE_MESSAGES[file_ops.AUTO_LOAD_READ_ERROR]
    assert last["fg"] == "#e67e22"
    assert "kilitli veya okunamıyor" in caplog.text
    assert "locked" in caplog.text
    assert app.saved_last_paths == []


def test_ui_reports_empty_auto_load_with_status_label(caplog):
    app = FakeApp(status=file_ops.AUTO_LOAD_EMPTY)

    with caplog.at_level(logging.WARNING):
        app.auto_load_last_file()

    last = app.file_status_label.configs[-1]
    assert last["text"] == AUTO_LOAD_FAILURE_MESSAGES[file_ops.AUTO_LOAD_EMPTY]
    assert last["fg"] == "#e67e22"
    assert "boş veya geçerli kelime yok" in caplog.text


def test_ui_reports_parse_error_with_status_label(caplog):
    app = FakeApp(status=file_ops.AUTO_LOAD_PARSE_ERROR, error="bozuk toml")

    with caplog.at_level(logging.WARNING):
        app.auto_load_last_file()

    last = app.file_status_label.configs[-1]
    assert last["text"] == AUTO_LOAD_FAILURE_MESSAGES[file_ops.AUTO_LOAD_PARSE_ERROR]
    assert last["fg"] == "#e67e22"
    assert "bozuk toml" in caplog.text


def test_ui_reports_missing_file_with_info_status_label(caplog):
    app = FakeApp(status=file_ops.AUTO_LOAD_NO_FILE)

    with caplog.at_level(logging.INFO):
        app.auto_load_last_file()

    last = app.file_status_label.configs[-1]
    assert last["text"] == AUTO_LOAD_NO_FILE_MESSAGE
    assert last["fg"] == "#7f8c8d"
    assert "bulunamadı" in caplog.text


def test_ui_reports_unknown_failure_instead_of_silent_false(caplog):
    app = FakeApp(status=None)

    with caplog.at_level(logging.WARNING):
        app.auto_load_last_file()

    last = app.file_status_label.configs[-1]
    assert last["text"] == AUTO_LOAD_UNKNOWN_FAILURE_MESSAGE
    assert last["fg"] == "#e67e22"
    assert "yüklenemedi" in caplog.text
