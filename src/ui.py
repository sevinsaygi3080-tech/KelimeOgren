"""Kelime Öğren - Tkinter arayüzü ve ana uygulama."""

import os
import threading
import tkinter as tk
from tkinter import messagebox

from .advanced_features import AdvancedFeaturesWindow, build_paragraph_context_ui
from .backup_manager import BackupManager
from .common import logger
from .data_loader import WordDataLoader
from .explanation_viewer import WordExplanationViewer
from .learning_stats import LearningStats
from .logic import build_personalization_report, first_entry_text
from .tts import TTSManager
from .ui_analysis import UiAnalysisMixin
from .ui_backup import UiBackupMixin
from .ui_dev import UiDevMixin
from .ui_file_loading import UiFileLoadingMixin
from .ui_layout import UiLayoutMixin
from .ui_learning import UiLearningMixin
from .ui_maintenance import UiMaintenanceMixin
from .ui_offline import UiOfflineMixin
from .ui_provider_settings import UiProviderSettingsMixin
from .ui_updates import UiUpdatesMixin

__all__ = [
    "AdvancedFeaturesWindow",
    "MainApp",
    "build_paragraph_context_ui",
]


class MainApp(
    UiBackupMixin,
    UiMaintenanceMixin,
    UiProviderSettingsMixin,
    UiUpdatesMixin,
    UiOfflineMixin,
    UiFileLoadingMixin,
    UiLayoutMixin,
    UiLearningMixin,
    UiAnalysisMixin,
    UiDevMixin,
):
    def __init__(self):
        self.root = tk.Tk()

        # Tkinter callback istisnaları varsayılan olarak sadece stderr'e yazılır.
        # Bunları da app.log'a kaydet ki pencerede görünen hatalar log'da bulunabilsin.
        def _tk_callback_exception(exc_type, exc_value, exc_tb):
            logger.error(
                "Tkinter callback istisnası: %s",
                exc_value,
                exc_info=(exc_type, exc_value, exc_tb),
            )

        self.root.report_callback_exception = _tk_callback_exception

        self.root.title("Kelime Öğrenme Uygulaması")
        # Açılışta kayıtlı pencere/tema ayarlarını uygula.
        self.ui_settings = self.load_ui_settings()
        if "dark_mode" not in self.ui_settings:
            try:
                with open(os.path.join(os.path.expanduser("~"), ".kelimeogren_theme"), encoding="utf-8") as f:
                    self.ui_settings["dark_mode"] = f.read().strip() == "dark"
            except OSError:
                pass
        self.dark_mode = bool(self.ui_settings.get("dark_mode", False))
        saved_state = self.ui_settings.get("window_state")
        saved_geometry = self.ui_settings.get("window_geometry")
        try:
            if saved_state == "zoomed":
                self.root.state("zoomed")
            elif saved_geometry:
                self.root.geometry(saved_geometry)
            else:
                self.root.state("zoomed")
        except tk.TclError:
            sw = self.root.winfo_screenwidth()
            sh = self.root.winfo_screenheight()
            self.root.geometry(f"{sw}x{sh}+0+0")
        self.root.configure(bg="#1e1e1e" if self.dark_mode else "#e8f4fd")
        self.data_loader = WordDataLoader()
        self.entries = []
        self._offline_translator = None
        self._offline_translation_window = None
        self._offline_translator_lock = threading.Lock()
        self.explanation_viewer = WordExplanationViewer(self.root, data_loader=self.data_loader)
        self.explanation_viewer.set_ai_assistant(self.data_loader.ai_assistant)
        self.last_file_path = self.load_last_file_path()
        # ✅ YENİ: Öğrenme İstatistikleri
        # STATS-FIX: Dosya bazlı istatistik takibi - son dosya varsa kullan
        self.learning_stats = LearningStats(current_toml_file=None)  # Başlangıçta None, set_current_toml_file ile ayarla
        self.root.learning_stats = self.learning_stats  # Assign to root for cross-session access
        self.backup_manager = BackupManager()
        # STATS-FIX: Başlangıçta doğru istatistik dosyasını yükle
        if self.last_file_path:
            self.learning_stats.set_current_toml_file(self.last_file_path)
        self.create_main_interface()
        self.show_onboarding_if_needed()  # ✅ İlk çalıştırma rehberi
        self.setup_keyboard_shortcuts()  # ✅ YENİ: Kısayol tuşları
        self.setup_auto_backup()  # ✅ YENİ: Otomatik yedekleme


    def on_closing(self):
        """Uygulama kapanırken"""
        if hasattr(self, 'backup_timer') and self.backup_timer:
            try:
                self.root.after_cancel(self.backup_timer)
            except tk.TclError:
                pass
            self.backup_timer = None
        try:
            self.auto_backup(reschedule=False)
        except Exception as e:
            logger.error(f"Otomatik yedekleme hatası (shutdown): {e}")
        try:
            self.save_ui_settings()
        except Exception as e:
            logger.error(f"UI ayarları kaydedilemedi (shutdown): {e}")
        self.root.destroy()


    def show_personalization(self):
        """Mevcut öğrenme istatistiklerinden kelime başarı oranlarıyla sıralama gösterir."""
        if not self.entries:
            messagebox.showwarning("Uyarı", "Önce bir dosya yükleyin.")
            return
        stats = getattr(getattr(self, "learning_stats", None), "stats", None) or {}
        report = build_personalization_report(self.entries, stats)
        messagebox.showinfo("ML Kişiselleştirme", report)


    def speak_first_entry(self):
        """İlk yüklenen kelimenin anlamını sistem TTS ile okur."""
        if not self.entries:
            messagebox.showwarning("Uyarı", "Önce bir dosya yükleyin.")
            return
        text = first_entry_text(self.entries)
        if not text:
            return
        tts = TTSManager()
        if not tts.speak(text):
            messagebox.showwarning(
                "Uyarı",
                "Sesli okuma için sistem TTS komutu bulunamadı (espeak veya say gerekir).",
            )


    def run(self):
        try:
            from .update_checker import rollback_did_occur, startup_health_check

            startup_health_check()
            if rollback_did_occur():
                try:
                    messagebox.showinfo(
                        "Güncelleme",
                        "Güncelleme başarısız oldu; önceki sürüme dönüldü.",
                    )
                except Exception:  # nosec B110
                    pass
        except Exception as exc:
            logger.error("Başlatma anı sağlık kontrolü hatası: %s", exc)
        self.root.mainloop()

