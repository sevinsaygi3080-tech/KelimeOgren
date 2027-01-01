"""Kelime Öğren - yapay zeka sağlayıcıları."""

import os
import tempfile

import tomllib

from .ai_format_engine import AIFormatEngine
from .ai_provider_clients import ProviderClientsMixin
from .ai_requests import AIRequestMixin
from .ai_sentence_analysis import AISentenceAnalysisMixin
from .ai_tasks import AITaskMixin
from .common import (
    _validate_chunks_language_impl,
    data_path,
    logger,
)
from .error_analyzer import ErrorAnalyzer


class AIAssistant(
    AIRequestMixin,
    AITaskMixin,
    AISentenceAnalysisMixin,
    ProviderClientsMixin,
):
    """AI asistanı Groq, Cohere ve Ollama Cloud API ile kelime analizleri yapar."""

    def __init__(self, api_key=None):
        self.groq_client = None
        self.cohere_client = None
        self.ollama_client = None
        self.nim_client = None
        self.api_key = api_key
        self.last_request_time = 0
        self.request_delay = 2  # Ollama rate limiting için artırıldı
        self.format_engine = AIFormatEngine()  # AI Format Motoru

        # ✅ Varsayılan: Ollama Cloud (TOML'dan okunur)
        self.client_preference = "ollama"
        self.provider = self.client_preference
        self.last_provider_used = ""
        self.last_request_fallback = False
        self._response_cache = {}

        self.active_client_for_last_request = None

        # ✅ Harici dosyadan API key'leri ve ayarları yükle
        self.api_keys = self.load_api_keys()
        loaded_provider = (self.api_keys.get("provider") or "ollama").strip().lower()
        if loaded_provider not in self.PROVIDER_LABELS:
            loaded_provider = "ollama"
        self.client_preference = loaded_provider
        self.provider = loaded_provider

        # ✅ API key'leri temizle (data/user/api_keys.toml'dan okunur)
        self.groq_api_key = self.api_keys.get("groq", "").strip()
        self.cohere_api_key = self.api_keys.get("cohere", "").strip()
        self.ollama_api_key = self.api_keys.get("ollama", "").strip()
        self.nim_api_key = self.api_keys.get("nim", "").strip()

        # ✅ Model ve parametre ayarları — dosyadan oku, yoksa default
        self.groq_model = self.api_keys.get("groq_model", "").strip() or "llama-3.1-8b-instant"
        self.cohere_model = self.api_keys.get("cohere_model", "command-a-03-2025").strip()
        self.ollama_model = self.api_keys.get("ollama_model", "").strip()
        self.nim_model = self.api_keys.get("nim_model", "").strip() or "meta/llama-3.1-8b-instruct"
        self.max_tokens   = int(self.api_keys.get("max_tokens", 2048))
        self.temperature  = float(self.api_keys.get("temperature", 0.3))

        logger.info(f"🔑 Groq key: {'✅ tanımlı' if self.groq_api_key else '❌ BOŞ'}")
        logger.info(f"🔑 Ollama key: {'✅ tanımlı' if self.ollama_api_key else '❌ BOŞ'}")
        logger.info(f"🔑 Cohere key: {'✅ tanımlı' if self.cohere_api_key else '❌ BOŞ'}")
        logger.info(f"🔑 NIM key: {'✅ tanımlı' if self.nim_api_key else '❌ BOŞ'}")
        logger.info(f"📋 Groq model: {self.groq_model}  |  Ollama model: {self.ollama_model}  |  Cohere model: {self.cohere_model}  |  NIM model: {self.nim_model}")
        logger.info(f"⚙️  max_tokens={self.max_tokens}  temperature={self.temperature}")
        self._init_groq_client()
        self._init_cohere_client()
        self._init_ollama_client()
        self._init_nim_client()

        # ✅ Sağlayıcı-model uyumluluğu kontrolü (client başlatma SONRA)
        self._validate_provider_model_compatibility()

        # ✅ Sağlayıcı kontrolü
        available_clients = [
            label
            for provider, label in self.PROVIDER_LABELS.items()
            if self._provider_client(provider)
        ]
        if not available_clients:
            logger.error("❌ Hiçbir AI sağlayıcı başlatılamadı!")
            return

        logger.info(f"✅ Hazır AI sağlayıcılar: {', '.join(available_clients)}")
        logger.info(f"📝 Aktif sağlayıcı: {self.client_preference.upper()}")
        models = {
            "groq": self.groq_model,
            "cohere": self.cohere_model,
            "ollama": self.ollama_model,
            "nim": self.nim_model,
        }
        logger.info(
            f"🔧 {self.PROVIDER_LABELS.get(self.client_preference, self.client_preference)} "
            f"Model: {models.get(self.client_preference)}"
        )

    def has_available_provider(self) -> bool:
        """En az bir AI sağlayıcısı hazır mı? (Çevrimdışı mod kontrolü için)"""
        return any(
            self._provider_client(provider)
            for provider in self.PROVIDER_FALLBACK_ORDER
        )

    def provider_model_label(self, provider: str = "") -> str:
        """Kullanılan (veya verilen) sağlayıcı ve modeli gösterir."""
        provider = (
            provider
            or getattr(self, "last_provider_used", "")
            or getattr(self, "client_preference", "")
        ).lower()
        label = self.PROVIDER_LABELS.get(provider, provider.upper() or "Bilinmeyen")
        attr = self.PROVIDER_MODEL_KEYS.get(provider, "")
        model = getattr(self, attr, "") if attr else ""
        return f"{label} | {model}" if model else label

    def reset_provider_status(self) -> None:
        """Önceki isteğin sağlayıcı ve yedek bilgisini temizler."""
        self.last_provider_used = ""
        self.last_request_fallback = False

    def select_provider(self, provider: str) -> None:
        """Aktif sağlayıcıyı değiştirir ve önceki istek bilgisini temizler."""
        self.client_preference = provider
        self.provider = provider
        self.reset_provider_status()

    def _validate_provider_model_compatibility(self) -> bool:
        """Aktif sağlayıcı hazır değilse sıradaki hazır sağlayıcıya geçer."""
        current = (self.client_preference or "").lower()
        if self._provider_client(current):
            return True
        for candidate in self.PROVIDER_FALLBACK_PREFERENCE.get(current, ()):
            if self._provider_client(candidate):
                self.client_preference = candidate
                self.provider = candidate
                logger.info(
                    f"🔄 {self.PROVIDER_LABELS.get(current, current)} hazır değil, "
                    f"{self.PROVIDER_LABELS[candidate]} otomatik seçildi"
                )
                return True

        # Model sabitlendiği için ek kontrol gerekmiyor
        # Ollama: TOML'dan okunur (api_keys.toml)
        # Cohere: command-a-03-2025
        return True

    def validate_chunks_language(self, chunks, original_sentence):
        """Modül seviyesi merkezi implementasyona delege et."""
        return _validate_chunks_language_impl(
            chunks,
            original_sentence=original_sentence,
        )

    def _validate_chunks_language(self, chunks, original_sentence):
        """_build_retry_prompt uyumluluğu için alias."""
        return self.validate_chunks_language(chunks, original_sentence)

    def load_api_keys(self) -> dict:
        """data/user/api_keys.toml dosyasından API key ve model ayarlarını yükle.

        TOML formatı:
        [groq]
        api_key = "..."
        model = "..."

        [cohere]
        api_key = "..."
        model = "..."

        [ollama]
        api_key = "..."
        model = "..."

        [nim]
        api_key = "..."
        model = "meta/llama-3.1-8b-instruct"

        [settings]
        max_tokens = 4096
        temperature = 0.2
        """
        toml_path = data_path("api_keys.toml")

        try:
            if not os.path.exists(toml_path):
                # Dosya yoksa TOML şablon oluştur
                template = """# API Keys ve AI Ayarları
# TOML formatı

[groq]
api_key = ""
model = "llama-3.1-8b-instant"

[cohere]
api_key = ""
model = "command-a-03-2025"

[ollama]
api_key = ""
model = "glm-5.3-flash:cloud"

[nim]
api_key = ""
model = "meta/llama-3.1-8b-instruct"

[settings]
max_tokens = 2048
temperature = 0.3
provider = "ollama"
"""
                os.makedirs(os.path.dirname(toml_path), exist_ok=True)
                fd, tmp_path = tempfile.mkstemp(dir=os.path.dirname(toml_path), suffix=".tmp")
                try:
                    with os.fdopen(fd, "w", encoding="utf-8") as f:
                        f.write(template)
                        f.flush()
                        os.fsync(f.fileno())
                    os.replace(tmp_path, toml_path)
                except Exception:
                    try:
                        os.unlink(tmp_path)
                    except OSError:
                        pass
                    raise
                logger.warning(
                    f"⚠️ API key dosyası bulunamadı, TOML şablonu oluşturuldu: {toml_path}\n"
                    "  Lütfen 'data/user/api_keys.toml' dosyasına key'lerinizi girin."
                )
                return {}

            with open(toml_path, "rb") as f:
                toml_data = tomllib.load(f)

            groq = toml_data.get("groq", {})
            cohere = toml_data.get("cohere", {})
            ollama = toml_data.get("ollama", {})
            nim = toml_data.get("nim", {})
            settings = toml_data.get("settings", {})

            api_keys = {
                "groq": groq.get("api_key", ""),
                "groq_model": groq.get("model", ""),
                "cohere": cohere.get("api_key", ""),
                "cohere_model": cohere.get("model", "command-a-03-2025"),
                "ollama": ollama.get("api_key", ""),
                "ollama_model": ollama.get("model", "").strip(),
                "nim": nim.get("api_key", ""),
                "nim_model": nim.get("model", ""),
                "max_tokens": settings.get("max_tokens", 2048),
                "temperature": settings.get("temperature", 0.3),
                "provider": settings.get("provider", ""),
            }
            logger.info(f"✅ API key dosyası yüklendi (TOML): {toml_path}")
            return api_keys
        except OSError as e:
            logger.error(f"❌ API key dosyası erişim hatası: {e}")
            return {}
        except (ValueError, TypeError) as e:
            logger.error(f"❌ API key'leri yüklenemedi (parse hatası): {e}", exc_info=True)
            return {}

    def save_api_keys(self, api_keys: dict) -> bool:
        """API key'leri data/user/api_keys.toml dosyasına kaydet."""
        toml_path = data_path("api_keys.toml")
        try:
            import tomli_w

            os.makedirs(os.path.dirname(toml_path), exist_ok=True)
            toml_data = {
                "groq": {
                    "api_key": api_keys.get("groq", ""),
                    "model": api_keys.get("groq_model", "").strip() or "llama-3.1-8b-instant",
                },
                "cohere": {
                    "api_key": api_keys.get("cohere", ""),
                    "model": api_keys.get("cohere_model", "command-a-03-2025"),
                },
                "ollama": {
                    "api_key": api_keys.get("ollama", ""),
                    "model": api_keys.get("ollama_model", "").strip(),
                },
                "nim": {
                    "api_key": api_keys.get("nim", ""),
                    "model": api_keys.get("nim_model", "").strip() or "meta/llama-3.1-8b-instruct",
                },
                "settings": {
                    "max_tokens": api_keys.get("max_tokens", 2048),
                    "temperature": api_keys.get("temperature", 0.3),
                    "provider": api_keys.get("provider", "") or "ollama",
                },
            }
            fd, tmp_path = tempfile.mkstemp(dir=os.path.dirname(toml_path), suffix=".tmp")
            try:
                with os.fdopen(fd, "wb") as f:
                    tomli_w.dump(toml_data, f)
                    f.flush()
                    os.fsync(f.fileno())
                os.chmod(tmp_path, 0o600)
                os.replace(tmp_path, toml_path)
            except Exception:
                try:
                    os.unlink(tmp_path)
                except OSError:
                    pass
                raise
            logger.info(f"✅ API key'leri kaydedildi (TOML): {toml_path}")
            return True
        except OSError as e:
            logger.error(f"❌ API key dosyası yazma hatası: {e}")
            return False
        except (ValueError, TypeError) as e:
            logger.error(f"❌ API key'leri kaydedilemedi (parse hatası): {e}", exc_info=True)
            return False


FALLBACK_PROVIDER_NOTICE = "⚠️ Yedek sağlayıcı kullanıldı: tercih edilen sağlayıcı yanıt vermedi."


def provider_fallback_notice(ai_assistant) -> str:
    """Son AI isteği yedek sağlayıcıya düştüyse gösterilecek uyarı metni."""
    if ai_assistant is not None and getattr(ai_assistant, "last_request_fallback", False):
        return FALLBACK_PROVIDER_NOTICE
    return ""


def with_provider_notice(content: str, ai_assistant) -> str:
    """İçeriğin başına yedek sağlayıcı uyarısını ekler."""
    notice = provider_fallback_notice(ai_assistant)
    return f"{notice}\n\n{content}" if notice and content else content


__all__ = [
    "AIAssistant",
    "ErrorAnalyzer",
    "FALLBACK_PROVIDER_NOTICE",
    "provider_fallback_notice",
    "with_provider_notice",
]
