from src.data_loader_file_ops import AutoLoadOutcome, FileOpsMixin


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


def test_decide_auto_load_outcome_does_not_mutate_loader(monkeypatch, tmp_path):
    import src.data_loader_file_ops as file_ops

    monkeypatch.setattr(
        "src.data_loader_file_ops.ui_backup.data_path",
        lambda filename: str(tmp_path / filename),
    )
    monkeypatch.setattr(file_ops.time, "sleep", lambda _seconds: None)

    loader = FakeLoader()
    (tmp_path / "kelimeler.toml").write_text("", encoding="utf-8")

    before_entries = list(loader.entries)
    before_saved = list(loader.saved)

    outcome = loader._decide_auto_load_outcome(str(tmp_path / "kelimeler.toml"))

    assert isinstance(outcome, AutoLoadOutcome)
    assert outcome.status == file_ops.AUTO_LOAD_EMPTY
    assert outcome.entries == []
    assert outcome.error is None
    assert not outcome.ok
    # Karar katmanı yan etki üretmez
    assert loader.entries == before_entries
    assert loader.saved == before_saved


def test_decide_auto_load_outcome_keeps_reason_code_separate(monkeypatch, tmp_path):
    import src.data_loader_file_ops as file_ops

    monkeypatch.setattr(
        "src.data_loader_file_ops.ui_backup.data_path",
        lambda filename: str(tmp_path / filename),
    )
    monkeypatch.setattr(file_ops.time, "sleep", lambda _seconds: None)

    loader = FakeLoader()
    path = tmp_path / "kelimeler.toml"
    path.write_text("x", encoding="utf-8")

    def bad_parse(_filepath):
        raise ValueError("bozuk")

    loader.parse_kelimeler_toml_native = bad_parse
    outcome = loader._decide_auto_load_outcome(str(path))

    assert outcome.status == file_ops.AUTO_LOAD_PARSE_ERROR
    assert outcome.reason_code == file_ops.REASON_INVALID_VALUE
    assert outcome.error == "bozuk"


def test_classify_empty_toml_content_uses_fixed_order():
    import src.data_loader_file_ops as file_ops

    loader = FakeLoader()

    bad = loader._classify_empty_toml_content("not = [toml")
    assert bad.status == file_ops.AUTO_LOAD_PARSE_ERROR
    assert bad.reason_code == file_ops.REASON_TOML_PARSE_ERROR
    assert bad.error

    empty = loader._classify_empty_toml_content("[meta]\nname='x'\n")
    assert empty.status == file_ops.AUTO_LOAD_EMPTY
    assert empty.reason_code == file_ops.REASON_EMPTY_OR_NO_VALID_WORDS
    assert empty.error is None


def test_file_changed_decision_unknown_when_hash_unreadable(monkeypatch, tmp_path):
    import src.data_loader_file_ops as file_ops

    loader = FakeLoader()
    path = tmp_path / "kelimeler.toml"
    path.write_text("x", encoding="utf-8")
    loader.last_file_path = str(path)
    loader.last_file_hash = "abc"
    loader.last_modification_time = path.stat().st_mtime

    monkeypatch.setattr(loader, "get_file_hash", lambda _p: None)

    decision = loader._file_changed_decision(str(path))

    assert decision == file_ops.DECISION_UNKNOWN
    assert loader.should_reload_file(str(path)) is True


def test_kelime_toml_format_decision_unknown_when_file_cannot_be_read(monkeypatch, tmp_path):
    import src.data_loader_file_ops as file_ops
    from src.toml_loading import TomlLoadingMixin

    class L(TomlLoadingMixin):
        pass

    loader = L()
    missing = tmp_path / "missing.toml"

    assert loader._kelime_toml_format_decision(str(missing)) == file_ops.DECISION_UNKNOWN
    assert loader._is_valid_kelime_toml_format(str(missing)) is False


def test_auto_load_outcome_ok_when_entries_present(monkeypatch, tmp_path):
    import src.data_loader_file_ops as file_ops

    monkeypatch.setattr(
        "src.data_loader_file_ops.ui_backup.data_path",
        lambda filename: str(tmp_path / filename),
    )
    monkeypatch.setattr(file_ops.time, "sleep", lambda _seconds: None)

    loader = FakeLoader()
    (tmp_path / "kelimeler.toml").write_text("x", encoding="utf-8")

    def ok_parse(_filepath):
        return ["a", "b"]

    loader.parse_kelimeler_toml_native = ok_parse

    outcome = loader._decide_auto_load_outcome(str(tmp_path / "kelimeler.toml"))

    assert outcome.ok
    assert outcome.status is None
    assert outcome.entries == ["a", "b"]
    assert outcome.error is None
