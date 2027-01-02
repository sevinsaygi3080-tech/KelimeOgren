"""Kelime Öğren - açılış (boot) sırası.

Tüm başlangıç adımları burada tek bir yerde ve sabit bir sırada tanımlanır:
ayarlar, veri hazırlığı, istatistikler, yedekleme, arayüz ve otomatik yükleme.
Her adım ayrı bir fonksiyondur. Testler adımları sahte bir uygulama nesnesiyle
çalıştırabilir ve yan etkileri izole edebilir.
"""

import time
import tkinter as tk
from collections.abc import Callable
from dataclasses import dataclass
from tkinter import messagebox

from .backup_manager import BackupManager
from .common import logger
from .feature_flags import is_feature_enabled
from .data_loader import WordDataLoader
from .explanation_viewer import WordExplanationViewer
from .learning_stats import LearningStats

PHASE_INIT = "init"
PHASE_RUN = "run"


@dataclass(frozen=True)
class BootStep:
    name: str
    phase: str
    action: Callable


class BootSequence:
    """Adımları tanımlı sırayla çalıştırır.

    Bir adım hata verirse hata kaydedilir ve sonraki adım yine çalışır.
    Böylece tek bir adımın yan etkisi tüm açılışı durdurmaz.
    """

    def __init__(self, app, steps):
        self.app = app
        self.steps = steps
        self.completed = []
        self.failed = {}
        self.durations = {}

    def run(self):
        for step in self.steps:
            started = time.monotonic()
            try:
                step.action(self.app)
            except Exception as exc:
                self.failed[step.name] = exc
                logger.error("Başlangıç adımı başarısız (%s): %s", step.name, exc)
            else:
                self.completed.append(step.name)
            finally:
                self.durations[step.name] = time.monotonic() - started
                logger.debug("Başlangıç adımı %s: %.3fs", step.name, self.durations[step.name])
        return self


def _load_settings(app):
    settings = app.load_ui_settings()
    app.dark_mode = bool(settings.get("dark_mode", False))
    saved_state = settings.get("window_state")
    saved_geometry = settings.get("window_geometry")
    try:
        if saved_state == "zoomed":
            app.root.state("zoomed")
        elif saved_geometry:
            app.root.geometry(saved_geometry)
        else:
            app.root.state("zoomed")
    except tk.TclError:
        sw = app.root.winfo_screenwidth()
        sh = app.root.winfo_screenheight()
        app.root.geometry(f"{sw}x{sh}+0+0")


def _prepare_data(app):
    app.data_loader = WordDataLoader()
    app.explanation_viewer = WordExplanationViewer(app.root, data_loader=app.data_loader)
    app.explanation_viewer.set_ai_assistant(app.data_loader.ai_assistant)
    app.last_file_path = app.load_last_file_path()


def _setup_stats(app):
    app.learning_stats = LearningStats(current_toml_file=None)
    app.root.learning_stats = app.learning_stats
    if app.last_file_path:
        app.learning_stats.set_current_toml_file(app.last_file_path)


def _setup_backup(app):
    app.backup_manager = BackupManager()
    if is_feature_enabled("auto_backup"):
        app.setup_auto_backup()


def _build_ui(app):
    app.create_main_interface()
    app.apply_theme()
    if is_feature_enabled("onboarding"):
        app.show_onboarding_if_needed()
    app.setup_keyboard_shortcuts()


def _check_startup_health(app):
    if not is_feature_enabled("startup_health"):
        return
    from .update_checker import rollback_did_occur, startup_health_check

    startup_health_check()
    if rollback_did_occur():
        messagebox.showinfo(
            "Güncelleme",
            "Güncelleme başarısız oldu; önceki sürüme dönüldü.",
        )


def _schedule_auto_load(app):
    if not is_feature_enabled("auto_load"):
        return
    app.schedule_startup_load()


_BOOT_STEPS = (
    BootStep("load_settings", PHASE_INIT, _load_settings),
    BootStep("prepare_data", PHASE_INIT, _prepare_data),
    BootStep("setup_stats", PHASE_INIT, _setup_stats),
    BootStep("setup_backup", PHASE_INIT, _setup_backup),
    BootStep("build_ui", PHASE_INIT, _build_ui),
    BootStep("check_startup_health", PHASE_RUN, _check_startup_health),
    BootStep("schedule_auto_load", PHASE_RUN, _schedule_auto_load),
)


def build_boot_sequence(app, phase: str) -> BootSequence:
    """Belirtilen aşamanın adımlarını sabit sırayla döndürür."""
    return BootSequence(app, [step for step in _BOOT_STEPS if step.phase == phase])


def run_boot_sequence(app, phase: str) -> BootSequence:
    """Belirtilen başlangıç aşamasını çalıştırır ve sonucu döndürür."""
    return build_boot_sequence(app, phase).run()
