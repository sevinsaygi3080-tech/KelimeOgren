from src import boot_sequence as boot


class FakeRoot:
    def __init__(self):
        self.state_calls = []
        self.geometry_calls = []

    def state(self, value):
        self.state_calls.append(value)

    def geometry(self, value):
        self.geometry_calls.append(value)

    def winfo_screenwidth(self):
        return 1920

    def winfo_screenheight(self):
        return 1080


class FakeApp:
    def __init__(self):
        self.root = FakeRoot()
        self.calls = []
        self.last_file_path = None
        self.dark_mode = None

    def load_ui_settings(self):
        self.calls.append("load_settings")
        return {"dark_mode": True, "window_state": "zoomed"}

    def load_last_file_path(self):
        self.calls.append("load_last_file_path")
        return None

    def create_main_interface(self):
        self.calls.append("create_main_interface")

    def apply_theme(self):
        self.calls.append("apply_theme")

    def show_onboarding_if_needed(self):
        self.calls.append("show_onboarding_if_needed")

    def setup_keyboard_shortcuts(self):
        self.calls.append("setup_keyboard_shortcuts")

    def setup_auto_backup(self):
        self.calls.append("setup_auto_backup")

    def schedule_startup_load(self):
        self.calls.append("schedule_startup_load")


class FakeDataLoader:
    def __init__(self):
        self.ai_assistant = object()


class FakeExplanationViewer:
    def __init__(self, root, data_loader=None):
        self.ai_assistant = None

    def set_ai_assistant(self, assistant):
        self.ai_assistant = assistant


class FakeStats:
    def __init__(self, current_toml_file=None):
        self.current_toml_file = current_toml_file
        self.loaded_files = []

    def set_current_toml_file(self, path):
        self.loaded_files.append(path)


class FakeBackupManager:
    pass


def _patch_factories(monkeypatch):
    monkeypatch.setattr(boot, "WordDataLoader", FakeDataLoader)
    monkeypatch.setattr(boot, "WordExplanationViewer", FakeExplanationViewer)
    monkeypatch.setattr(boot, "LearningStats", FakeStats)
    monkeypatch.setattr(boot, "BackupManager", FakeBackupManager)


def test_boot_steps_have_fixed_order_and_phases():
    init_names = [step.name for step in boot.build_boot_sequence(object(), boot.PHASE_INIT).steps]
    run_names = [step.name for step in boot.build_boot_sequence(object(), boot.PHASE_RUN).steps]

    assert init_names == [
        "load_settings",
        "prepare_data",
        "setup_stats",
        "setup_backup",
        "build_ui",
    ]
    assert run_names == ["check_startup_health", "schedule_auto_load"]


def test_init_boot_runs_stats_before_ui(monkeypatch):
    _patch_factories(monkeypatch)
    app = FakeApp()

    sequence = boot.run_boot_sequence(app, boot.PHASE_INIT)

    assert sequence.failed == {}
    assert sequence.completed == [
        "load_settings",
        "prepare_data",
        "setup_stats",
        "setup_backup",
        "build_ui",
    ]
    assert app.dark_mode is True
    assert app.root.state_calls == ["zoomed"]
    assert isinstance(app.learning_stats, FakeStats)
    assert app.root.learning_stats is app.learning_stats
    assert isinstance(app.backup_manager, FakeBackupManager)
    assert app.calls == [
        "load_settings",
        "load_last_file_path",
        "setup_auto_backup",
        "create_main_interface",
        "apply_theme",
        "show_onboarding_if_needed",
        "setup_keyboard_shortcuts",
    ]


def test_init_boot_sets_stats_file_when_last_file_exists(monkeypatch, tmp_path):
    _patch_factories(monkeypatch)
    last = tmp_path / "last.toml"
    last.write_text("", encoding="utf-8")
    app = FakeApp()
    monkeypatch.setattr(app, "load_last_file_path", lambda: str(last))

    boot.run_boot_sequence(app, boot.PHASE_INIT)

    assert app.learning_stats.loaded_files == [str(last)]


def test_run_boot_checks_health_then_schedules_auto_load(monkeypatch):
    order = []
    monkeypatch.setattr(
        "src.update_checker.startup_health_check",
        lambda: order.append("health"),
    )
    monkeypatch.setattr(
        "src.update_checker.rollback_did_occur",
        lambda: False,
    )
    app = FakeApp()
    app.schedule_startup_load = lambda: order.append("auto_load")

    sequence = boot.run_boot_sequence(app, boot.PHASE_RUN)

    assert sequence.failed == {}
    assert order == ["health", "auto_load"]


def test_failed_step_is_recorded_and_next_step_still_runs():
    calls = []

    def fail(_app):
        calls.append("fail")
        raise RuntimeError("boom")

    def ok(_app):
        calls.append("ok")

    steps = [
        boot.BootStep("fail", boot.PHASE_INIT, fail),
        boot.BootStep("ok", boot.PHASE_INIT, ok),
    ]
    sequence = boot.BootSequence(object(), steps).run()

    assert calls == ["fail", "ok"]
    assert "fail" in sequence.failed
    assert sequence.completed == ["ok"]
