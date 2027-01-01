from src.data_loader_file_ops import FileOpsMixin


class FakeLoader(FileOpsMixin):
    def __init__(self):
        self.entries = []
        self.saved = []

    def save_recent_file(self, filepath):
        self.saved.append(filepath)

    def parse_kelimeler_toml_native(self, filepath):
        return []

    def parse_toml_content_universal(self, content):
        return []


def _make_loader(monkeypatch, tmp_path):
    monkeypatch.setattr(
        "src.data_loader_file_ops.ui_backup.data_path",
        lambda filename: str(tmp_path / filename),
    )
    monkeypatch.setattr("src.data_loader_file_ops.time.sleep", lambda _seconds: None)
    return FakeLoader()


def test_auto_load_retries_when_file_locked(monkeypatch, tmp_path):
    loader = _make_loader(monkeypatch, tmp_path)
    (tmp_path / "kelimeler.toml").write_text("dummy", encoding="utf-8")

    calls = {"count": 0}
    sleeps = []

    def flaky_parse(_filepath):
        calls["count"] += 1
        if calls["count"] < 3:
            raise PermissionError("locked")
        loader.entries = ["ok"]
        return ["ok"]

    monkeypatch.setattr(loader, "parse_kelimeler_toml_native", flaky_parse)
    monkeypatch.setattr(
        "src.data_loader_file_ops.time.sleep", lambda seconds: sleeps.append(seconds)
    )

    result = loader.load_file_automatically()

    assert result is True
    assert calls["count"] == 3
    assert sleeps == [loader.AUTO_LOAD_LOCK_RETRY_DELAY, loader.AUTO_LOAD_LOCK_RETRY_DELAY]


def test_auto_load_does_not_retry_non_lock_error(monkeypatch, tmp_path):
    loader = _make_loader(monkeypatch, tmp_path)
    (tmp_path / "kelimeler.toml").write_text("dummy", encoding="utf-8")

    calls = {"count": 0}
    sleeps = []

    def missing(_filepath):
        calls["count"] += 1
        raise FileNotFoundError("yok")

    monkeypatch.setattr(loader, "parse_kelimeler_toml_native", missing)
    monkeypatch.setattr(
        "src.data_loader_file_ops.time.sleep", lambda seconds: sleeps.append(seconds)
    )

    result = loader.load_file_automatically()

    assert result is False
    assert calls["count"] == 1
    assert sleeps == []
    assert loader.auto_load_status == "read_error"
    assert loader.auto_load_error == "yok"


def test_last_file_load_retries_when_locked(monkeypatch, tmp_path):
    class SyncThread:
        def __init__(self, target, daemon=None):
            self.target = target

        def start(self):
            self.target()

    loader = FakeLoader()
    loader._is_valid_kelime_toml_format = lambda _path: True
    path = tmp_path / "last.toml"
    path.write_text("dummy", encoding="utf-8")
    calls = {"count": 0}
    sleeps = []

    def flaky_parse(_filepath):
        calls["count"] += 1
        if calls["count"] < 3:
            raise PermissionError("locked")
        return ["ok"]

    monkeypatch.setattr(loader, "parse_kelimeler_toml_native", flaky_parse)
    monkeypatch.setattr("src.data_loader_file_ops.threading.Thread", SyncThread)
    monkeypatch.setattr(
        "src.data_loader_file_ops.time.sleep", lambda seconds: sleeps.append(seconds)
    )

    loader.load_from_toml_file(str(path))

    assert calls["count"] == 3
    assert sleeps == [loader.AUTO_LOAD_LOCK_RETRY_DELAY, loader.AUTO_LOAD_LOCK_RETRY_DELAY]
    assert loader.entries == ["ok"]


def test_auto_load_normal_load_has_no_retry_delay(monkeypatch, tmp_path):
    loader = _make_loader(monkeypatch, tmp_path)
    (tmp_path / "kelimeler.toml").write_text("dummy", encoding="utf-8")

    calls = {"count": 0}
    sleeps = []

    def ok_parse(_filepath):
        calls["count"] += 1
        loader.entries = ["ok"]
        return ["ok"]

    monkeypatch.setattr(loader, "parse_kelimeler_toml_native", ok_parse)
    monkeypatch.setattr(
        "src.data_loader_file_ops.time.sleep", lambda seconds: sleeps.append(seconds)
    )

    result = loader.load_file_automatically()

    assert result is True
    assert calls["count"] == 1
    assert sleeps == []
