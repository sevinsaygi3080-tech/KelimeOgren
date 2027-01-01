"""Kelime Öğren - dosya yükleme işlemleri (mixin)."""

import os
import tkinter as tk
from tkinter import filedialog, messagebox

from .common import logger
from . import ui_backup
from .data_loader_file_ops import (
    AUTO_LOAD_EMPTY,
    AUTO_LOAD_NO_FILE,
    AUTO_LOAD_PARSE_ERROR,
    AUTO_LOAD_READ_ERROR,
    DECISION_NO,
    DECISION_UNKNOWN,
    DECISION_YES,
)

AUTO_LOAD_NO_FILE_MESSAGE = "ℹ️ Otomatik yüklenecek kelimeler.toml bulunamadı"
AUTO_LOAD_UNKNOWN_FAILURE_MESSAGE = "⚠️ Otomatik yükleme başarısız: kelimeler.toml yüklenemedi"
AUTO_LOAD_FAILURE_MESSAGES = {
    AUTO_LOAD_READ_ERROR: "⚠️ Otomatik yükleme başarısız: kelimeler.toml kilitli veya okunamıyor",
    AUTO_LOAD_PARSE_ERROR: "⚠️ Otomatik yükleme başarısız: kelimeler.toml okunamadı",
    AUTO_LOAD_EMPTY: "⚠️ Otomatik yükleme başarısız: kelimeler.toml boş veya geçerli kelime yok",
}


class UiFileLoadingMixin:
    def _kelime_format_decision(self, file_path: str) -> str:
        decision_fn = getattr(self.data_loader, "_kelime_toml_format_decision", None)
        if callable(decision_fn):
            return decision_fn(file_path)
        return DECISION_YES if self.data_loader._is_valid_kelime_toml_format(file_path) else DECISION_NO

    def load_file(self):
        self._cancel_startup_load()
        file_path = filedialog.askopenfilename(
            title="Kelime dosyasını seçin",
            filetypes=[("TOML files", "*.toml"), ("Anki CSV", "*.csv"), ("Quizlet TXT", "*.txt")]
        )
        if not file_path:
            return
        lower = file_path.lower()
        if lower.endswith(".csv"):
            self.load_anki_csv_file(file_path)
            return
        if lower.endswith(".txt"):
            self.load_quizlet_txt_file(file_path)
            return
        format_decision = self._kelime_format_decision(file_path)
        if format_decision != DECISION_YES:
            if format_decision == DECISION_UNKNOWN:
                messagebox.showerror(
                    "Hata",
                    "Dosya formatı belirlenemedi. Dosya okunamadı veya bozuk olabilir.\n\n"
                    "Lütfen dosyayı kontrol edin."
                )
            else:
                messagebox.showerror(
                    "Hata",
                    "Seçilen dosya kelimeler.toml formatında değil.\n\n"
                    "Lütfen sadece kelimeler.toml formatındaki dosyaları seçin."
                )
            return
        self.load_specific_file(file_path)

    def load_anki_csv_file(self, file_path):
        """Anki CSV dosyasını kelime listesine yükler."""
        try:
            entries = self.data_loader.load_entries_from_anki_csv(file_path)
        except (OSError, ValueError) as e:
            messagebox.showerror("Hata", f"Anki CSV dosyasından kelime yüklenemedi:\n{e}")
            return
        if not entries:
            messagebox.showwarning("Uyarı", "Anki CSV dosyasında geçerli kelime bulunamadı.")
            return
        self._start_user_load()
        self.entries = entries
        self.last_file_path = file_path
        self.save_recent_file(file_path)
        self.on_file_loaded_success()

    def load_quizlet_txt_file(self, file_path):
        """Quizlet TXT dosyasını kelime listesine yükler."""
        try:
            entries = self.data_loader.load_entries_from_quizlet_txt(file_path)
        except (OSError, ValueError) as e:
            messagebox.showerror("Hata", f"Quizlet TXT dosyasından kelime yüklenemedi:\n{e}")
            return
        if not entries:
            messagebox.showwarning("Uyarı", "Quizlet TXT dosyasında geçerli kelime bulunamadı.")
            return
        self._start_user_load()
        self.entries = entries
        self.last_file_path = file_path
        self.save_recent_file(file_path)
        self.on_file_loaded_success()

    def load_specific_file(self, file_path: str, show_success_message: bool = True) -> None:
        """Belirtilen dosya yolundan kelime dosyasını yükler"""
        if not (file_path and os.path.exists(file_path)):
            return
        generation = self._start_user_load()

        def on_file_loaded(success):
            if generation != getattr(self, "_load_generation", 0):
                return
            if success:
                # WordDataLoader'dan MainApp'e veri aktar
                self.entries = self.data_loader.entries
                self.last_file_path = file_path
                self.on_file_loaded_success(show_success_message=show_success_message)

        self.data_loader.load_from_toml_file(file_path, parent_window=self.root, on_complete=on_file_loaded)

    def _start_user_load(self) -> int:
        """Kullanıcı yüklemesi başlatır; bekleyen başlangıç yüklemesini iptal eder."""
        self._cancel_startup_load()
        self._load_generation = getattr(self, "_load_generation", 0) + 1
        return self._load_generation

    def _cancel_startup_load(self):
        """Bekleyen başlangıç otomatik yüklemesini iptal eder."""
        after_id = getattr(self, "_startup_load_after_id", None)
        if after_id is not None:
            try:
                self.root.after_cancel(after_id)
            except tk.TclError:
                pass  # ignore intentionally
            self._startup_load_after_id = None

    def schedule_startup_load(self):
        """Başlangıç yüklemesini olay döngüsü başladıktan sonra bir kez planlar."""
        self._startup_load_after_id = self.root.after(0, self._run_startup_load)

    def _run_startup_load(self):
        self._startup_load_after_id = None
        self.auto_load_last_file()

    def on_file_loaded_success(self, show_success_message: bool = True):
        file_name = os.path.basename(self.last_file_path) if self.last_file_path else "Bilinmeyen dosya"
        self.file_status_label.config(
            text=f"✅ {len(self.entries)} kelime yüklendi: {file_name}",
            fg="#27ae60"
        )
        if hasattr(self, "study_button"):
            try:
                self.study_button.focus_set()
            except tk.TclError:
                pass
        # STATS-FIX: Dosya bazlı istatistik takibi - yeni dosya için istatistik dosyasını güncelle
        self.learning_stats.set_current_toml_file(self.last_file_path)
        if show_success_message:
            messagebox.showinfo("Başarılı", f"{len(self.entries)} kelime başarıyla yüklendi!")


    def auto_load_last_file(self):
        self._cancel_startup_load()
        if self.last_file_path and os.path.exists(self.last_file_path):
            format_decision = self._kelime_format_decision(self.last_file_path)
            if format_decision == DECISION_YES:
                self.load_specific_file(self.last_file_path, show_success_message=False)
                return
            if format_decision == DECISION_UNKNOWN:
                logger.warning("Son dosya formatı belirlenemedi, otomatik yüklemeye geçiliyor: %s", self.last_file_path)
            else:
                logger.warning("Son dosya bozuk veya geçersiz, otomatik yüklemeye geçiliyor: %s", self.last_file_path)
        # Son dosya yoksa veya bozuksa otomatik olarak kelimeler.toml yüklemeyi dene
        logger.info("Son dosya bulunamadı, otomatik yükleniyor...")
        if self.data_loader.load_file_automatically():
            self._start_user_load()
            self.entries = self.data_loader.entries
            # Otomatik yüklenen dosyayı last_file_path olarak kaydet
            filepath = ui_backup.data_path("kelimeler.toml")
            self.last_file_path = filepath
            self.save_last_file_path(filepath)
            self.on_file_loaded_success(show_success_message=False)
            logger.info(f"✅ Otomatik yükleme: {len(self.entries)} kelime")
        else:
            self._report_auto_load_failure()

    def _report_auto_load_failure(self):
        """Otomatik yükleme başarısızlığını durum etiketi ve log ile bildirir."""
        status = getattr(self.data_loader, "auto_load_status", None)
        error = getattr(self.data_loader, "auto_load_error", None)
        reason_code = getattr(self.data_loader, "auto_load_reason_code", None)
        if status == AUTO_LOAD_NO_FILE:
            logger.info(AUTO_LOAD_NO_FILE_MESSAGE)
            text, color = AUTO_LOAD_NO_FILE_MESSAGE, "#7f8c8d"
        else:
            text = AUTO_LOAD_FAILURE_MESSAGES.get(status, AUTO_LOAD_UNKNOWN_FAILURE_MESSAGE)
            color = "#e67e22"
            details = f" (durum: {status or 'bilinmiyor'})"
            if reason_code:
                details += f", neden: {reason_code}"
            if error:
                details += f": {error}"
            logger.warning(f"{text}{details}")
        label = getattr(self, "file_status_label", None)
        if label is not None:
            label.config(text=text, fg=color)


