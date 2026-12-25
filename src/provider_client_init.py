"""Kelime Öğren - AI sağlayıcı istemci başlatma (mixin)."""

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


class ProviderClientInitMixin:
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
