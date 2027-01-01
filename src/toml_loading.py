"""Kelime Öğren - TOML dosya yükleme ve doğrulama (mixin)."""

import os
import time
import tomllib

from .common import logger
from .data_loader_file_ops import _is_lock_error


class TomlLoadingMixin:
    AUTO_LOAD_LOCK_RETRY_ATTEMPTS = 3
    AUTO_LOAD_LOCK_RETRY_DELAY = 0.2

    def _is_valid_kelime_toml_format(self, file_path: str) -> bool:
        """
        Dosya kelimeler.toml formatında mı kontrol et.

        kelimeler.toml formatı:
        - [s_...] section başlığı
        - original_sentence alanı
        - [[...words]] array formatında kelimeler
        - [meta] section opsiyonel (ilk section olabilir)

        Diğer formatlar (ai_aciklamalar.toml vb.):
        - [KELIME_...] section başlığı
        - content alanı
        """
        # Mevcut _load_toml_safe metodunu kullan — fallback mantığı orada var
        data = self._load_toml_safe(file_path)
        if data is None:
            logger.warning(f"Dosya parse edilemedi: {file_path}")
            return False
        if not data:
            logger.warning(f"Dosya boş: {file_path}")
            return False

        # İlk section'ı kontrol et
        first_key = list(data.keys())[0]
        logger.info(f"İlk section: {first_key}")

        # Eğer ilk section [meta] ise, ikinci section'ı kontrol et
        if first_key == 'meta':
            if len(data) < 2:
                logger.warning(f"Sadece [meta] section var, veri section'ı eksik: {file_path}")
                return False
            # İkinci section'ı al
            second_key = list(data.keys())[1]
            logger.info(f"İkinci section: {second_key}")
            check_key = second_key
        else:
            check_key = first_key

        # kelimeler.toml formatı: [s_...] ile başlar
        if check_key.startswith('s_'):
            if 'original_sentence' in data[check_key]:
                logger.info(f"✅ kelimeler.toml formatı doğrulandı: {file_path}")
                return True
            logger.warning(f"original_sentence alanı bulunamadı: {file_path}")
        elif check_key.startswith('KELIME_'):
            logger.warning(f"AI açıklama formatı (ai_aciklamalari.toml) kelimeler.toml olarak kullanılamaz: {file_path}")
        else:
            logger.warning(f"Section başlığı 's_' ile başlamıyor: {check_key}")

        return False

    def _read_toml_data(self, filepath: str):
        """TOML dosyasını okur ve önbelleğe alır. Kilit hatalarında yeniden dener;
        kilit devam ederse OSError yükseltir, bozuk dosyada None döndürür."""
        attempts = getattr(self, "AUTO_LOAD_LOCK_RETRY_ATTEMPTS", 3)
        delay = getattr(self, "AUTO_LOAD_LOCK_RETRY_DELAY", 0.2)
        try:
            mtime = os.path.getmtime(filepath)
            size = os.path.getsize(filepath)
        except OSError:
            mtime = None
            size = None
        cached = getattr(self, "_toml_read_cache", None)
        if (isinstance(cached, tuple) and len(cached) == 4
                and cached[0] == filepath and cached[1] == mtime
                and cached[2] == size and cached[3] is not None):
            return cached[3]
        for attempt in range(1, attempts + 1):
            try:
                with open(filepath, 'rb') as f:
                    data = tomllib.load(f)
                self._toml_read_cache = (filepath, mtime, size, data)
                return data
            except ValueError as e:
                logger.error(f"tomllib parse hatası ({filepath}): {e}")
                return None
            except OSError as e:
                if not _is_lock_error(e) or attempt == attempts:
                    raise
                logger.warning(
                    "Dosya okuma denemesi %s/%s başarısız, tekrar denenecek: %s",
                    attempt,
                    attempts,
                    e,
                )
                time.sleep(delay)
        return None

    def _load_toml_safe(self, filepath: str):
        """TOML dosyasını yükler. Bozuk veya kilitli dosyada None döndürür."""
        try:
            return self._read_toml_data(filepath)
        except OSError as e:
            logger.error(f"tomllib dosya okuma hatası ({filepath}): {e}")
            return None

    def _clear_toml_read_cache(self) -> None:
        """Başarılı yükleme sonrası okuma önbelleğini temizler."""
        self._toml_read_cache = None

    clear_toml_read_cache = _clear_toml_read_cache
