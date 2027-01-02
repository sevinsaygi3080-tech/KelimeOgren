"""Kelime Öğren - Tkinter arayüzü ve ana uygulama."""

import threading
import tkinter as tk
from tkinter import messagebox

from .advanced_features import AdvancedFeaturesWindow, build_paragraph_context_ui
from .boot_sequence import PHASE_INIT, PHASE_RUN, run_boot_sequence
from .common import logger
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
        self.entries = []
        self.last_file_path = None
        self._offline_translator = None
        self._offline_translation_window = None
        self._offline_translator_lock = threading.Lock()
        # Açılış adımları tek bir sırada: ayarlar, veri, istatistik, yedek, arayüz.
        run_boot_sequence(self, PHASE_INIT)


    def on_closing(self):
        """Uygulama kapanırken"""
        if hasattr(self, 'backup_timer') and self.backup_timer:
            try:
                self.root.after_cancel(self.backup_timer)
            except tk.TclError:
                pass  # ignore intentionally
            self.backup_timer = None
        try:
            self.auto_backup(reschedule=False)
        except Exception as e:
            logger.error(f"Otomatik yedekleme hatası (shutdown): {e}")
        try:
            self._write_session_file()
        except Exception as e:
            logger.error(f"Oturum anlık görüntüsü yazılamadı (shutdown): {e}")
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
        # Çalışma anı adımları: sağlık kontrolü, sonra otomatik dosya yükleme.
        run_boot_sequence(self, PHASE_RUN)
        self.root.mainloop()

