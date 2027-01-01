import tomllib

from src.data_loader_file_ops import FileOpsMixin
from src.ui_file_loading import UiFileLoadingMixin


class FakeRoot:
    def __init__(self):
        self.after_calls = []
        self.cancelled = []
        self._next_id = 1

    def after(self, delay, callback):
        after_id = self._next_id
        self._next_id += 1
        self.after_calls.append((after_id, delay, callback))
        return after_id

    def after_cancel(self, after_id):
        self.cancelled.append(after_id)


class FakeDataLoader:
    def __init__(self):
        self.pending = {}
        self.entries = []
        self.auto_load_result = False

    def _load_toml_safe(self, path):
        try:
            with open(path, "rb") as f:
                return tomllib.load(f)
        except Exception:
            return None

    def load_from_toml_file(self, file_path, parent_window=None, on_complete=None):
        self.pending[file_path] = on_complete
        return True

    def load_file_automatically(self):
        if self.auto_load_result:
            self.entries = ["auto"]
        return self.auto_load_result


class FakeApp(UiFileLoadingMixin):
    def __init__(self):
        self.root = FakeRoot()
        self.data_loader = FakeDataLoader()
        self.entries = []
        self.last_file_path = None
        self.loaded = []
        self.saved_last_paths = []

    def on_file_loaded_success(self, show_success_message=True):
        self.loaded.append(self.last_file_path)

    def save_last_file_path(self, file_path):
        self.saved_last_paths.append(file_path)


def test_user_load_cancels_pending_startup_auto_load(tmp_path):
    app = FakeApp()
    path = tmp_path / "other.toml"
    path.write_text("", encoding="utf-8")

    app.schedule_startup_load()
    assert len(app.root.after_calls) == 1
    after_id, delay, _ = app.root.after_calls[0]
    assert delay == 0

    app.load_specific_file(str(path), show_success_message=False)

    assert after_id in app.root.cancelled


def test_late_load_completion_does_not_override_newer_load(tmp_path):
    app = FakeApp()
    first = tmp_path / "first.toml"
    second = tmp_path / "second.toml"
    first.write_text("", encoding="utf-8")
    second.write_text("", encoding="utf-8")

    app.load_specific_file(str(first), show_success_message=False)
    first_callback = app.data_loader.pending[str(first)]
    app.load_specific_file(str(second), show_success_message=False)
    second_callback = app.data_loader.pending[str(second)]

    app.data_loader.entries = ["first"]
    first_callback(True)
    app.data_loader.entries = ["second"]
    second_callback(True)

    assert app.last_file_path == str(second)
    assert app.entries == ["second"]
    assert app.loaded == [str(second)]


def test_startup_load_prefers_last_file(tmp_path):
    app = FakeApp()
    last = tmp_path / "last.toml"
    last.write_text('[s_abc]\noriginal_sentence = "Hello world"\n', encoding="utf-8")
    app.last_file_path = str(last)
    app.data_loader.auto_load_result = True

    app.schedule_startup_load()
    _, _, run_startup = app.root.after_calls[0]
    run_startup()

    assert str(last) in app.data_loader.pending
    assert app.entries == []


def test_startup_load_retries_when_auto_load_file_locked(tmp_path, monkeypatch):
    class LockedFirstLoader(FileOpsMixin):
        def __init__(self, fail_attempts):
            self.entries = []
            self.calls = 0
            self.fail_attempts = fail_attempts

        def parse_kelimeler_toml_native(self, _filepath):
            self.calls += 1
            if self.calls <= self.fail_attempts:
                raise PermissionError("locked")
            return ["auto"]

        def save_recent_file(self, _filepath):
            pass

    app = FakeApp()
    loader = LockedFirstLoader(fail_attempts=2)
    app.data_loader = loader
    (tmp_path / "kelimeler.toml").write_text("dummy", encoding="utf-8")
    monkeypatch.setattr(
        "src.ui_file_loading.ui_backup.data_path",
        lambda filename: str(tmp_path / filename),
    )
    monkeypatch.setattr("src.data_loader_file_ops.time.sleep", lambda _seconds: None)

    app.schedule_startup_load()
    _, _, run_startup = app.root.after_calls[0]
    run_startup()

    assert loader.calls == 3
    assert app.entries == ["auto"]
    assert app.last_file_path == str(tmp_path / "kelimeler.toml")


def test_startup_load_falls_back_to_auto_load(tmp_path, monkeypatch):
    app = FakeApp()
    monkeypatch.setattr(
        "src.ui_file_loading.ui_backup.data_path",
        lambda filename: str(tmp_path / filename),
    )
    app.data_loader.auto_load_result = True

    app.schedule_startup_load()
    _, _, run_startup = app.root.after_calls[0]
    run_startup()

    assert app.entries == ["auto"]
    assert app.last_file_path == str(tmp_path / "kelimeler.toml")
    assert app.saved_last_paths == [str(tmp_path / "kelimeler.toml")]
