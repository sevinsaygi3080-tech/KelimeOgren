import os
import types
import tomllib

from src import boot_sequence as boot
from src import data_loader_file_ops as file_ops
from src.data_loader_file_ops import FileOpsMixin
from src.learning_stats import LearningStats
from src.toml_loading import TomlLoadingMixin
from src.ui_file_loading import UiFileLoadingMixin


class FakeLoader(FileOpsMixin):
    def __init__(self):
        self.entries = []

    def parse_kelimeler_toml_native(self, filepath):
        return []

    def parse_toml_content_universal(self, content):
        return []

    def save_recent_file(self, filepath):
        pass


class TomlReader(TomlLoadingMixin):
    pass


class FakeLabel:
    def __init__(self):
        self.configs = []

    def config(self, **kwargs):
        self.configs.append(kwargs)


class FakeStats:
    def __init__(self):
        self.files = []

    def set_current_toml_file(self, path):
        self.files.append(path)


class StartupDataLoader:
    def __init__(self, auto_entries):
        self.entries = []
        self.auto_entries = auto_entries
        self.loaded_files = []

    def _load_toml_safe(self, path):
        try:
            with open(path, "rb") as f:
                return tomllib.load(f)
        except Exception:
            return None

    def load_from_toml_file(self, file_path, parent_window=None, on_complete=None):
        self.loaded_files.append(file_path)
        return True

    def load_file_automatically(self):
        if not self.auto_entries:
            return False
        self.entries = list(self.auto_entries)
        return True


class StartupApp(UiFileLoadingMixin):
    def __init__(self, auto_entries):
        self.data_loader = StartupDataLoader(auto_entries)
        self.last_file_path = None
        self.entries = []
        self.saved_last_paths = []
        self.file_status_label = FakeLabel()
        self.learning_stats = FakeStats()

    def save_last_file_path(self, file_path):
        self.saved_last_paths.append(file_path)


def test_corrupt_auto_load_toml_reports_parse_error_and_is_not_reset(monkeypatch, tmp_path):
    monkeypatch.setattr(
        "src.data_loader_file_ops.ui_backup.data_path",
        lambda filename: str(tmp_path / filename),
    )
    corrupt = tmp_path / "kelimeler.toml"
    corrupt.write_text("bozuk = [", encoding="utf-8")
    loader = FakeLoader()

    result = loader.load_file_automatically()

    assert result is False
    assert loader.auto_load_status == file_ops.AUTO_LOAD_PARSE_ERROR
    assert loader.auto_load_error
    assert loader.entries == []
    assert corrupt.read_text(encoding="utf-8") == "bozuk = ["
    assert list(tmp_path.glob("*.bozuk_*")) == []


def test_load_toml_safe_keeps_corrupt_file_unchanged(tmp_path):
    corrupt = tmp_path / "kelimeler.toml"
    corrupt.write_text("bozuk = [", encoding="utf-8")

    result = TomlReader()._load_toml_safe(str(corrupt))

    assert result is None
    assert corrupt.read_text(encoding="utf-8") == "bozuk = ["
    assert list(tmp_path.glob("*.bozuk_*")) == []


def test_corrupt_last_file_falls_back_to_auto_load(monkeypatch, tmp_path):
    corrupt = tmp_path / "eski.toml"
    corrupt.write_text("bozuk = [", encoding="utf-8")
    monkeypatch.setattr(
        "src.ui_file_loading.ui_backup.data_path",
        lambda filename: str(tmp_path / filename),
    )
    app = StartupApp(auto_entries=["auto"])
    app.last_file_path = str(corrupt)

    app.auto_load_last_file()

    expected_path = str(tmp_path / "kelimeler.toml")
    assert app.entries == ["auto"]
    assert app.last_file_path == expected_path
    assert app.saved_last_paths == [expected_path]
    assert app.data_loader.loaded_files == []


def test_missing_stats_file_returns_empty_stats():
    stats = LearningStats(current_toml_file=None)

    assert stats.stats == {}
    assert not os.path.exists(stats.stats_file)


def test_missing_stats_file_is_created_for_last_toml(tmp_path):
    toml_file = tmp_path / "kelimeler.toml"
    toml_file.write_text('[meta]\ntitle = "x"\n', encoding="utf-8")
    stats = LearningStats(current_toml_file=None)

    stats.set_current_toml_file(str(toml_file))

    assert stats.stats == {}
    assert os.path.exists(stats.stats_file)


def test_corrupt_stats_file_returns_empty_stats():
    stats = LearningStats(current_toml_file=None)
    with open(stats.stats_file, "w", encoding="utf-8") as f:
        f.write("bozuk = [")

    assert stats.load_stats() == {}


def test_malformed_stats_words_are_ignored():
    stats = LearningStats(current_toml_file=None)
    with open(stats.stats_file, "w", encoding="utf-8") as f:
        f.write('[words]\nfoo = "bar"\nvalid = { correct = 1 }\n')

    assert stats.load_stats() == {"valid": {"correct": 1}}

    with open(stats.stats_file, "w", encoding="utf-8") as f:
        f.write('words = "bozuk"\n')

    assert stats.load_stats() == {}


def test_boot_stats_step_survives_corrupt_last_file(tmp_path):
    corrupt = tmp_path / "kelimeler.toml"
    corrupt.write_text("bozuk = [", encoding="utf-8")
    app = types.SimpleNamespace(
        last_file_path=str(corrupt),
        root=types.SimpleNamespace(),
    )

    boot._setup_stats(app)

    assert app.learning_stats.stats == {}
    assert app.root.learning_stats is app.learning_stats
