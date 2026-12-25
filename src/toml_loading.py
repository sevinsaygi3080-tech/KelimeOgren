"""Kelime Öğren - TOML dosya yükleme, doğrulama ve onarım (mixin)."""

import shutil
import time

try:
    import tomllib as tomli
except ImportError:
    import tomli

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
        except (OSError, PermissionError, tomli.TOMLDecodeError, ValueError) as e:
            logger.error(f"Dosya format kontrol hatası ({file_path}): {e}")
            return False

    def _load_toml_safe(self, filepath: str):
        """TOML dosyasını yükler — tomllib (stdlib) → toml (3. parti) sırası.

        Neden ayrı metot:
          tomllib  → 'rb' modu, Python 3.11+ stdlib
          toml     → 'r'  modu, pip install toml
        İkisi aynı kod dalında karıştırılırsa TypeError yakalamak gerekir;
        bu metot her iki durumu temiz şekilde ayırır.
        """
        # 1. Python 3.11+ stdlib tomllib
        try:
            import tomllib
            with open(filepath, 'rb') as f:
                return tomllib.load(f)
        except ModuleNotFoundError:
            pass          # Python < 3.11, bir sonraki yönteme geç
        except tomllib.TOMLDecodeError as e:
            logger.error(f"tomllib parse hatası ({filepath}): {e}")
            self._repair_toml_file(filepath)
            return None
        except OSError as e:
            logger.error(f"tomllib dosya okuma hatası ({filepath}): {e}")
            return None
        except (tomli.TOMLDecodeError, ValueError) as e:
            logger.error(f"tomllib parse hatası ({filepath}): {e}", exc_info=True)
            self._repair_toml_file(filepath)
            return None

        # 2. Üçüncü parti toml paketi (pip install toml)
        try:
            import toml
            with open(filepath, 'r', encoding='utf-8') as f:
                return toml.load(f)
        except ImportError:
            logger.error(
                "❌ TOML kütüphanesi bulunamadı.\n"
                "   Python 3.11+: tomllib otomatik gelir.\n"
                "   Eski Python : pip install toml"
            )
        except OSError as e:
            logger.error(f"toml dosya okuma hatası ({filepath}): {e}")
            return None
        except (tomli.TOMLDecodeError, ValueError) as e:
            logger.error(f"toml parse hatası ({filepath}): {e}")
            self._repair_toml_file(filepath)

        return None

    def _repair_toml_file(self, filepath: str):
        """Bozuk TOML dosyasını yedekle ve yenisini oluştur"""
        try:
            timestamp = time.strftime("%Y%m%d_%H%M%S")
            backup_path = filepath + f".bozuk_{timestamp}"
            shutil.copy2(filepath, backup_path)
            logger.info(f"Bozuk dosya yedeklendi: {backup_path}")

            # Boş geçerli TOML oluştur
            with open(filepath, 'w', encoding='utf-8') as f:
                f.write("# Kelime Öğrenme - Cümle Analizleri\n")
                f.write("# Format: TOML\n")
                f.write(f"# Yeniden oluşturuldu: {timestamp}\n")

            logger.info(f"✅ kelimeler.toml sıfırlandı")

        except OSError as e:
            logger.error(f"TOML onarım hatası: {e}")
