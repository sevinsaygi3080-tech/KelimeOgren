"""Kelime Öğren - kelime açıklaması kayıt ve önbellek işlemleri (mixin)."""

import json
import os
import re
import time
from typing import Optional

try:
    import tomllib
except ImportError:
    import tomli as tomllib

import tomli_w

from .common import data_path, logger

_COMBINED_FILE = "birlesik_aciklamalar.toml"
_AI_CONTENT_FILES = {
    "core_meaning": ("zaman_gezgini_analizleri.toml", "Zaman Gezgini Analizleri"),
    "explanation": ("ai_aciklamalar.toml", "AI Kelime Açıklamaları"),
    "quiz": ("ai_quiz_icerikleri.toml", "AI Quiz İçerikleri"),
    "story": ("ai_hikaye_icerikleri.toml", "AI Hikaye İçerikleri"),
    "plan": ("ai_ogrenme_planlari.toml", "AI Öğrenme Planları"),
    "sentence_analysis": ("kelimeler.toml", "AI Cümle Analizleri"),
}
_DEFAULT_AI_CONTENT = ("ai_uretilen_icerikler.toml", "AI Üretilmiş İçerikler")


def _safe_word(word) -> str:
    return re.sub(r'[^A-Za-z0-9_]', '_', word.upper())


def _timestamp() -> str:
    return time.strftime("%Y-%m-%d %H:%M:%S")


def _append_section(filename, section_key, title, values) -> None:
    """TOML dosyasına (gerekirse başlık ve) yeni bir bölüm ekler."""
    needs_header = not os.path.exists(filename) or os.path.getsize(filename) == 0
    with open(filename, 'a', encoding='utf-8') as f:
        if title and needs_header:
            f.write(f"# {title}\n# Format: TOML\n#\n")
        f.write(f"\n[{section_key}]\n")
        for key, value in values.items():
            f.write(f"{key} = {json.dumps(value, ensure_ascii=False)}\n")


def _is_valid_content(content, invalid) -> bool:
    return bool(content and content.strip() and content not in invalid)


class ExplanationStorageMixin:
    def save_ai_content_auto(self, word, content, content_type="general"):
        """AI içeriğini TOML dosyasına güvenle ekler.

        json.dumps ile triple-quote ve özel karakter sorunları engellenir.
        Benzersiz section key ile duplicate section hatası önlenir.
        """
        filename, title = _AI_CONTENT_FILES.get(content_type, _DEFAULT_AI_CONTENT)
        filename = data_path(filename)
        section_key = f"{_safe_word(word)}_{int(time.time())}"
        try:
            _append_section(filename, section_key, title, {
                "timestamp": _timestamp(),
                "content": content,
            })
        except OSError as e:
            logger.error(f"❌ AI içeriği kaydedilemedi ({content_type}): {e}")
            return False
        logger.info(f"✅ AI içeriği kaydedildi: {filename} [{section_key}]")
        return True

    def save_combined_explanations(self, word, local_content, ai_content) -> bool:
        """Yerel ve AI açıklamalarını birleşik TOML dosyasına ekler."""
        invalid = {
            "Yükleniyor...",
            "Bu kelime için yerel açıklama bulunamadı.",
            "AI açıklamaları yükleniyor...",
            "AI kullanılamıyor. API key ayarlayın.",
        }
        local_valid = _is_valid_content(local_content, invalid)
        ai_valid = _is_valid_content(ai_content, invalid)
        if not local_valid and not ai_valid:
            return False

        filename = data_path(_COMBINED_FILE)
        section_key = f"{_safe_word(word)}_{int(time.time())}"
        values = {"timestamp": _timestamp()}
        if local_valid:
            values["local_content"] = local_content
        if ai_valid:
            values["ai_content"] = ai_content
        try:
            _append_section(filename, section_key, "Birleşik Açıklamalar", values)
        except OSError as e:
            logger.error(f"❌ Birleşik açıklama kaydedilemedi: {e}")
            return False
        logger.info(f"✅ Birleşik açıklama kaydedildi: {filename} [{section_key}]")
        return True

    def save_all_four_sections(self, word, local_content, ai_content, zaman_content, ai_enrichment_content) -> bool:
        """Tüm 4 sekme içeriğini ayrı ayrı kaydeder."""
        invalid = {
            "Yükleniyor...",
            "Bu kelime için yerel açıklama bulunamadı.",
            "AI açıklamaları yükleniyor...",
            "AI kullanılamıyor.",
            "Zaman Gezgini yükleniyor...",
            "AI içeriği yükleniyor...",
        }
        sections = [
            ("LOCAL", "local", local_content, "Yerel açıklama"),
            ("AI", "ai", ai_content, "AI açıklama"),
            ("ZAMAN", "zaman", zaman_content, "Zaman gezgini"),
            ("ENRICHMENT", "enrichment", ai_enrichment_content, "AI enrichment"),
        ]
        filename = data_path(_COMBINED_FILE)
        safe_word = _safe_word(word)
        timestamp = _timestamp()
        saved = False
        for suffix, section_type, content, label in sections:
            if not _is_valid_content(content, invalid):
                continue
            saved = True
            section_key = f"{safe_word}_{suffix}_{int(time.time())}"
            try:
                _append_section(filename, section_key, None, {
                    "timestamp": timestamp,
                    "type": section_type,
                    "content": content,
                })
            except OSError as e:
                logger.error(f"{label} kaydedilemedi: {e}")
        return saved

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
            with open(path, "rb") as f:
                data = tomllib.load(f)
            prefix = _safe_word(word) + "_"
            matches = [
                (key, val.get("content"))
                for key, val in data.items()
                if isinstance(val, dict) and key.startswith(prefix) and val.get("content")
            ]
            return max(matches)[1] if matches else None
        except Exception as e:
            logger.warning(f"Kayıtlı Zaman Gezgini analizi okunamadı ({word}): {e}")
            return None

    def load_explanations_cache(self, cache_file) -> dict:
        """Önbelleği data/user klasöründen yükle."""
        if not os.path.dirname(cache_file):
            cache_file = data_path(cache_file)
        if not os.path.exists(cache_file):
            return {}
        try:
            with open(cache_file, 'rb') as f:
                data = tomllib.load(f)
            return data if isinstance(data, dict) else {}
        except (OSError, tomllib.TOMLDecodeError, ValueError) as e:
            logger.error(f"Önbellek yüklenemedi: {e}")
            return {}

    def save_explanations_cache(self, cache, cache_file) -> None:
        """Önbelleği data/user klasörüne kaydet."""
        if not os.path.dirname(cache_file):
            cache_file = data_path(cache_file)
        try:
            with open(cache_file, 'wb') as f:
                tomli_w.dump(cache, f)
            logger.info(f"Önbellek kaydedildi: {cache_file}")
        except OSError as e:
            logger.error(f"Önbellek kaydedilemedi: {e}")
