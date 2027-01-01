"""Kelime Öğren - TOML dosya yükleme ve doğrulama (mixin)."""

import tomllib

from .common import logger


class TomlLoadingMixin:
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
        try:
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
                else:
                    logger.warning(f"original_sentence alanı bulunamadı: {file_path}")
            elif check_key.startswith('KELIME_'):
                logger.warning(f"AI açıklama formatı (ai_aciklamalari.toml) kelimeler.toml olarak kullanılamaz: {file_path}")
            else:
                logger.warning(f"Section başlığı 's_' ile başlamıyor: {check_key}")

            return False
        except (OSError, ValueError) as e:
            logger.error(f"Dosya format kontrol hatası ({file_path}): {e}")
            return False

    def _load_toml_safe(self, filepath: str):
        """TOML dosyasını yükler. Bozuk dosyayı değiştirmez, None döndürür."""
        try:
            with open(filepath, 'rb') as f:
                return tomllib.load(f)
        except ValueError as e:
            logger.error(f"tomllib parse hatası ({filepath}): {e}")
        except OSError as e:
            logger.error(f"tomllib dosya okuma hatası ({filepath}): {e}")
        return None
