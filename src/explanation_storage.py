"""Kelime Öğren - kelime açıklaması kayıt ve önbellek işlemleri (mixin)."""

import json
import os
import re
import time
from typing import Optional

from .common import data_path, logger


class ExplanationStorageMixin:
    def save_ai_content_auto(self, word, content, content_type="general") -> None:
        """AI içeriğini TOML dosyasına güvenle ekler.

        Triple-quote ve özel karakter sorunları json.dumps ile engellenir.
        Benzersiz section key ile duplicate section hatası önlenir.
        """
        type_to_file = {
            "core_meaning": "zaman_gezgini_analizleri.toml",
            "explanation": "ai_aciklamalar.toml",
            "quiz": "ai_quiz_icerikleri.toml",
            "story": "ai_hikaye_icerikleri.toml",
            "plan": "ai_ogrenme_planlari.toml",
            "sentence_analysis": "kelimeler.toml",
        }
        filename = data_path(type_to_file.get(content_type, "ai_uretilen_icerikler.toml"))
        timestamp = time.strftime("%Y-%m-%d %H:%M:%S")
        # Benzersiz section key: KELIME_unixts → duplicate imkansız
        safe_word = re.sub(r'[^A-Za-z0-9_]', '_', word.upper())
        section_key = f"{safe_word}_{int(time.time())}"
        # json.dumps: """ / \\ / \n / \t / kontrol karakterleri hepsini kaçışlar
        safe_content = json.dumps(content, ensure_ascii=False)
        try:
            file_exists = os.path.exists(filename)
            file_is_empty = file_exists and os.path.getsize(filename) == 0
            with open(filename, 'a', encoding='utf-8') as f:
                if not file_exists or file_is_empty:
                    title_map = {
                        "core_meaning": "Zaman Gezgini Analizleri",
                        "explanation": "AI Kelime Açıklamaları",
                        "quiz": "AI Quiz İçerikleri",
                        "story": "AI Hikaye İçerikleri",
                        "plan": "AI Öğrenme Planları",
                        "sentence_analysis": "AI Cümle Analizleri",
                    }
                    title = title_map.get(content_type, "AI Üretilmiş İçerikler")
                    f.write(f"# {title}\n")
                    f.write(f"# Format: TOML\n")
                    f.write(f"#\n")
                f.write(f"\n[{section_key}]\n")
                f.write(f'timestamp = "{timestamp}"\n')
                f.write(f'content = {safe_content}\n')
            logger.info(f"✅ AI içeriği kaydedildi: {filename} [{section_key}]")
            return True
        except (OSError, PermissionError) as e:
            logger.error(f"❌ AI içeriği kaydedilemedi ({content_type}): {e}")
            return False

    def save_combined_explanations(self, word, local_content, ai_content) -> bool:
        """Yerel ve AI açıklamalarını birleşik TOML dosyasına ekler."""
        invalid = {
            "Yükleniyor...",
            "Bu kelime için yerel açıklama bulunamadı.",
            "AI açıklamaları yükleniyor...",
            "AI kullanılamıyor. API key ayarlayın.",
        }
        local_valid = bool(local_content and local_content.strip()
                           and local_content not in invalid)
        ai_valid = bool(ai_content and ai_content.strip()
                           and ai_content not in invalid)
        if not local_valid and not ai_valid:
            return False
        timestamp = time.strftime("%Y-%m-%d %H:%M:%S")
        filename = data_path("birlesik_aciklamalar.toml")
        safe_word = re.sub(r'[^A-Za-z0-9_]', '_', word.upper())
        section_key = f"{safe_word}_{int(time.time())}"
        try:
            file_exists = os.path.exists(filename)
            file_is_empty = file_exists and os.path.getsize(filename) == 0
            with open(filename, 'a', encoding='utf-8') as f:
                if not file_exists or file_is_empty:
                    f.write("# Birleşik Açıklamalar\n")
                    f.write("# Format: TOML\n")
                    f.write("#\n")
                f.write(f"\n[{section_key}]\n")
                f.write(f'timestamp = "{timestamp}"\n')
                if local_valid:
                    f.write(f'local_content = {json.dumps(local_content, ensure_ascii=False)}\n')
                if ai_valid:
                    f.write(f'ai_content = {json.dumps(ai_content, ensure_ascii=False)}\n')
            logger.info(f"✅ Birleşik açıklama kaydedildi: {filename} [{section_key}]")
            return True
        except (OSError, PermissionError) as e:
            logger.error(f"❌ Birleşik açıklama kaydedilemedi: {e}")
            return False

    def save_all_four_sections(self, word, local_content, ai_content, zaman_content, ai_enrichment_content) -> bool:
        """Tüm 4 sekme içeriğini ayrı ayrı kaydeder"""
        invalid = {
            "Yükleniyor...",
            "Bu kelime için yerel açıklama bulunamadı.",
            "AI açıklamaları yükleniyor...",
            "AI kullanılamıyor.",
            "Zaman Gezgini yükleniyor...",
            "AI içeriği yükleniyor...",
        }

        timestamp = time.strftime("%Y-%m-%d %H:%M:%S")
        safe_word = re.sub(r'[^A-Za-z0-9_]', '_', word.upper())

        # Yerel açıklamaları kaydet
        if local_content and local_content.strip() and local_content not in invalid:
            filename = data_path("birlesik_aciklamalar.toml")
            section_key = f"{safe_word}_LOCAL_{int(time.time())}"
            try:
                with open(filename, 'a', encoding='utf-8') as f:
                    f.write(f"\n[{section_key}]\n")
                    f.write(f'timestamp = "{timestamp}"\n')
                    f.write(f'type = "local"\n')
                    f.write(f'content = {json.dumps(local_content, ensure_ascii=False)}\n')
            except (OSError, PermissionError) as e:
                logger.error(f"Yerel açıklama kaydedilemedi: {e}")

        # AI açıklamalarını kaydet
        if ai_content and ai_content.strip() and ai_content not in invalid:
            filename = data_path("birlesik_aciklamalar.toml")
            section_key = f"{safe_word}_AI_{int(time.time())}"
            try:
                with open(filename, 'a', encoding='utf-8') as f:
                    f.write(f"\n[{section_key}]\n")
                    f.write(f'timestamp = "{timestamp}"\n')
                    f.write(f'type = "ai"\n')
                    f.write(f'content = {json.dumps(ai_content, ensure_ascii=False)}\n')
            except (OSError, PermissionError) as e:
                logger.error(f"AI açıklama kaydedilemedi: {e}")

        # Zaman gezgini içeriğini kaydet
        if zaman_content and zaman_content.strip() and zaman_content not in invalid:
            filename = data_path("birlesik_aciklamalar.toml")
            section_key = f"{safe_word}_ZAMAN_{int(time.time())}"
            try:
                with open(filename, 'a', encoding='utf-8') as f:
                    f.write(f"\n[{section_key}]\n")
                    f.write(f'timestamp = "{timestamp}"\n')
                    f.write(f'type = "zaman"\n')
                    f.write(f'content = {json.dumps(zaman_content, ensure_ascii=False)}\n')
            except (OSError, PermissionError) as e:
                logger.error(f"Zaman gezgini kaydedilemedi: {e}")

        # AI enrichment içeriğini kaydet
        if ai_enrichment_content and ai_enrichment_content.strip() and ai_enrichment_content not in invalid:
            filename = data_path("birlesik_aciklamalar.toml")
            section_key = f"{safe_word}_ENRICHMENT_{int(time.time())}"
            try:
                with open(filename, 'a', encoding='utf-8') as f:
                    f.write(f"\n[{section_key}]\n")
                    f.write(f'timestamp = "{timestamp}"\n')
                    f.write(f'type = "enrichment"\n')
                    f.write(f'content = {json.dumps(ai_enrichment_content, ensure_ascii=False)}\n')
            except (OSError, PermissionError) as e:
                logger.error(f"AI enrichment kaydedilemedi: {e}")

        # En az biri kaydedildiyse true döndür
        return bool((local_content and local_content.strip() and local_content not in invalid) or
                   (ai_content and ai_content.strip() and ai_content not in invalid) or
                   (zaman_content and zaman_content.strip() and zaman_content not in invalid) or
                   (ai_enrichment_content and ai_enrichment_content.strip() and ai_enrichment_content not in invalid))

    def get_cached_explanation(self, word) -> Optional[str]:
        cache = self.load_explanations_cache(self.EXPLANATION_CACHE_FILE)
        return cache.get(word.lower().strip(), None)

    def _save_word_to_cache(self, word_lower, entry) -> None:
        """Kelime açıklamasını çevrimdışı kullanım için önbelleğe kaydet."""
        try:
            cache = self.load_explanations_cache(self.EXPLANATION_CACHE_FILE)
            cache[word_lower] = entry
            self.save_explanations_cache(cache, self.EXPLANATION_CACHE_FILE)
        except Exception as e:
            logger.warning(f"Kelime önbelleğe kaydedilemedi ({word_lower}): {e}")

    def get_cached_core_meaning(self, word) -> Optional[str]:
        """zaman_gezgini_analizleri.toml içindeki kelimeye ait son kaydı döndür."""
        try:
            path = data_path("zaman_gezgini_analizleri.toml")
            if not os.path.exists(path):
                return None
            try:
                import tomllib
            except ImportError:
                import tomli as tomllib
            with open(path, "rb") as f:
                data = tomllib.load(f)
            prefix = re.sub(r'[^A-Za-z0-9_]', '_', word.upper()) + "_"
            matches = [
                (key, val.get("content"))
                for key, val in data.items()
                if isinstance(val, dict) and key.startswith(prefix) and val.get("content")
            ]
            if not matches:
                return None
            matches.sort(key=lambda item: item[0])
            return matches[-1][1]
        except Exception as e:
            logger.warning(f"Kayıtlı Zaman Gezgini analizi okunamadı ({word}): {e}")
            return None

    def load_explanations_cache(self, cache_file) -> dict:
        """Önbelleği data/user klasöründen yükle"""
        # cache_file sadece dosya adıysa data/user yoluna ekle
        if not os.path.dirname(cache_file):
            cache_file = data_path(cache_file)

        if os.path.exists(cache_file) and cache_file.lower().endswith('.toml'):
            try:
                try:
                    import tomllib
                except ImportError:
                    import tomli as tomllib
                with open(cache_file, 'rb') as f:
                    data = tomllib.load(f)
                return data if isinstance(data, dict) else {}
            except (OSError, PermissionError, tomllib.TOMLDecodeError, ValueError) as e:
                logger.error(f"Önbellek yüklenemedi: {e}")
                return {}

        return {}

    def save_explanations_cache(self, cache, cache_file) -> None:
        """Önbelleği data/user klasörüne kaydet"""
        try:
            # cache_file sadece dosya adıysa data/user yoluna ekle
            if not os.path.dirname(cache_file):
                cache_file = data_path(cache_file)
            if cache_file.lower().endswith('.toml'):
                try:
                    import tomli_w
                    with open(cache_file, 'wb') as f:
                        tomli_w.dump(cache, f)
                except ImportError:
                    with open(cache_file, 'w', encoding='utf-8') as f:
                        json.dump(cache, f, ensure_ascii=False, indent=2)
            else:
                with open(cache_file, 'w', encoding='utf-8') as f:
                    json.dump(cache, f, ensure_ascii=False, indent=2)
            logger.info(f"Önbellek kaydedildi: {cache_file}")
        except (OSError, PermissionError) as e:
            logger.error(f"Önbellek kaydedilemedi: {e}")
