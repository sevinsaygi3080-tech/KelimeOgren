"""Kelime Öğren - dosya yükleme, içe aktarma ve hash (mixin)."""

import csv
import hashlib
import os
import threading
import time
import tkinter as tk
from dataclasses import dataclass
from tkinter import filedialog, messagebox

import tomllib as tomli

from .models import WordEntry
from .common import logger
from . import ui_backup

AUTO_LOAD_NO_FILE = "no_file"
AUTO_LOAD_READ_ERROR = "read_error"
AUTO_LOAD_PARSE_ERROR = "parse_error"
AUTO_LOAD_EMPTY = "empty"

# Neden kodları (sonuçtan ayrı tutulur).
REASON_MISSING_FILE = "missing_file"
REASON_FILE_LOCKED_OR_UNREADABLE = "file_locked_or_unreadable"
REASON_TOML_PARSE_ERROR = "toml_parse_error"
REASON_EMPTY_OR_NO_VALID_WORDS = "empty_or_no_valid_words"
REASON_INVALID_VALUE = "invalid_value"

# Üç değerli karar: evet / hayır / belirlenemiyor.
DECISION_YES = "yes"
DECISION_NO = "no"
DECISION_UNKNOWN = "unknown"


@dataclass(frozen=True)
class AutoLoadOutcome:
    """Otomatik yükleme kararı: sonuç, neden kodu ve hata notu ayrıdır."""

    status: str | None
    entries: list
    error: str | None = None
    reason_code: str | None = None

    @property
    def ok(self) -> bool:
        return self.status is None and bool(self.entries)

_LOCK_WINERRORS = (32, 33)  # Windows: dosya başka süreçte açık / kilitli


def _is_lock_error(exc: OSError) -> bool:
    """Hatanın geçici bir dosya kilidi olup olmadığını döndürür."""
    if isinstance(exc, BlockingIOError):
        return True
    winerror = getattr(exc, "winerror", None)
    if winerror is not None:
        return winerror in _LOCK_WINERRORS
    return isinstance(exc, PermissionError)


class FileOpsMixin:
    def _clear_toml_read_cache(self) -> None:
        """Okuma önbelleğini temizler (gerçek uygulama TomlLoadingMixin'dedir)."""
        self._toml_read_cache = None
    def get_file_hash(self, file_path) -> str:
        hasher = hashlib.blake2b(digest_size=32)
        try:
            with open(file_path, 'rb') as f:
                for chunk in iter(lambda: f.read(4096), b""):
                    hasher.update(chunk)
            return hasher.hexdigest()
        except OSError as e:
            logger.warning(f"Dosya hash hesaplanamadı: {file_path} - {e}")
            return None

    def _file_changed_decision(self, file_path) -> str:
        """Dosya değişti mi? yes/no/unknown döndürür."""
        if not file_path or not os.path.isfile(file_path):
            return DECISION_YES
        if getattr(self, 'last_file_path', None) != file_path:
            return DECISION_YES

        current_hash = self.get_file_hash(file_path)
        last_hash = getattr(self, 'last_file_hash', None)
        if current_hash is None or last_hash is None:
            hash_decision = DECISION_UNKNOWN
        elif current_hash != last_hash:
            return DECISION_YES
        else:
            hash_decision = DECISION_NO

        try:
            current_mod_time = os.path.getmtime(file_path)
        except OSError:
            return DECISION_UNKNOWN
        last_mod_time = getattr(self, 'last_modification_time', None)
        if last_mod_time is None:
            return DECISION_UNKNOWN
        if current_mod_time != last_mod_time:
            return DECISION_YES
        if hash_decision == DECISION_UNKNOWN:
            return DECISION_UNKNOWN
        return DECISION_NO

    def should_reload_file(self, file_path) -> bool:
        decision = self._file_changed_decision(file_path)
        if decision == DECISION_UNKNOWN:
            logger.warning("Dosya değişim durumu belirlenemedi; güvenli tarafta kalınıyor: %s", file_path)
            return True
        return decision == DECISION_YES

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
        decision_fn = getattr(self, "_kelime_toml_format_decision", None)
        if callable(decision_fn):
            format_decision = decision_fn(file_path)
        else:
            format_decision = DECISION_YES if self._is_valid_kelime_toml_format(file_path) else DECISION_NO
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
                pass  # ignore intentionally

        def load_in_background():
            success = False
            error_msg = None
            new_entries = []
            try:
                self.last_file_path = file_path

                new_entries = self._parse_kelimeler_toml_with_retry(file_path)

                if not new_entries:
                    with open(file_path, 'r', encoding='utf-8') as f:
                        content = f.read()
                    new_entries = self.parse_toml_content_universal(content)

                if not new_entries:
                    with open(file_path, 'r', encoding='utf-8') as f:
                        content = f.read()
                    new_entries = self.parse_kelimeler_toml_table(content)

                success = len(new_entries) > 0
                if success:
                    self._clear_toml_read_cache()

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

    AUTO_LOAD_LOCK_RETRY_ATTEMPTS = 3
    AUTO_LOAD_LOCK_RETRY_DELAY = 0.2

    def _parse_kelimeler_toml_with_retry(self, filepath):
        """Geçici kilit hatalarında yeniden dener, son hatayı yükseltir."""
        for attempt in range(1, self.AUTO_LOAD_LOCK_RETRY_ATTEMPTS + 1):
            try:
                return self.parse_kelimeler_toml_native(filepath)
            except OSError as e:
                if not _is_lock_error(e) or attempt == self.AUTO_LOAD_LOCK_RETRY_ATTEMPTS:
                    raise
                logger.warning(
                    "Dosya okuma denemesi %s/%s başarısız, tekrar denenecek: %s",
                    attempt,
                    self.AUTO_LOAD_LOCK_RETRY_ATTEMPTS,
                    e,
                )
                time.sleep(self.AUTO_LOAD_LOCK_RETRY_DELAY)

    def _classify_empty_toml_content(self, content: str) -> AutoLoadOutcome:
        """Boş parse sonucunu sabit sırayla sınıflar."""
        # 1) TOML biçimi bozuk mu?
        try:
            tomli.loads(content)
        except tomli.TOMLDecodeError as e:
            return AutoLoadOutcome(AUTO_LOAD_PARSE_ERROR, [], str(e), REASON_TOML_PARSE_ERROR)
        # 2) TOML geçerli ama kullanılabilir kelime yok mu?
        return AutoLoadOutcome(
            AUTO_LOAD_EMPTY, [], reason_code=REASON_EMPTY_OR_NO_VALID_WORDS
        )

    def _decide_auto_load_outcome(self, filepath: str) -> AutoLoadOutcome:
        """Gözlem/ayrıştırma sonucunu karar katmanına çevirir (yan etki yok)."""
        if not os.path.exists(filepath):
            return AutoLoadOutcome(
                status=AUTO_LOAD_NO_FILE, entries=[], reason_code=REASON_MISSING_FILE
            )
        try:
            entries = self._parse_kelimeler_toml_with_retry(filepath)
            if not entries:
                with open(filepath, "r", encoding="utf-8") as f:
                    content = f.read()
                entries = self.parse_toml_content_universal(content)
                if not entries:
                    return self._classify_empty_toml_content(content)
            return AutoLoadOutcome(status=None, entries=entries)
        except OSError as e:
            return AutoLoadOutcome(
                AUTO_LOAD_READ_ERROR, [], str(e), REASON_FILE_LOCKED_OR_UNREADABLE
            )
        except ValueError as e:
            return AutoLoadOutcome(
                AUTO_LOAD_PARSE_ERROR, [], str(e), REASON_INVALID_VALUE
            )

    def load_file_automatically(self) -> bool:
        """Kelime dosyasını otomatik yükler.

        Sonuç: True/False. Başarısızlık nedeni `auto_load_status` ve
        `auto_load_error` alanlarında tutulur (sessiz başarısızlık yok).
        """
        self.auto_load_status = None
        self.auto_load_error = None
        self.auto_load_reason_code = None
        filepath = ui_backup.data_path("kelimeler.toml")
        if os.path.exists(filepath):
            logger.info(f"📁 Otomatik dosya yükleme: {filepath}")
        outcome = self._decide_auto_load_outcome(filepath)

        if not outcome.ok:
            self.auto_load_status = outcome.status
            self.auto_load_error = outcome.error
            self.auto_load_reason_code = outcome.reason_code
            return False

        self.entries = outcome.entries
        self.save_recent_file(filepath)
        self._clear_toml_read_cache()
        return True
