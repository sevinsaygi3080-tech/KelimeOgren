"""Kelime Öğren - dosya yükleme işlemleri (mixin)."""

import os
from tkinter import filedialog, messagebox

from .common import data_path, logger


class UiFileLoadingMixin:
    def load_file(self):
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
        if not self._is_valid_kelime_toml_format(file_path):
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
        self.entries = entries
        self.last_file_path = file_path
        self.save_recent_file(file_path)
        self.on_file_loaded_success()

    def load_specific_file(self, file_path: str) -> None:
        """Belirtilen dosya yolundan kelime dosyasını yükler"""
        if file_path and os.path.exists(file_path):
            def on_file_loaded(success):
                if success:
                    # WordDataLoader'dan MainApp'e veri aktar
                    self.entries = self.data_loader.entries
                    self.last_file_path = file_path
                    self.on_file_loaded_success()
            
            self.data_loader.load_from_toml_file(file_path, parent_window=self.root, on_complete=on_file_loaded)

    def on_file_loaded_success(self):
        file_name = os.path.basename(self.last_file_path) if self.last_file_path else "Bilinmeyen dosya"
        self.file_status_label.config(
            text=f"✅ {len(self.entries)} kelime yüklendi: {file_name}",
            fg="#27ae60"
        )
        if hasattr(self, "tools_menu"):
            self.tools_menu.entryconfig("Yerel Sözlük Oluştur", state="normal")
            self.tools_menu.entryconfig("AI Özellikleri", state="normal")
        if hasattr(self, "study_button"):
            self.study_button.config(state="normal")
        # STATS-FIX: Dosya bazlı istatistik takibi - yeni dosya için istatistik dosyasını güncelle
        self.learning_stats.set_current_toml_file(self.last_file_path)
        messagebox.showinfo("Başarılı", f"{len(self.entries)} kelime başarıyla yüklendi!")


    def auto_load_last_file(self):
        if self.last_file_path and os.path.exists(self.last_file_path):
            self.load_specific_file(self.last_file_path)
        else:
            # Son dosya yoksa otomatik olarak kelimeler.toml yüklemeyi dene
            logger.info("Son dosya bulunamadı, otomatik yükleniyor...")
            if self.data_loader.load_file_automatically():
                self.entries = self.data_loader.entries
                # Otomatik yüklenen dosyayı last_file_path olarak kaydet
                filepath = data_path("kelimeler.toml")
                self.last_file_path = filepath
                self.save_last_file_path(filepath)
                # STATS-FIX: Dosya bazlı istatistik takibi - otomatik yüklenen dosya için stats güncelle
                self.learning_stats.set_current_toml_file(filepath)
                self.on_file_loaded_success()
                logger.info(f"✅ Otomatik yükleme: {len(self.entries)} kelime")
            else:
                logger.info("ℹ️ Otomatik yüklemek için dosya bulunamadı")


    def _is_valid_kelime_toml_format(self, file_path: str) -> bool:
        """
        Dosya kelimeler.toml formatında mı kontrol et.

        kelimeler.toml formatı:
        - [s_...] section başlığı
        - original_sentence alanı
        - [meta] section opsiyonel (ilk section olabilir)
        """
        try:
            # WordDataLoader'ın _load_toml_safe metodunu kullan
            data = self.data_loader._load_toml_safe(file_path)
            if data is None:
                return False

            # Boş dosya geçersiz
            if not data:
                return False

            # İlk section başlığını kontrol et
            first_key = list(data.keys())[0]

            # Eğer ilk section [meta] ise, ikinci section'ı kontrol et
            if first_key == 'meta':
                if len(data) < 2:
                    return False
                # İkinci section'ı al
                second_key = list(data.keys())[1]
                check_key = second_key
            else:
                check_key = first_key

            # kelimeler.toml formatı: [s_...] ile başlar
            if check_key.startswith('s_'):
                # original_sentence alanı var mı kontrol et
                if 'original_sentence' in data[check_key]:
                    return True
            elif check_key.startswith('KELIME_'):
                # AI açıklama formatını reddet
                return False

            # Diğer formatları reddet
            return False

        except Exception as e:
            logger.warning(f"Dosya format kontrol hatası: {e}")
            return False

