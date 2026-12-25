"""Kelime Öğren - API key ve AI içerik kaydetme (mixin)."""

import json
import os
import re
import time

from .common import (
    data_path,
    logger,
)


class AiContentMixin:
    def set_api_key(self, api_key, provider=None) -> bool:
        """API key'i ayarla ve api_keys.toml'a kaydet.

        Args:
            api_key: API key
            provider: 'ollama' veya 'cohere' (None ise varsayılan kullanılır)

        Returns:
            True → başarılı
            False → hata
        """
        success = self.ai_assistant.set_api_key(api_key, provider)
        if success:
            self.api_status = "Aktif"
            # api_keys.toml'a kaydet
            api_keys = self.ai_assistant.api_keys.copy()
            provider = provider or self.ai_assistant.client_preference or 'ollama'
            if provider == 'ollama':
                api_keys['ollama_key'] = api_key.strip()
            elif provider == 'cohere':
                api_keys['cohere'] = api_key.strip()
            elif provider == 'groq':
                api_keys['groq'] = api_key.strip()
            elif provider == 'nim':
                api_keys['nim'] = api_key.strip()
            self.ai_assistant.save_api_keys(api_keys)
        else:
            self.api_status = "Hata"
        return success

    def save_ai_content_auto(self, word, content, content_type="general") -> None:
        """AI içeriğini sessizce otomatik kaydet - TOML formatında (düzyazı, markdown yok)"""
        try:
            # İçerik türüne göre dosya adı belirle - tümü .toml formatında
            if content_type == "core_meaning":
                filename = data_path("zaman_gezgini_analizleri.toml")
            elif content_type == "explanation":
                filename = data_path("ai_aciklamalar.toml")
            elif content_type == "quiz":
                filename = data_path("ai_quiz_icerikleri.toml")
            elif content_type == "story":
                filename = data_path("ai_hikaye_icerikleri.toml")
            elif content_type == "plan":
                filename = data_path("ai_ogrenme_planlari.toml")
            elif content_type == "sentence_analysis":
                filename = data_path("kelimeler.toml")
            else:
                filename = data_path("ai_uretilen_icerikler.toml")
            timestamp = time.strftime("%Y-%m-%d %H:%M:%S")
            # DOSYAYI EKLEME MODUNDA AÇ - GÜVENLİ
            # Dosya boyutunu kontrol et (ilk defa mı yazılıyor) - os.path.getsize kullan
            file_size = os.path.getsize(filename) if os.path.exists(filename) else 0
            with open(filename, 'a', encoding='utf-8') as f:
                if file_size == 0:
                    # Dosya boşsa başlık ekle
                    title_map = {
                        "core_meaning": "Zaman Gezgini Analizleri",
                        "explanation": "AI Kelime Açıklamaları",
                        "quiz": "AI Quiz İçerikleri",
                        "story": "AI Hikaye İçerikleri",
                        "plan": "AI Öğrenme Planları",
                        "sentence_analysis": "AI Cümle Analizleri"
                    }
                    title = title_map.get(content_type, "AI Üretilmiş İçerikler")
                    f.write(f"# {title}\n")
                    f.write(f"# Format: TOML (duzyazi, markdown yok)\n")
                    f.write(f"#\n")
                # TOML formatında düz metin olarak ekle
                safe_word = re.sub(r'[^A-Za-z0-9_]', '_', word.upper())
                section_key = f"{safe_word}_{int(time.time())}"
                f.write(f'[{section_key}]\n')
                f.write(f'timestamp = "{timestamp}"\n')
                # HATA-O14: str() kaldır - json.dumps zaten string'i doğru işler
                safe_content = json.dumps(content, ensure_ascii=False)
                f.write(f'content = {safe_content}\n\n')
            logger.info(f"✅ AI içeriği otomatik kaydedildi: {filename} - Tür: {content_type}")
            return True
        except (OSError, PermissionError, TypeError) as e:
            logger.error(f"AI içeriği kaydedilemedi: {e}")
            return False
