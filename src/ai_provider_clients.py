"""Kelime Öğren - AI sağlayıcı istemcileri ve model yönetimi (mixin)."""

import re

from .common import logger

# Opsiyonel AI kütüphaneleri
try:
    from groq import Groq as GroqClient
    GROQ_AVAILABLE = True
    logger.info("✅ Groq kütüphanesi yüklendi")
except ImportError:
    GroqClient = None
    GROQ_AVAILABLE = False
    logger.warning("⚠️ Groq kütüphanesi yüklenemedi. 'pip install groq' ile yükleyin.")

try:
    from openai import OpenAI as NimClient
    NIM_AVAILABLE = True
    logger.info("✅ OpenAI (NVIDIA NIM) kütüphanesi yüklendi")
except ImportError:
    NimClient = None
    NIM_AVAILABLE = False
    logger.warning("⚠️ OpenAI kütüphanesi bulunamadı. 'pip install openai' ile yükleyin.")

try:
    import cohere
    COHERE_AVAILABLE = True
    logger.info("✅ Cohere kütüphanesi yüklendi")
except ImportError:
    cohere = None
    COHERE_AVAILABLE = False
    logger.warning("⚠️ Cohere kütüphanesi yüklenemedi. 'pip install cohere' ile yükleyin.")

try:
    from ollama import Client as OllamaClient
    OLLAMA_LIB_AVAILABLE = True
    logger.info("✅ Ollama Python kütüphanesi yüklendi")
except ImportError:
    OllamaClient = None
    OLLAMA_LIB_AVAILABLE = False
    logger.warning("⚠️ Ollama Python kütüphanesi bulunamadı. 'pip install ollama' ile yükleyin.")


class ProviderClientsMixin:
    PROVIDER_LABELS = {
        "ollama": "Ollama",
        "cohere": "Cohere",
        "groq": "Groq",
        "nim": "NVIDIA NIM",
    }

    # Sağlayıcı yedekleme sırası: aktif sağlayıcı yok/başarısız olursa bu sıra denenir
    PROVIDER_FALLBACK_ORDER = ("ollama", "cohere", "groq", "nim")

    # Aktif sağlayıcı hazır değilse başlangıçta denenecek sağlayıcılar
    PROVIDER_FALLBACK_PREFERENCE = {
        "ollama": ("cohere", "groq", "nim"),
        "cohere": ("ollama", "groq"),
        "groq": ("ollama", "cohere", "nim"),
        "nim": ("ollama", "groq", "cohere"),
    }

    # Model adı → api_keys.toml anahtarı
    PROVIDER_MODEL_KEYS = {
        "ollama": "ollama_model",
        "groq": "groq_model",
        "nim": "nim_model",
        "cohere": "cohere_model",
    }

    PROVIDER_REQUEST_METHODS = {
        "ollama": "_make_ollama_request",
        "cohere": "_make_cohere_request",
        "groq": "_make_groq_request",
        "nim": "_make_nim_request",
    }

    def _init_groq_client(self) -> None:
        try:
            if not self.groq_api_key:
                logger.warning("⚠️ Groq API key tanımlanmamış")
                return
            if not GROQ_AVAILABLE:
                logger.warning("⚠️ Groq kütüphanesi yüklü değil")
                return

            cleaned_key = self.groq_api_key.strip()
            if len(cleaned_key) < 30:
                logger.warning(f"⚠️ Groq key çok kısa: {len(cleaned_key)} karakter")

            self.groq_client = GroqClient(api_key=cleaned_key)
            logger.info(f"✅ Groq client hazır - Model: {self.groq_model}")
        except (ImportError, ConnectionError, ValueError) as e:
            logger.error(f"Groq API başlatma hatası: {type(e).__name__}: {e}")
            self.groq_client = None

    def _init_cohere_client(self) -> None:
        try:
            if not self.cohere_api_key:
                logger.warning("⚠️ Cohere API key tanımlanmamış")
                return
            if not COHERE_AVAILABLE:
                logger.warning("⚠️ Cohere kütüphanesi yüklü değil")
                return

            cleaned_key = self.cohere_api_key.strip()
            if len(cleaned_key) < 30:
                logger.warning(f"⚠️ Cohere key çok kısa: {len(cleaned_key)} karakter")

            self.cohere_client = cohere.Client(cleaned_key)
            logger.info(f"✅ Cohere client hazır - Model: {self.cohere_model}")
        except (ImportError, ConnectionError, ValueError) as e:
            logger.error(f"Cohere API başlatma hatası: {e}", exc_info=True)
            self.cohere_client = None

    def _init_nim_client(self) -> None:
        """NVIDIA NIM client - OpenAI API uyumlu"""
        try:
            if not self.nim_api_key:
                logger.warning("⚠️ NVIDIA NIM API key tanımlanmamış")
                return
            if not NIM_AVAILABLE:
                logger.warning("⚠️ OpenAI kütüphanesi yüklü değil")
                return

            cleaned_key = self.nim_api_key.strip()
            if len(cleaned_key) < 10:
                logger.warning(f"⚠️ NIM key çok kısa: {len(cleaned_key)} karakter")

            # NVIDIA NIM, OpenAI uyumlu endpoint kullanır
            self.nim_client = NimClient(
                api_key=cleaned_key,
                base_url="https://integrate.api.nvidia.com/v1",
            )
            logger.info(f"✅ NVIDIA NIM client hazır - Model: {self.nim_model}")
        except (ImportError, ConnectionError, ValueError) as e:
            logger.error(f"NIM API başlatma hatası: {type(e).__name__}: {e}")
            self.nim_client = None

    def _init_ollama_client(self) -> None:
        """Ollama Cloud API client initialization - native ollama kütüphanesi kullanır"""
        try:
            if not self.ollama_api_key:
                logger.warning("⚠️ Ollama API key tanımlanmamış")
                return

            if OLLAMA_LIB_AVAILABLE and OllamaClient:
                self.ollama_client = OllamaClient(
                    host="https://ollama.com",
                    headers={"Authorization": "Bearer " + self.ollama_api_key},
                )
                logger.info(f"✅ Ollama Cloud client hazır (native lib) - Model: {self.ollama_model}")
            else:
                # Fallback: HTTP API dict
                logger.warning("⚠️ Native ollama kütüphanesi yok, HTTP fallback kullanılıyor")
                self.ollama_client = {
                    "api_key": self.ollama_api_key,
                    "host": "https://ollama.com",
                    "mode": "cloud_http",
                }
                logger.info(f"✅ Ollama Cloud client hazır (HTTP fallback) - Model: {self.ollama_model}")
        except (ImportError, ConnectionError, ValueError) as e:
            logger.error(f"Ollama API başlatma hatası: {e}", exc_info=True)
            self.ollama_client = None

    def set_api_key(self, api_key: str, provider: str = None) -> bool:
        """API key'i güncelle ve ilgili client'ı yeniden başlat.

        Args:
            api_key:  Yeni API key (boş string reddedilir)
            provider: 'ollama' | 'cohere' | 'groq' | 'nim' — None ise client_preference kullanılır

        Returns:
            True  → client başarıyla başlatıldı
            False → geçersiz key veya başlatma hatası
        """
        if not api_key or not api_key.strip():
            logger.warning("set_api_key: boş key reddedildi")
            return False

        provider = (provider or self.client_preference or "ollama").lower()
        config = {
            "ollama": ("ollama_api_key", "_init_ollama_client", "ollama_client"),
            "cohere": ("cohere_api_key", "_init_cohere_client", "cohere_client"),
            "groq": ("groq_api_key", "_init_groq_client", "groq_client"),
            "nim": ("nim_api_key", "_init_nim_client", "nim_client"),
        }.get(provider)
        if not config:
            logger.error(f"set_api_key: bilinmeyen provider '{provider}'")
            return False

        key_attr, init_method, client_attr = config
        try:
            setattr(self, key_attr, api_key.strip())
            getattr(self, init_method)()
            ok = getattr(self, client_attr) is not None
        except (ValueError, TypeError, AttributeError) as e:
            logger.error(f"set_api_key hatası: {e}", exc_info=True)
            return False

        if ok:
            logger.info(f"✅ set_api_key provider={provider} ok=True")
        else:
            logger.warning(f"⚠️ set_api_key provider={provider} ok=False")
        return ok

    # Ollama Cloud'un emekliye ayırdığı modeller ve yerine geçen modeller.
    # Kaynak: API'nin 410 Gone yanıtları (örn. "cogito-2.1:671b was retired...").
    OLLAMA_RETIRED_MODEL_REPLACEMENTS = {
        "cogito-2.1:671b-cloud": "glm-5.3-flash:cloud",
        "cogito-2.1:671b": "glm-5.3-flash:cloud",
    }

    @staticmethod
    def _normalize_model_name(name: str) -> str:
        """Model adlarını karşılaştırma için normalize eder.

        Ollama Cloud modelleri ':cloud' / '-cloud' ekleriyle yazılır; API hata
        metninde bu ek genellikle düşer, bu yüzden eki yok sayarız.
        """
        normalized = (name or "").strip().lower()
        for suffix in (":cloud", "-cloud"):
            if normalized.endswith(suffix):
                normalized = normalized[: -len(suffix)]
        return normalized

    @classmethod
    def _parse_retired_ollama_model(cls, error_text: str) -> str:
        """Hata metninden emekliye ayrılmış Ollama model adını çıkarır."""
        for model in cls.OLLAMA_RETIRED_MODEL_REPLACEMENTS:
            if model in error_text:
                return model
        match = re.search(r"([A-Za-z0-9_.:-]+:\S+) was retired", error_text)
        if match:
            return match.group(1)
        return ""

    def _migrate_retired_ollama_model(self, exc) -> bool:
        """Emekliye ayrılmış Ollama modelini güncel modelle değiştirir ve kalıcı kaydeder.

        Returns:
            True  → model değiştirildi, istek yeni modelle tekrarlanabilir
            False → bu hata model emekliliği değil, işlem yapılmadı
        """
        try:
            status_code = getattr(exc, "status_code", None)
            error_text = str(getattr(exc, "error", None) or exc)
            if status_code not in (410, 404) and "retired" not in error_text.lower():
                return False

            retired_model = self._parse_retired_ollama_model(error_text)
            if not retired_model:
                return False

            # Önce bilinen eşleşme, yoksa API'nin önerdiği model ("Try X.")
            replacement = self.OLLAMA_RETIRED_MODEL_REPLACEMENTS.get(retired_model)
            if not replacement:
                replacement = self._resolve_model_replacement("ollama", exc)
            if not replacement:
                logger.warning(
                    f"⚠️ Ollama modeli emekliye ayrılmış: {retired_model} "
                    "(örnek yok, elle güncelleyin)"
                )
                return False

            current = self._normalize_model_name(self.ollama_model)
            retired_norm = self._normalize_model_name(retired_model)
            replacement_norm = self._normalize_model_name(replacement)
            if current and current not in (retired_norm, replacement_norm):
                return False

            logger.warning(
                f"♻️ Ollama modeli emekliye ayrılmış: {retired_model} → {replacement}"
            )
            self.ollama_model = replacement

            # Kalıcı kaydet — bir daha aynı hatayla karşılaşılmasın
            try:
                self.api_keys = self.load_api_keys()
                self.api_keys["ollama_model"] = replacement
                self.save_api_keys(self.api_keys)
            except (OSError, ValueError, TypeError) as e:
                logger.error(f"Yeni Ollama modeli kaydedilemedi: {e}", exc_info=True)
            return True
        except (AttributeError, TypeError, ValueError) as e:
            logger.error(f"Ollama model geçişi analiz hatası: {e}", exc_info=True)
            return False

    @staticmethod
    def _is_ai_error_response(response) -> bool:
        """AI'dan hata metni mi geldi (gerçek analiz değil)?"""
        if not response or not isinstance(response, str):
            return False
        text = response.strip()
        return (
            text.startswith("❌")
            or text.startswith("AI isteği")
            or "sağlayıcısı desteklenmiyor" in text
            or "client aktif değil" in text
        )

    @staticmethod
    def _is_model_error(exc) -> bool:
        """Hata, model adından kaynaklanıyor mu (404/410/model_not_found)?"""
        status_code = getattr(exc, "status_code", None)
        text = str(exc).lower()
        return (
            status_code in (404, 410)
            or "model_not_found" in text
            or "does not exist" in text
            or "was retired" in text
            or "no such model" in text
            or "error code: 404" in text
            or "error code: 410" in text
        )

    @staticmethod
    def _ollama_response_text(response) -> str:
        """Ollama yanıtından metin içeriğini çıkarır (nesne veya dict)."""
        content = getattr(response, "message", None)
        if content is not None:
            return (getattr(content, "content", None) or str(content)).strip()
        if isinstance(response, dict):
            return ((response.get("message") or {}).get("content") or "").strip()
        if response is not None:
            logger.error(f"Beklenmeyen Ollama yanıt tipi: {type(response)}")
        return ""

    def _persist_provider_model(self, provider: str, model: str) -> None:
        """Seçilen modeli api_keys.toml dosyasına kalıcı olarak yazar."""
        key = self.PROVIDER_MODEL_KEYS.get(provider)
        if not key or not model:
            return
        try:
            self.api_keys = self.load_api_keys()
            self.api_keys[key] = model
            self.save_api_keys(self.api_keys)
            logger.info(f"💾 {provider.upper()} modeli kaydedildi: {model}")
        except (OSError, ValueError, TypeError) as e:
            logger.error(f"{provider.upper()} modeli kaydedilemedi: {e}", exc_info=True)

    @staticmethod
    def _extract_model_ids(models) -> list:
        """OpenAI/Groq uyumlu model listesi çıktısından model kimliklerini toplar."""
        data = getattr(models, "data", None)
        if data is None and isinstance(models, dict):
            data = models.get("data")
        ids = []
        for item in data or []:
            model_id = getattr(item, "id", None)
            if model_id is None and isinstance(item, dict):
                model_id = item.get("id")
            if model_id:
                ids.append(str(model_id))
        return ids

    # Sohbet dışı modeller (görsel/ses/embedding) otomatik seçilmez
    NON_CHAT_MODEL_MARKERS = (
        "whisper", "guard", "moderation", "embed", "tts", "speech", "audio",
    )

    @classmethod
    def _filter_chat_models(cls, model_ids: list) -> list:
        """Sadece sohbet (chat) için uygun model kimliklerini bırakır."""
        return [
            model_id for model_id in model_ids
            if not any(marker in model_id.lower() for marker in cls.NON_CHAT_MODEL_MARKERS)
        ]

    def _discover_chat_models(self, client, provider: str) -> list:
        """Sağlayıcı hesabındaki sohbet modeli kimliklerini döndürür."""
        if not client:
            return []
        label = "NIM" if provider == "nim" else provider.capitalize()
        try:
            ids = self._extract_model_ids(client.models.list())
        except Exception as e:
            logger.error(f"{label} model listesi alınamadı: {e}", exc_info=True)
            return []
        return self._filter_chat_models(ids)

    def _discover_groq_model(self) -> str:
        """Groq hesabında kullanılabilir bir sohbet modeli bulur."""
        ids = self._discover_chat_models(self.groq_client, "groq")
        if not ids:
            return ""
        for preferred in ("llama-3.1-8b-instant", "llama-3.3-70b-versatile", "llama3-8b-8192"):
            for model_id in ids:
                if preferred in model_id:
                    return model_id
        llama_ids = [m for m in ids if "llama" in m.lower()]
        return (llama_ids or ids)[0]

    def _discover_nim_model(self) -> str:
        """NVIDIA NIM'de kullanılabilir bir model bulur."""
        ids = self._discover_chat_models(self.nim_client, "nim")
        for keyword in ("nemotron", "llama-3.3", "llama-3.1", "llama", "instruct"):
            for model_id in ids:
                if keyword in model_id.lower():
                    return model_id
        return ids[0] if ids else ""

    def _discover_ollama_model(self) -> str:
        """Ollama Cloud'da kullanılabilir bir model bulur."""
        client = self.ollama_client
        if not client or isinstance(client, dict):
            return ""
        try:
            listing = client.list()
            models = getattr(listing, "models", None)
            if models is None and isinstance(listing, dict):
                models = listing.get("models")
            ids = []
            for item in models or []:
                model_id = getattr(item, "model", None) or getattr(item, "name", None)
                if model_id is None and isinstance(item, dict):
                    model_id = item.get("model") or item.get("name")
                if model_id:
                    ids.append(str(model_id))
        except Exception as e:
            logger.debug(f"Ollama model listesi alınamadı: {e}")
            return ""
        if not ids:
            return ""
        cloud_ids = [m for m in ids if "cloud" in m.lower()]
        return (cloud_ids or ids)[0]

    def _resolve_model_replacement(self, provider: str, exc) -> str:
        """Model hatasına göre çalışan yeni bir model adı çözer."""
        error_text = str(getattr(exc, "error", None) or exc)

        if provider == "ollama":
            # API'nin önerdiği modeli kullan: "... Try glm-5.3-flash:cloud."
            match = re.search(r"[Tt]ry\s+([A-Za-z0-9_.:/-]+)", error_text)
            if match:
                suggested = match.group(1).strip().rstrip(".,")
                if suggested and suggested != self.ollama_model:
                    return suggested
            retired = self._parse_retired_ollama_model(error_text)
            replacement = self.OLLAMA_RETIRED_MODEL_REPLACEMENTS.get(retired)
            if replacement:
                return replacement
            return self._discover_ollama_model()

        if provider == "groq":
            return self._discover_groq_model()
        if provider == "nim":
            return self._discover_nim_model()
        return ""

    def _provider_client(self, provider: str):
        """Sağlayıcı adına karşılık gelen client nesnesini döndürür."""
        return getattr(self, f"{provider}_client", None)

    def _provider_request_order(self) -> list:
        """Client'ı hazır sağlayıcıları sıralı döndürür; aktif sağlayıcı başa alınır."""
        order = [
            provider for provider in self.PROVIDER_FALLBACK_ORDER
            if self._provider_client(provider)
        ]
        preference = (self.client_preference or "").lower()
        if preference in order:
            order.remove(preference)
            order.insert(0, preference)
        return order

    def _dispatch_provider_request(
        self, provider, prompt, max_tokens, temperature, timeout, system
    ):
        """İlgili sağlayıcının istek metodunu çağırır."""
        method_name = self.PROVIDER_REQUEST_METHODS.get(provider)
        if not method_name:
            return None
        return getattr(self, method_name)(
            prompt, max_tokens, temperature, timeout, system
        )
