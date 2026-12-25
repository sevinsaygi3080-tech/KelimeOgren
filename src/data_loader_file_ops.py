"""Kelime Öğren - dosya yükleme, içe aktarma ve hash (mixin)."""

import csv
import hashlib
import os
import threading
import tkinter as tk
from tkinter import filedialog, messagebox

try:
    import tomllib as tomli
except ImportError:
    import tomli

from .models import WordEntry
from .common import (
    data_path,
    logger,
)


class FileOpsMixin:
    def get_file_hash(self, file_path) -> str:
        hasher = hashlib.blake2b(digest_size=32)
        try:
            with open(file_path, 'rb') as f:
                for chunk in iter(lambda: f.read(4096), b""):
                    hasher.update(chunk)
            return hasher.hexdigest()
        except (OSError, PermissionError, FileNotFoundError) as e:
            logger.warning(f"Dosya hash hesaplanamadı: {file_path} - {e}")
            return None

    def should_reload_file(self, file_path) -> bool:
        if not file_path or not os.path.isfile(file_path):
            return True
        if getattr(self, 'last_file_path', None) != file_path:
            return True
        current_hash = self.get_file_hash(file_path)
        if getattr(self, 'last_file_hash', None) != current_hash:
            return True
        current_mod_time = os.path.getmtime(file_path)
        if getattr(self, 'last_modification_time', None) != current_mod_time:
            return True
        return False

    def load_entries_from_anki_csv(self, file_path) -> list:
        """Anki CSV dosyasından (Front;Back;Example) WordEntry listesi üretir."""
        entries = []
        with open(file_path, newline="", encoding="utf-8") as f:
            reader = csv.reader(f, delimiter=";")
            header = next(reader, None)
            if not header or [h.strip().lower() for h in header[:3]] != ["front", "back", "example"]:
                raise ValueError("Anki CSV başlığı 'Front;Back;Example' olmalıdır")
            for row in reader:
                if len(row) < 2 or not row[0].strip():
                    continue
                example = row[2].strip() if len(row) > 2 else ""
                entries.append(WordEntry(english=row[0].strip(), turkish=row[1].strip(), sentence=example, language="İngilizce→Türkçe"))
        return entries

    def load_entries_from_quizlet_txt(self, file_path) -> list:
        """Quizlet TXT dosyasından (İngilizce ↔ Türkçe) WordEntry listesi üretir."""
        entries = []
        with open(file_path, encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line or line.startswith("#"):
                    continue
                parts = line.split("\t")
                if len(parts) < 2:
                    raise ValueError("Quizlet satırı İngilizce ve Türkçe olmalı (tab ile ayrılmalı)")
                english = parts[0].strip()
                turkish = parts[1].strip()
                if not english:
                    continue
                entries.append(WordEntry(english=english, turkish=turkish, sentence="", language="İngilizce→Türkçe"))
        return entries

    def load_from_toml_file(self, file_path=None, parent_window=None, on_complete=None) -> bool:
        """TOML dosyasını arka planda yükler. Sonuç on_complete(bool) ile bildirilir."""
        if not file_path:
            file_path = filedialog.askopenfilename(
                title="Kelime dosyasını seçin",
                filetypes=[("TOML files", "*.toml")]
            )
        if not file_path:
            return False

        # Format kontrolü - sadece kelimeler.toml formatına uygun dosyaları kabul et
        if not self._is_valid_kelime_toml_format(file_path):
            messagebox.showerror(
                "Hata",
                "Seçilen dosya kelimeler.toml formatında değil.\n\n"
                "Lütfen sadece kelimeler.toml formatındaki dosyaları seçin."
            )
            return False

        self.save_recent_file(file_path)

        # Loading penceresi — yalnızca main thread'de oluştur
        loading = None
        if parent_window:
            loading = tk.Toplevel(parent_window)
            loading.title("Dosya Yükleniyor...")
            loading.geometry("300x100")
            loading.configure(bg="#f8f9fa")
            tk.Label(
                loading,
                text="Dosya yükleniyor, lütfen bekleyin...",
                font=("Arial", 11),
                bg="#f8f9fa",
            ).pack(expand=True, pady=20)
            loading.update()

        def _ui(fn):
            """Callable'ı main thread'de güvenle çalıştır."""
            if parent_window:
                parent_window.after(0, fn)
            else:
                try:
                    fn()
                except (tk.TclError, TypeError, AttributeError) as e:
                    logger.debug(f"load_in_background fn hatası: {e}")

        def _destroy_loading():
            try:
                if loading and loading.winfo_exists():
                    loading.destroy()
            except tk.TclError:
                pass

        def load_in_background():
            success = False
            error_msg = None
            new_entries = []
            try:
                self.last_file_path = file_path

                new_entries = self.parse_kelimeler_toml_native(file_path)

                if not new_entries:
                    with open(file_path, 'r', encoding='utf-8') as f:
                        content = f.read()
                    new_entries = self.parse_toml_content_universal(content)

                if not new_entries:
                    with open(file_path, 'r', encoding='utf-8') as f:
                        content = f.read()
                    new_entries = self.parse_kelimeler_toml_table(content)

                success = len(new_entries) > 0

            except (OSError, PermissionError, tomli.TOMLDecodeError, ValueError) as e:
                error_msg = str(e)
                logger.error(f"load_in_background hatası: {e}", exc_info=True)

            finally:
                # ✅ Tüm UI işlemleri main thread'e yönlendir
                _ui(_destroy_loading)

                if success:
                    _ui(lambda entries=new_entries: setattr(self, 'entries', entries))

                if error_msg:
                    _ui(lambda msg=error_msg: messagebox.showerror(
                        "Hata", f"Dosya okunurken hata: {msg}"
                    ))

                if on_complete:
                    _ui(lambda ok=success: on_complete(ok))

        threading.Thread(target=load_in_background, daemon=True).start()
        return True  # Async — gerçek sonuç on_complete callback ile gelir

    def load_file_automatically(self) -> bool:
        """Kelime dosyasını otomatik yükler"""
        common_files = ["kelimeler.toml"]
        for filename in common_files:
            filepath = data_path(filename)
            if os.path.exists(filepath):
                logger.info(f"📁 Otomatik dosya yükleme: {filepath}")
                self.entries = self.parse_kelimeler_toml_native(filepath)
                if not self.entries:
                    with open(filepath, 'r', encoding='utf-8') as f:
                        content = f.read()
                    self.entries = self.parse_toml_content_universal(content)
                logger.info(f"✅ {len(self.entries)} kelime yüklendi")
                # Recent files listesine ekle
                self.save_recent_file(filepath)
                return len(self.entries) > 0
        return False
