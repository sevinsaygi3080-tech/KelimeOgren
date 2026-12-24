"""Kelime Öğren - yapay zeka sağlayıcıları."""

import logging
import os
import random
import re
import time

import requests
from tenacity import retry, retry_if_exception_type, stop_after_attempt, wait_exponential

try:
    import tomllib as tomli
except ImportError:
    import tomli

from .ai_format_engine import AIFormatEngine
from .analysis import AnalysisValidator, _spacy_helper
from .common import (
    _get_zeyrek_analyzer,
    _validate_chunks_language_impl,
    _zeyrek_analyze_word,
    data_path,
    logger,
)
from .prompts_v99 import (
    SYSTEM_PROMPT,
    build_analysis_prompt,
    build_core_meaning_prompt,
    build_paragraph_context_prompt,
    build_retry_prompt,
)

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

try:
    from wordfreq import zipf_frequency
    WORDFREQ_AVAILABLE = True
except ImportError:
    zipf_frequency = None
    WORDFREQ_AVAILABLE = False

class AIAssistant:
    """AI asistanı Groq, Cohere ve Ollama Cloud API ile kelime analizleri yapar"""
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
        self.provider = self.client_preference  # "ollama", "cohere" veya "groq"

        self.active_client_for_last_request = None

        # ✅ Harici dosyadan API key'leri ve ayarları yükle
        self.api_keys = self.load_api_keys()

        # ✅ API key'leri temizle (data/user/api_keys.toml'dan okunur)
        self.groq_api_key = self.api_keys.get("groq", "").strip()
        self.cohere_api_key = self.api_keys.get("cohere", "").strip()
        self.ollama_api_key = self.api_keys.get("ollama_key", "").strip()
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
        available_clients = []
        if self.groq_client:
            available_clients.append("Groq")
        if self.cohere_client:
            available_clients.append("Cohere")
        if self.ollama_client:
            available_clients.append("Ollama")
        if self.nim_client:
            available_clients.append("NVIDIA NIM")

        if available_clients:
            logger.info(f"✅ Hazır AI sağlayıcılar: {', '.join(available_clients)}")

            # Otomatik geçiş
            if self.client_preference == "ollama" and not self.ollama_client:
                if self.groq_client:
                    self.client_preference = "groq"
                    self.provider = "groq"  # senkronize et
                    logger.info("🔄 Ollama hazır değil, Groq'a otomatik geçildi")
                elif self.cohere_client:
                    self.client_preference = "cohere"
                    self.provider = "cohere"  # senkronize et
                    logger.info("🔄 Ollama hazır değil, Cohere'ye otomatik geçildi")
                elif self.nim_client:
                    self.client_preference = "nim"
                    self.provider = "nim"  # senkronize et
                    logger.info("🔄 Ollama hazır değil, NVIDIA NIM'e otomatik geçildi")
            elif self.client_preference == "cohere" and not self.cohere_client:
                if self.groq_client:
                    self.client_preference = "groq"
                    self.provider = "groq"  # senkronize et
                    logger.info("🔄 Cohere hazır değil, Groq'a otomatik geçildi")
                elif self.ollama_client:
                    self.client_preference = "ollama"
                    self.provider = "ollama"  # senkronize et
                    logger.info("🔄 Cohere hazır değil, Ollama'ya otomatik geçildi")
            elif self.client_preference == "groq" and not self.groq_client:
                if self.cohere_client:
                    self.client_preference = "cohere"
                    self.provider = "cohere"  # senkronize et
                    logger.info("🔄 Groq hazır değil, Cohere'ye otomatik geçildi")
                elif self.ollama_client:
                    self.client_preference = "ollama"
                    self.provider = "ollama"  # senkronize et
                    logger.info("🔄 Groq hazır değil, Ollama'ya otomatik geçildi")
                elif self.nim_client:
                    self.client_preference = "nim"
                    self.provider = "nim"  # senkronize et
                    logger.info("🔄 Groq hazır değil, NVIDIA NIM'e otomatik geçildi")

            logger.info(f"📝 Aktif sağlayıcı: {self.client_preference.upper()}")

            if self.client_preference == "groq":
                logger.info(f"🔧 Groq Model: {self.groq_model}")
            elif self.client_preference == "cohere":
                logger.info(f"🔧 Cohere Model: {self.cohere_model}")
            elif self.client_preference == "ollama":
                logger.info(f"🔧 Ollama Model: {self.ollama_model}")
            elif self.client_preference == "nim":
                logger.info(f"🔧 NIM Model: {self.nim_model}")
        else:
            logger.error("❌ Hiçbir AI sağlayıcı başlatılamadı!")

    def has_available_provider(self) -> bool:
        """En az bir AI sağlayıcısı hazır mı? (Çevrimdışı mod kontrolü için)"""
        return bool(
            getattr(self, "groq_client", None)
            or getattr(self, "cohere_client", None)
            or getattr(self, "ollama_client", None)
            or getattr(self, "nim_client", None)
        )

    def _validate_provider_model_compatibility(self) -> bool:
        """Sağlayıcı ve model uyumluluğunu kontrol et - sabit modeller"""
        if self.client_preference == "ollama" and not self.ollama_client:
            if self.cohere_client:
                self.client_preference = "cohere"
                self.provider = "cohere"  # senkronize et
                logger.info("🔄 Ollama hazır değil, Cohere'ye otomatik geçildi")
                return True
        elif self.client_preference == "cohere" and not self.cohere_client:
            if self.ollama_client:
                self.client_preference = "ollama"
                self.provider = "ollama"  # senkronize et
                logger.info("🔄 Cohere hazır değil, Ollama'ya otomatik geçildi")
                return True
        elif self.client_preference == "groq" and not self.groq_client:
            if self.ollama_client:
                self.client_preference = "ollama"
                self.provider = "ollama"
                logger.info("🔄 Groq hazır değil, Ollama'ya otomatik geçildi")
                return True
            if self.cohere_client:
                self.client_preference = "cohere"
                self.provider = "cohere"
                logger.info("🔄 Groq hazır değil, Cohere'ye otomatik geçildi")
                return True
            if self.nim_client:
                self.client_preference = "nim"
                self.provider = "nim"
                logger.info("🔄 Groq hazır değil, NVIDIA NIM'e otomatik geçildi")
                return True
        elif self.client_preference == "nim" and not self.nim_client:
            if self.ollama_client:
                self.client_preference = "ollama"
                self.provider = "ollama"
                logger.info("🔄 NIM hazır değil, Ollama'ya otomatik geçildi")
                return True
            if self.groq_client:
                self.client_preference = "groq"
                self.provider = "groq"
                logger.info("🔄 NIM hazır değil, Groq'a otomatik geçildi")
                return True
            if self.cohere_client:
                self.client_preference = "cohere"
                self.provider = "cohere"
                logger.info("🔄 NIM hazır değil, Cohere'ye otomatik geçildi")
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
        
        JSON-TOML: Sadece TOML formatı kullanılır, JSON desteği kaldırıldı.
        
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
        # JSON-TOML: Sadece TOML kullanılır
        toml_path = data_path("api_keys.toml")
        
        try:
            if os.path.exists(toml_path):
                try:
                    import tomllib
                except ImportError:
                    try:
                        import tomli as tomllib
                    except ImportError:
                        logger.error(
                            "TOML okuyucu bulunamadı. "
                            "Python 3.11+ kullanın veya: pip install tomli"
                        )
                        return {}
                with open(toml_path, "rb") as f:
                    toml_data = tomllib.load(f)
                
                # TOML'dan API keys formatına çevir
                api_keys = {
                    "groq": toml_data.get("groq", {}).get("api_key", ""),
                    "groq_model": toml_data.get("groq", {}).get("model", ""),
                    "cohere": toml_data.get("cohere", {}).get("api_key", ""),
                    "ollama_key": toml_data.get("ollama", {}).get("api_key", ""),
                    "cohere_model": toml_data.get("cohere", {}).get("model", "command-a-03-2025"),
                    "ollama_model": toml_data.get("ollama", {}).get("model", "").strip(),
                    "nim": toml_data.get("nim", {}).get("api_key", ""),
                    "nim_model": toml_data.get("nim", {}).get("model", ""),
                    "max_tokens": toml_data.get("settings", {}).get("max_tokens", 2048),
                    "temperature": toml_data.get("settings", {}).get("temperature", 0.3)
                }
                logger.info(f"✅ API key dosyası yüklendi (TOML): {toml_path}")
                return api_keys
            else:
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
"""
                os.makedirs(os.path.dirname(toml_path), exist_ok=True)
                with open(toml_path, "w", encoding="utf-8") as f:
                    f.write(template)
                logger.warning(
                    f"⚠️ API key dosyası bulunamadı, TOML şablonu oluşturuldu: {toml_path}\n"
                    "  Lütfen 'data/user/api_keys.toml' dosyasına key'lerinizi girin."
                )
                return {}
        except (OSError, PermissionError) as e:
            logger.error(f"❌ API key dosyası erişim hatası: {e}")
            return {}
        except (tomli.TOMLDecodeError, ValueError, TypeError) as e:
            logger.error(f"❌ API key'leri yüklenemedi (parse hatası): {e}", exc_info=True)
            return {}

    def save_api_keys(self, api_keys: dict) -> bool:
        """API key'leri data/user/api_keys.toml dosyasına kaydet.
        
        JSON-TOML: Sadece TOML formatı kullanılır, JSON desteği kaldırıldı.
        
        Args:
            api_keys: Kaydedilecek API key'ler ve ayarlar
            
        Returns:
            True → başarıyla kaydedildi
            False → hata oluştu
        """
        toml_path = data_path("api_keys.toml")
        try:
            import tomli_w
            os.makedirs(os.path.dirname(toml_path), exist_ok=True)
            
            # API keys formatından TOML formatına çevir
            toml_data = {
                "groq": {
                    "api_key": api_keys.get("groq", ""),
                    "model": api_keys.get("groq_model", "").strip() or "llama-3.1-8b-instant"
                },
                "cohere": {
                    "api_key": api_keys.get("cohere", ""),
                    "model": api_keys.get("cohere_model", "command-a-03-2025")
                },
                "ollama": {
                    "api_key": api_keys.get("ollama_key", ""),
                    "model": api_keys.get("ollama_model", "").strip()
                },
                "nim": {
                    "api_key": api_keys.get("nim", ""),
                    "model": api_keys.get("nim_model", "").strip() or "meta/llama-3.1-8b-instruct"
                },
                "settings": {
                    "max_tokens": api_keys.get("max_tokens", 2048),
                    "temperature": api_keys.get("temperature", 0.3)
                }
            }
            
            with open(toml_path, "wb") as f:
                tomli_w.dump(toml_data, f)
            logger.info(f"✅ API key'leri kaydedildi (TOML): {toml_path}")
            return True
        except (OSError, PermissionError) as e:
            logger.error(f"❌ API key dosyası yazma hatası: {e}")
            return False
        except (tomli.TOMLDecodeError, ValueError, TypeError) as e:
            logger.error(f"❌ API key'leri kaydedilemedi (parse hatası): {e}", exc_info=True)
            return False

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
            
            # ✅ DÜZELTME: Key temizleme eklendi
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
            # Varsayılan endpoint: https://integrate.api.nvidia.com/v1
            self.nim_client = NimClient(
                api_key=cleaned_key,
                base_url="https://integrate.api.nvidia.com/v1"
            )
            logger.info(f"✅ NVIDIA NIM client hazır - Model: {self.nim_model}")
        except (ImportError, ConnectionError, ValueError) as e:
            logger.error(f"NIM API başlatma hatası: {type(e).__name__}: {e}")
            self.nim_client = None

    def set_api_key(self, api_key: str, provider: str = None) -> bool:
        """API key'i güncelle ve ilgili client'ı yeniden başlat.

        Args:
            api_key:  Yeni API key (boş string reddedilir)
            provider: 'ollama' | 'cohere' — None ise client_preference kullanılır

        Returns:
            True  → client başarıyla başlatıldı
            False → geçersiz key veya başlatma hatası
        """
        if not api_key or not api_key.strip():
            logger.warning("set_api_key: boş key reddedildi")
            return False

        provider = (provider or self.client_preference or 'ollama').lower()

        try:
            if provider == 'ollama':
                self.ollama_api_key = api_key.strip()
                self._init_ollama_client()
                ok = self.ollama_client is not None

            elif provider == 'cohere':
                self.cohere_api_key = api_key.strip()
                self._init_cohere_client()
                ok = self.cohere_client is not None

            elif provider == 'groq':
                self.groq_api_key = api_key.strip()
                self._init_groq_client()
                ok = self.groq_client is not None

            elif provider == 'nim':
                self.nim_api_key = api_key.strip()
                self._init_nim_client()
                ok = self.nim_client is not None

            else:
                logger.error(f"set_api_key: bilinmeyen provider '{provider}'")
                return False

            level = logging.INFO if ok else logging.WARNING
            logger.log(level,
                       f"{'✅' if ok else '⚠️'} set_api_key "
                       f"provider={provider} ok={ok}")
            return ok

        except (ValueError, TypeError, AttributeError) as e:
            logger.error(f"set_api_key hatası: {e}", exc_info=True)
            return False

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

        Args:
            exc: API'ın döndürdüğü hata nesnesi (status 410/404 veya 'retired' içeren mesaj)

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
                    f"(örnek yok, elle güncelleyin)"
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

    def _init_ollama_client(self) -> None:
        """Ollama Cloud API client initialization - native ollama kütüphanesi kullanır"""
        try:
            if not self.ollama_api_key:
                logger.warning("⚠️ Ollama API key tanımlanmamış")
                return
            
            if OLLAMA_LIB_AVAILABLE and OllamaClient:
                # ✅ Native ollama Python kütüphanesi ile Cloud API
                self.ollama_client = OllamaClient(
                    host="https://ollama.com",
                    headers={"Authorization": "Bearer " + self.ollama_api_key}
                )
                logger.info(f"✅ Ollama Cloud client hazır (native lib) - Model: {self.ollama_model}")
            else:
                # Fallback: HTTP API dict
                logger.warning("⚠️ Native ollama kütüphanesi yok, HTTP fallback kullanılıyor")
                self.ollama_client = {
                    "api_key": self.ollama_api_key,
                    "host": "https://ollama.com",
                    "mode": "cloud_http"
                }
                logger.info(f"✅ Ollama Cloud client hazır (HTTP fallback) - Model: {self.ollama_model}")
        except (ImportError, ConnectionError, ValueError) as e:
            logger.error(f"Ollama API başlatma hatası: {e}", exc_info=True)
            self.ollama_client = None

    # Sağlayıcı yedekleme sırası: aktif sağlayıcı yok/başarısız olursa bu sıra denenir
    PROVIDER_FALLBACK_ORDER = ("ollama", "cohere", "groq", "nim")

    # Model adı → api_keys.toml anahtarı
    PROVIDER_MODEL_KEYS = {
        "ollama": "ollama_model",
        "groq": "groq_model",
        "nim": "nim_model",
        "cohere": "cohere_model",
    }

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
        # 402 (payment/credits required) → model hatası değil, kredi/abonman sorunu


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
        ids = []
        data = getattr(models, "data", None)
        if data is None and isinstance(models, dict):
            data = models.get("data")
        for item in data or []:
            model_id = getattr(item, "id", None)
            if model_id is None and isinstance(item, dict):
                model_id = item.get("id")
            if model_id:
                ids.append(str(model_id))
        return ids

    # Sohbet dışı modeller (görsel/ses/embedding) otomatik seçilmez
    NON_CHAT_MODEL_MARKERS = (
        "whisper", "guard", "moderation", "embed", "tts", "speech",
        "audio", "whisper-large", "distil-whisper",
    )

    @classmethod
    def _filter_chat_models(cls, model_ids: list) -> list:
        """Sadece sohbet (chat) için uygun model kimliklerini bırakır."""
        return [
            model_id for model_id in model_ids
            if not any(marker in model_id.lower() for marker in cls.NON_CHAT_MODEL_MARKERS)
        ]

    def _discover_groq_model(self) -> str:
        """Groq hesabında kullanılabilir bir sohbet modeli bulur."""
        if not self.groq_client:
            return ""
        try:
            ids = self._extract_model_ids(self.groq_client.models.list())
        except Exception as e:
            logger.error(f"Groq model listesi alınamadı: {e}", exc_info=True)
            return ""
        ids = self._filter_chat_models(ids)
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
        if not self.nim_client:
            return ""
        try:
            ids = self._extract_model_ids(self.nim_client.models.list())
        except Exception as e:
            logger.error(f"NIM model listesi alınamadı: {e}", exc_info=True)
            return ""
        ids = self._filter_chat_models(ids)
        if not ids:
            return ""
        for keyword in ("nemotron", "llama-3.3", "llama-3.1", "llama", "instruct"):
            for model_id in ids:
                if keyword in model_id.lower():
                    return model_id
        return ids[0]

    def _discover_ollama_model(self) -> str:
        """Ollama Cloud'da kullanılabilir bir model bulur."""
        client = self.ollama_client
        if not client:
            return ""
        try:
            if isinstance(client, dict):
                return ""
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
            if not ids:
                return ""
            cloud_ids = [m for m in ids if "cloud" in m.lower()]
            return (cloud_ids or ids)[0]
        except Exception as e:
            logger.debug(f"Ollama model listesi alınamadı: {e}")
            return ""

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
        return {
            "ollama": self.ollama_client,
            "cohere": self.cohere_client,
            "groq": self.groq_client,
            "nim": self.nim_client,
        }.get(provider)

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
        if provider == "ollama":
            return self._make_ollama_request(prompt, max_tokens, temperature, timeout, system)
        if provider == "cohere":
            return self._make_cohere_request(prompt, max_tokens, temperature, timeout, system)
        if provider == "groq":
            return self._make_groq_request(prompt, max_tokens, temperature, timeout, system)
        if provider == "nim":
            return self._make_nim_request(prompt, max_tokens, temperature, timeout, system)
        return None

    def make_request(self, prompt, max_tokens=None, temperature=None, timeout=None, system=None) -> str:
        """AI isteği gönderir; aktif sağlayıcı yoksa veya hata verirse
        hazır diğer sağlayıcılara otomatik olarak yedeklenir."""
        if not self.client_preference:
            return "AI sağlayıcısı seçilmemiş."

        # Desteklenmeyen provider → erken dön, try bloğuna girme
        if self.client_preference not in ('ollama', 'cohere', 'groq', 'nim'):
            return (
                f"{self.client_preference.upper()} sağlayıcısı desteklenmiyor. "
                "Sadece Ollama, Cohere, Groq ve NVIDIA NIM kullanın."
            )

        requested_provider = (self.client_preference or "").lower()

        # Aktif sağlayıcı yoksa bile hazır diğer sağlayıcılar denenir
        candidates = self._provider_request_order()
        if not candidates:
            return (
                f"❌ {requested_provider.upper() or 'AI'} client aktif değil ve "
                "yedeklenebilecek başka sağlayıcı da yok. "
                "Lütfen en az bir API key girin."
            )
        if requested_provider not in candidates:
            logger.warning(
                f"⚠️ {requested_provider.upper()} client'ı hazır değil, "
                f"yedek sağlayıcılar deneniyor: {', '.join(candidates)}"
            )

        max_tokens = max_tokens if max_tokens is not None else self.max_tokens
        temperature = temperature if temperature is not None else self.temperature

        elapsed = time.time() - self.last_request_time
        if elapsed < self.request_delay:
            time.sleep(self.request_delay - elapsed)
        self.last_request_time = time.time()

        last_error = ""
        for provider in candidates:
            if provider != requested_provider:
                logger.warning(
                    f"🔄 {requested_provider.upper()} devre dışı, {provider.upper()} deneniyor"
                )
                self.client_preference = provider
                self.provider = provider
                requested_provider = provider

            try:
                response = self._dispatch_provider_request(
                    provider, prompt, max_tokens, temperature, timeout, system
                )
            except requests.exceptions.Timeout as e:
                logger.error(f"make_request timeout [{provider}]: {e}", exc_info=True)
                last_error = f"AI isteği zaman aşımı ({provider.upper()}): {e}"
                continue
            except requests.exceptions.ConnectionError as e:
                logger.error(f"make_request connection error [{provider}]: {e}", exc_info=True)
                last_error = f"AI isteği bağlantı hatası ({provider.upper()}): {e}"
                continue
            except requests.exceptions.HTTPError as e:
                logger.error(f"make_request HTTP error [{provider}]: {e}", exc_info=True)
                last_error = f"AI isteği HTTP hatası ({provider.upper()}): {e}"
                continue
            except (ValueError, AttributeError, TypeError) as e:
                logger.error(f"make_request hatası [{provider}]: {e}", exc_info=True)
                last_error = f"AI isteği başarısız ({provider.upper()}): {e}"
                continue
            except Exception as e:
                # Sağlayıcı SDK hataları (openai.APIStatusError, groq.NotFoundError,
                # ollama.ResponseError vb.) de yedek sağlayıcıya geçişi tetiklemeli.
                logger.error(f"make_request sağlayıcı hatası [{provider}]: {e}", exc_info=True)
                last_error = f"AI isteği başarısız ({provider.upper()}): {e}"
                continue

            if response and str(response).strip():
                return response

            last_error = f"❌ {provider.upper()} yanıt alınamadı."

        return last_error or "❌ Hiçbir AI sağlayıcısı yanıt vermedi."


    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=4, max=10),
        retry=retry_if_exception_type(
            tuple(
                [
                    requests.exceptions.Timeout,
                    requests.exceptions.ConnectionError,
                    requests.exceptions.HTTPError,
                ] + ([cohere.TooManyRequestsError] if COHERE_AVAILABLE else [])
            )
        )
    )
    def _make_cohere_request(self, prompt, max_tokens, temperature, timeout=None, system=None) -> str:
        try:
            if not self.cohere_client:
                return None
            # Use provided system prompt or fallback to default
            preamble = system if system else 'Sen bir İngilizce kelime analiz asistanısın. Yanıtların SADECE geçerli TOML formatında olmalı. Hiçbir açıklama, markdown veya ek metin ekleme. Türkçe açıklama istendiğinde TÜRKÇE yanıt ver.'
            response = self.cohere_client.chat(
                model=self.cohere_model,
                message=prompt,
                preamble=preamble,
                max_tokens=max_tokens,
                temperature=temperature,
            )
            raw_text = response.text.strip()

            # Minimum uzunluk kontrolü
            if len(raw_text) < 100 and ("Tablo:" in prompt or "Format:" in prompt):
                return "Cohere yanıtı eksik geldi. Lütfen sağlayıcıyı değiştirin veya tekrar deneyin."

            return raw_text
        except (ConnectionError, TimeoutError, ValueError) as e:
            logger.error(f"Cohere istek hatası: {e}", exc_info=True)
            raise

    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=4, max=10),
        retry=retry_if_exception_type((
            requests.exceptions.Timeout,
            requests.exceptions.ConnectionError,
            requests.exceptions.HTTPError,
        ))
    )
    def _make_groq_request(self, prompt, max_tokens, temperature, timeout=None, system=None,
                           allow_model_fix: bool = True) -> str:
        try:
            if not self.groq_client:
                return None
            # Use provided system prompt or fallback to default
            system_content = system if system else 'Sen bir İngilizce kelime analiz asistanısın. Yanıtların SADECE geçerli TOML formatında olmalı. Hiçbir açıklama, markdown veya ek metin ekleme. Türkçe açıklama istendiğinde TÜRKÇE yanıt ver.'
            try:
                response = self.groq_client.chat.completions.create(
                    model=self.groq_model,
                    messages=[
                        {
                            'role': 'system',
                            'content': system_content
                        },
                        {'role': 'user', 'content': prompt}
                    ],
                    max_tokens=max_tokens,
                    temperature=temperature,
                )
            except Exception as e:
                # Model adı hatalı/emsal edilmiş → çalışan model bul, tekrar dene
                if allow_model_fix and self._is_model_error(e):
                    new_model = self._resolve_model_replacement("groq", e)
                    if new_model:
                        logger.warning(
                            f"♻️ Groq modeli değiştiriliyor: {self.groq_model} → {new_model}"
                        )
                        self.groq_model = new_model
                        self._persist_provider_model("groq", new_model)
                        return self._make_groq_request(
                            prompt, max_tokens, temperature, timeout, system,
                            allow_model_fix=False
                        )
                logger.error(f"Groq API hatası: {e}", exc_info=True)
                raise
            raw_text = response.choices[0].message.content.strip()

            # Minimum uzunluk kontrolü
            if len(raw_text) < 100 and ("Tablo:" in prompt or "Format:" in prompt):
                return "Groq yanıtı eksik geldi. Lütfen sağlayıcıyı değiştirin veya tekrar deneyin."

            return raw_text
        except requests.exceptions.Timeout as e:
            logger.error(f"Groq timeout: {e}")
            raise
        except requests.exceptions.ConnectionError as e:
            logger.error(f"Groq connection error: {e}")
            raise
        except requests.exceptions.HTTPError as e:
            logger.error(f"Groq HTTP error: {e}")
            raise
        except (ConnectionError, TimeoutError, ValueError) as e:
            logger.error(f"Groq istek hatası: {e}", exc_info=True)
            raise

    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=4, max=10),
        retry=retry_if_exception_type((
            requests.exceptions.Timeout,
            requests.exceptions.ConnectionError,
            requests.exceptions.HTTPError,
        ))
    )
    def _make_ollama_request(self, prompt, max_tokens, temperature, timeout=None, system=None,
                             allow_model_migration: bool = True) -> str:
        """Ollama API isteği gönder - native ollama kütüphanesi veya HTTP fallback"""
        try:
            if not self.ollama_client:
                return None
            
            # Use provided system prompt or fallback to default
            system_content = system if system else 'Sen bir İngilizce kelime analiz asistanısın. Yanıtların SADECE geçerli TOML formatında olmalı. Hiçbir açıklama, markdown veya ek metin ekleme. Türkçe açıklama istendiğinde TÜRKÇE yanıt ver.'
            
            # ✅ Native ollama Python kütüphanesi (OllamaClient instance)
            if OLLAMA_LIB_AVAILABLE and hasattr(self.ollama_client, 'chat'):
                messages = [
                    {
                        'role': 'system',
                        'content': system_content
                    },
                    {'role': 'user', 'content': prompt}
                ]
                try:
                    response = self.ollama_client.chat(
                        model=self.ollama_model,
                        messages=messages,
                        options={
                            'temperature': temperature,
                            'num_predict': max_tokens
                        }
                    )
                except Exception as e:
                    # Emekliye ayrılmış model → güncel modele geç, isteği bir kez tekrarla
                    if allow_model_migration and self._migrate_retired_ollama_model(e):
                        return self._make_ollama_request(
                            prompt, max_tokens, temperature, timeout, system,
                            allow_model_migration=False
                        )
                    logger.error(f"Ollama Cloud istek hatası (native): {e}", exc_info=True)
                    raise
                # HATA-K6: Güvenli response erişimi
                if hasattr(response, 'message'):
                    content = response.message
                    raw_text = (content.content if hasattr(content, 'content') else str(content)).strip()
                elif isinstance(response, dict):
                    raw_text = response.get('message', {}).get('content', '').strip()
                else:
                    logger.error(f"Beklenmeyen Ollama yanıt tipi: {type(response)}")
                    raw_text = ""
                if not raw_text:
                    logger.warning("Ollama Cloud yanıtı boş geldi (native lib) - Cohere'ye geçiş yapılıyor")
                    # Otomatik Cohere'ye geç
                    if self.cohere_client:
                        self.client_preference = "cohere"
                        self.provider = "cohere"  # senkronize et
                        logger.info("🔄 Otomatik geçiş: Ollama → Cohere")
                    return None
                logger.info(f"✅ Ollama Cloud yanıtı alındı (native lib): {len(raw_text)} karakter")
                return raw_text
            
            # Fallback: HTTP API (native kütüphane yoksa veya dict client ise)
            import requests as req_lib
            
            if isinstance(self.ollama_client, dict):
                host = self.ollama_client['host']
                api_key = self.ollama_client.get('api_key', '')
            else:
                host = 'https://ollama.com'
                api_key = self.ollama_api_key
            
            # Cloud HTTP format
            url = f"{host}/v1/chat/completions"
            headers = {
                'Authorization': f'Bearer {api_key}',
                'Content-Type': 'application/json'
            }
            data = {
                'model': self.ollama_model,
                'messages': [
                    {
                        'role': 'system',
                        'content': 'Sen bir İngilizce kelime analiz asistanısın. Yanıtların SADECE geçerli TOML formatında olmalı. Hiçbir açıklama, markdown veya ek metin ekleme. Türkçe açıklama istendiğinde TÜRKÇE yanıt ver.'
                    },
                    {'role': 'user', 'content': prompt}
                ],
                'max_tokens': max_tokens,
                'temperature': temperature,
                'stream': False
            }
            
            response = req_lib.post(url, json=data, headers=headers, timeout=120)
            try:
                response.raise_for_status()
            except Exception as e:
                if allow_model_migration and self._migrate_retired_ollama_model(e):
                    return self._make_ollama_request(
                        prompt, max_tokens, temperature, timeout, system,
                        allow_model_migration=False
                    )
                raise
            result = response.json()
            choices = result.get('choices', [])
            raw_text = choices[0].get('message', {}).get('content', '').strip() if choices else ''
            
            if not raw_text:
                logger.warning("Ollama yanıtı boş geldi (HTTP fallback)")
                return None
            
            logger.info(f"✅ Ollama Cloud yanıtı alındı (HTTP fallback): {len(raw_text)} karakter")
            return raw_text
            
        except requests.exceptions.Timeout as e:
            logger.error(f"Ollama timeout: {e}")
            raise
        except requests.exceptions.ConnectionError as e:
            logger.error(f"Ollama connection error: {e}")
            raise
        except requests.exceptions.HTTPError as e:
            masked = (self.ollama_api_key[:4] + "***") if self.ollama_api_key else "?"
            logger.error(f"Ollama HTTP hatası: {e.response.status_code} (key: {masked})")
            raise
        except (ConnectionError, TimeoutError, ValueError) as e:
            logger.error(f"Ollama Cloud istek hatası: {type(e).__name__}: {e}")
            raise

    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=4, max=10),
        retry=retry_if_exception_type((
            requests.exceptions.Timeout,
            requests.exceptions.ConnectionError,
            requests.exceptions.HTTPError,
        ))
    )
    def _make_nim_request(self, prompt, max_tokens, temperature, timeout=None, system=None,
                          allow_model_fix: bool = True) -> str:
        """NVIDIA NIM isteği - OpenAI API uyumlu"""
        try:
            if not self.nim_client:
                return None

            system_content = system if system else 'You are an English language analysis assistant. Respond ONLY in valid TOML format. No explanations, markdown, or extra text.'

            try:
                response = self.nim_client.chat.completions.create(
                    model=self.nim_model or "meta/llama-3.1-8b-instruct",
                    messages=[
                        {"role": "system", "content": system_content},
                        {"role": "user", "content": prompt}
                    ],
                    max_tokens=max_tokens,
                    temperature=temperature,
                    stream=False
                )
            except Exception as e:
                # Model emekliye ayrılmış (410) veya erişilemiyor (404) → çalışan model bul
                if allow_model_fix and self._is_model_error(e):
                    new_model = self._resolve_model_replacement("nim", e)
                    if new_model:
                        logger.warning(
                            f"♻️ NIM modeli değiştiriliyor: {self.nim_model} → {new_model}"
                        )
                        self.nim_model = new_model
                        self._persist_provider_model("nim", new_model)
                        return self._make_nim_request(
                            prompt, max_tokens, temperature, timeout, system,
                            allow_model_fix=False
                        )
                logger.error(f"NIM API hatası: {e}", exc_info=True)
                raise
            msg = response.choices[0].message
            # Bazı reasoning modelleri (nemotron vb.) content=None, reasoning_content=dolu döndürür
            raw_text = (getattr(msg, "content", None) or getattr(msg, "reasoning_content", None) or "").strip()

            if not raw_text:
                return None  # boş yanıt → fallback

            if len(raw_text) < 100 and ("Tablo:" in prompt or "Format:" in prompt):
                return "NIM yanıtı eksik geldi. Lütfen sağlayıcıyı değiştirin."

            return raw_text
        except Exception as e:
            # openai paketi kurulu değilken de güvenli çalışsın (sınıf adıyla kontrol)
            if type(e).__name__ in ("BadRequestError", "APIError"):
                logger.error(f"NIM API hatası: {e}")
            raise


    def generate_example_sentences(self, word, count=3) -> str:
        """✅ GÜNCELLENDİ v99: max_tokens 2048 → 300"""
        prompt = f"'{word}' kelimesi için {count} farklı örnek İngilizce cümle oluştur. Her cümleyi ayrı satırda ver. Structured format kullanma, sadece cümleleri yaz."
        response = self.make_request(prompt, max_tokens=300, system=SYSTEM_PROMPT)
        if response:
            sentences = [s.strip() for s in response.split('\n') if s.strip() and len(s.strip()) > 10]
            return sentences[:count]
        return []

    def explain_word_usage(self, word, sentence=None) -> str:
        """✅ GÜNCELLENDİ v99: max_tokens 2048 → 512 + SYSTEM_PROMPT"""
        if sentence:
            prompt = f"""Aşağıdaki cümlede '{word}' kelimesinin kullanımını detaylı açıkla:
'{sentence}'
Yanıtını TÜRKÇE ver."""
        else:
            prompt = f"""'{word}' kelimesinin kullanımını detaylı açıkla. Yanıtını TÜRKÇE ver."""
        response = self.make_request(prompt, max_tokens=1024, system=SYSTEM_PROMPT)
        return response or "AI açıklaması şu anda mevcut değil."

    def get_synonyms_antonyms(self, word) -> dict:
        """✅ GÜNCELLENDİ v99: max_tokens 2048 → 256 + SYSTEM_PROMPT"""
        prompt = f"""'{word}' kelimesinin İngilizce eş anlamlılarını ve zıt anlamlarını bul. Format:
Eş anlamlılar: kelime1, kelime2, kelime3
Zıt anlamlılar: kelime4, kelime5"""
        response = self.make_request(prompt, max_tokens=512, temperature=0.3, system=SYSTEM_PROMPT)
        return response or "Eş/zıt anlamlılar bulunamadı."


    def generate_quiz_questions(self, words_list, difficulty="medium") -> str:
        """✅ GÜNCELLENDİ v99: Türkçe prompt + SYSTEM_PROMPT + optimize max_tokens"""
        sample_size = min(10, len(words_list))
        if sample_size < 3:
            return "En az 3 kelime gerekir."
        word_sample = ', '.join(random.sample(words_list, sample_size))
        
        prompt = (
            f"Aşağıdaki İngilizce kelimelerle {difficulty} seviyesinde 3 farklı türde soru oluştur: "
            "boşluk doldurma, tanım eşleştirme ve bağlam kullanımı.\n"
            f"Kelimeler: {word_sample}\n\n"
            "KURALLAR:\n"
            "— Sorular ve seçenekler İNGİLİZCE; kısa açıklamalar TÜRKÇE\n"
            "— Her sorunun doğru cevabı gramer açısından hatasız olmalı\n"
            "— Yanlış seçenekler (distractors) makul ama açıkça yanlış olmalı\n"
            "— Çıktıdan önce her soruyu kendi kendine kontrol et\n\n"
            "ÇIKTI FORMATI (TOML veya markdown kullanma, düz metin):\n\n"
            "[soru]\n"
            "1. Complete the sentence: 'The ___ nature of the problem made it difficult to solve.'\n"
            "A- rare\n"
            "B- ubiquitous\n"
            "C- hidden\n"
            "D- unique\n"
            "Cevap: B\n"
            "Kısa açıklama: 'Ubiquitous' her yerde bulunan anlamına gelir.\n\n"
            "[soru]\n"
            "2. Which word means 'found everywhere'?\n"
            "A- rare\n"
            "B- ubiquitous\n"
            "C- hidden\n"
            "D- unique\n"
            "Cevap: B\n"
            "Kısa açıklama: 'Ubiquitous' 'found everywhere' için doğru eş anlamlıdır.\n\n"
            "Tam olarak 3 soru oluştur."
        )
        
        response = self.make_request(prompt, max_tokens=2048, system=SYSTEM_PROMPT)
        return response or "Quiz soruları oluşturulamadı."

    def create_story_with_words(self, word_list) -> str:
        """✅ GÜNCELLENDİ v99: max_tokens 2048 → 512 + SYSTEM_PROMPT"""
        sample = random.sample(word_list, min(8, len(word_list))) if len(word_list) >= 8 else word_list
        words = ', '.join(sample)
        prompt = f"""Write a short English story (100-150 words) that naturally incorporates ALL of these words: {words}

CRITICAL RULES:
- Story must be in ENGLISH only
- ALL provided words must appear at least once in the story
- Use words naturally - do not force them; the story should read fluently
- Bold ONLY the provided vocabulary words (from the list above) like **word** when they first appear
- NEVER bold common words like "the", "a", "an", "to", "of", "in", "on", "at", "is", "are", "was", "were", "and", "but", "or"
- Include a short Turkish summary (2-3 sentences) at the end titled 'Özet:'
- Story should have a clear beginning, middle, and end
- Grammar and spelling must be correct

Example: If "exemplify" is provided → "This case will **exemplify** the problem." (only "exemplify" is bold, NOT "will" or "the")

Output format (plain text, no markdown code blocks):

Title: [Story Title]

[Story text with **bold** vocabulary words]

Özet:
[Turkish summary]"""
        response = self.make_request(prompt, max_tokens=2048, system=SYSTEM_PROMPT)
        return response or "Hikaye oluşturulamadı."

    def check_story_word_coverage(self, story_text, toml_words) -> dict:
        """Hikayedeki bold kelimelerin TOML dosyasından gelme oranını hesapla"""
        import re
        
        # Bold kelimeleri bul (**word** formatı)
        bold_words = re.findall(r'\*\*([^*]+)\*\*', story_text)
        
        # TOML kelimeleriyle karşılaştır
        toml_words_lower = [w.lower() for w in toml_words]
        matched = [w for w in bold_words if w.lower() in toml_words_lower]
        unmatched = [w for w in bold_words if w.lower() not in toml_words_lower]
        
        coverage = len(matched) / len(bold_words) * 100 if bold_words else 0
        
        return {
            'total_bold_words': len(bold_words),
            'matched_from_toml': len(matched),
            'coverage_percent': round(coverage, 1),
            'matched_words': matched,
            'unmatched_words': unmatched
        }

    def suggest_learning_path(self, user_level, weak_areas, known_words_count=0) -> str:
        """✅ GÜNCELLENDİ v99: max_tokens 2048 → 512 + SYSTEM_PROMPT"""
        prompt = f"""Create a 1-week English vocabulary learning plan.

Student Profile:
- Level: {user_level}
- Weak areas: {', '.join(weak_areas)}
- Known vocabulary size: approximately {known_words_count} words

CRITICAL RULES:
- Response must be in TURKISH
- Plan must be realistic and actionable (30-45 minutes per day)
- Each day must include: specific activities, recommended word count, and review strategy
- Include 1 rest day
- Suggest specific techniques for the weak areas mentioned

Output format (plain text, no markdown code blocks):

Haftalık Kelime Öğrenme Planı
================================

Gün 1 - [Theme/Focus]
- Aktivite: [detailed description]
- Hedef: [X new words]
- Teknik: [specific technique]
- Tekrar: [review method]

Gün 2 - [Theme/Focus]
...

[Continue through Day 7]

Genel Tavsiyeler:
[3-4 bullet points with learning tips]"""
        response = self.make_request(prompt, max_tokens=2048, system=SYSTEM_PROMPT)
        return response or "Öğrenme planı oluşturulamadı."

    def analyze_pronunciation_difficulty(self, word) -> str:
        # Basit heuristic bazlı zorluk hesaplaması (AI yerine)
        word_lower = word.lower().strip()
        
        # Kelime uzunluğu
        length = len(word)
        
        # Karmaşık harf kombinasyonları
        complex_patterns = 0
        for pattern in ['ch', 'sh', 'th', 'ph', 'gh', 'tion', 'sion', 'ough', 'augh', 'eigh']:
            if pattern in word_lower:
                complex_patterns += 1
        
        # wordfreq Zipf skoru (varsa)
        zipf = 0
        if WORDFREQ_AVAILABLE:
            try:
                zipf = zipf_frequency(word_lower, 'en')
            except Exception as e:
                logger.debug(f"wordfreq ZIPF hesaplama hatası ({word_lower}): {e}")
        
        # Basit zorluk hesaplaması (1-10)
        difficulty = 3  # baz
        
        # Uzunluk etkisi
        if length > 8:
            difficulty += 2
        elif length > 5:
            difficulty += 1
        
        # Karmaşık desenler
        difficulty += complex_patterns
        
        # Zipf skoru (sık kullanılan = kolay)
        if zipf > 4:
            difficulty -= 1
        elif zipf < 2:
            difficulty += 1
        
        # Sınırla
        return str(max(1, min(10, difficulty)))


    def translate_paragraph_with_context(self, paragraph: str) -> str:
        """Paragraftaki kelimelerin cümle bağlamına göre Türkçe anlamlarını parantez içinde yazar.

        Sözlük anlamı değil, kelimenin geçtiği cümledeki kullanımına uygun
        bağlamsal Türkçe anlam üretilir. İngilizce metin yapısı korunur.
        """
        if not paragraph or not paragraph.strip():
            return "Analiz edilecek paragraf boş."

        prompt = build_paragraph_context_prompt(paragraph)
        response = self.make_request(prompt, max_tokens=3000, temperature=0.2)
        return response or "Paragraf bağlam analizi şu anda mevcut değil."

    def generate_enhanced_sentence_analysis(self, sentence) -> str:
        """✅ GÜNCELLENDİ v99: prompts_v99 modülü kullanılıyor - token tasarrufu + system prompt"""
        content_words, root_map = self._extract_content_words(sentence)

        max_retries = 3
        last_response = ""  # HATA-K1: Döngü başında tanımlanmalı

        enhanced_prompt = build_analysis_prompt(sentence)

        for attempt in range(max_retries):
            response = self.make_request(enhanced_prompt, max_tokens=3000, system=SYSTEM_PROMPT)

            if not response:
                continue

            # Hata metni geldiyse tekrar denemek anlamsız — erken çık
            if self._is_ai_error_response(response):
                logger.error(f"❌ AI hata yanıtı: {response}")
                return response

            last_response = response
            logger.info(f"🔍 AI yanıt uzunluğu: {len(response)} karakter")
            logger.info(f"🔍 AI yanıt (ilk 500 char):\n{response[:500]}")

            validator = AnalysisValidator(
                original_sentence=sentence,
                expected_words=content_words,
                root_map=root_map,
            )
            result = validator.validate(response)
            
            if result.is_valid:
                logger.info(f"✅ Geçerli yanıt (deneme {attempt + 1})")
                # Post-processing: words dizisindeki kelimeleri lowercase'e zorla
                response = validator._apply_post_processing(response)
                return response
            
            logger.warning(
                f"⚠️ Deneme {attempt + 1}/{max_retries}:\n"
                + "\n".join(f"  - {e}" for e in result.errors)
            )
            
            if attempt < max_retries - 1:
                # Extract wrong chunk texts and meanings for v99 retry prompt
                tr_chars = set('çğışöüÇĞİŞÖÜ')
                wrong_chunk_texts = [
                    m for m in re.findall(r'text\s*=\s*"([^"]+)"', last_response)
                    if any(c in tr_chars for c in m)
                ][:5]
                
                wrong_meanings = [
                    m for m in re.findall(r'meaning\s*=\s*"([^"]+)"', last_response)
                    if m.lower() in ['the', 'of', 'as', 'a', 'an', 'in', 'on', 'at', 'to', 'for', 'with', 'and', 'but', 'or']
                ][:5]
                
                enhanced_prompt = build_retry_prompt(
                    sentence=sentence,
                    errors=result.errors,
                    missing_words=result.missing_words,
                    wrong_chunk_texts=wrong_chunk_texts,
                    wrong_meanings=wrong_meanings,
                )
        
        logger.error(f"❌ {max_retries} denemede geçerli yanıt alınamadı")
        # BAŞARISIZ: None döndür, kaydetme
        return None

    def _get_zeyrek_roots(self, word: str) -> set:
        """Zeyrek ile kelimenin köklerini döndür."""
        roots = set()
        analyzer = _get_zeyrek_analyzer()
        if not analyzer:
            roots.add(word.lower())
            return roots

        try:
            results = analyzer.analyze(word)
            if not results:
                roots.add(word.lower())
                return roots

            for parse_list in results:
                if not parse_list:
                    continue
                analysis = parse_list[0]
                if hasattr(analysis, 'lemma') and analysis.lemma:
                    roots.add(analysis.lemma.lower())
        except (AttributeError, TypeError, IndexError) as e:
            logger.debug(f"Zeyrek kök analizi hatası ({word}): {e}")

        if not roots:
            roots.add(word.lower())
        return roots

    def _extract_content_words(self, sentence: str) -> tuple[list, dict]:
        """
        spaCy ile cümleden anlamlı kelimeleri çıkarır.
        spaCy varsa: POS tabanlı filtreleme + lemma normalizasyonu
        spaCy yoksa: Stopword listesi fallback

        Returns:
            content_words: Prompt'a gidecek orijinal form listesi
            root_map:      {lemma: [orijinal_form, ...]} — validator için
        """
        tokens = _spacy_helper.get_content_words(sentence)

        content_words = []
        root_map      = {}
        seen_lemmas   = set()

        for token in tokens:
            original = token['original']
            lemma    = token['lemma']

            # Aynı lemma'dan birden fazla form — lemma'yı bir kez ekle
            if lemma in seen_lemmas:
                root_map.setdefault(lemma, []).append(original.lower())
                continue

            seen_lemmas.add(lemma)
            content_words.append(original.lower())
            root_map.setdefault(lemma, []).append(original.lower())

        logger.info(
            f"📝 content_words: {len(content_words)} kelime "
            f"({'spaCy' if _spacy_helper.available else 'fallback'})"
        )
        logger.debug(f"  Kelimeler: {content_words}")

        return content_words, root_map

    def _words_match(self, expected: str, found: str) -> bool:
        """Prefix tabanlı kök benzerliği — minimum 5 karakter."""
        if len(expected) < 5 or len(found) < 5:
            return False
        
        prefix_len = 0
        for a, b in zip(expected, found):
            if a == b:
                prefix_len += 1
            else:
                break
        
        if prefix_len < 5:
            return False
        
        return (prefix_len / len(expected) >= 0.7 or
                prefix_len / len(found)    >= 0.7)

    # ✅ YENİ: Dinamik Core Meaning metodları
    def get_ollama_core_meaning(self, word) -> str:
        """✅ GÜNCELLENDİ v99: prompts_v99 modülü kullanılıyor - zaman gezgini persona kaldırıldı"""
        try:
            if not self.ollama_client:
                return "❌ Ollama API aktif değil."
            
            user_prompt = build_core_meaning_prompt(word)
            system_prompt = SYSTEM_PROMPT
            max_tokens = 600
            
            # ✅ Native ollama kütüphanesi (OllamaClient instance)
            if OLLAMA_LIB_AVAILABLE and hasattr(self.ollama_client, 'chat'):
                messages = [{'role': 'user', 'content': user_prompt}]
                if system_prompt:
                    messages.insert(0, {'role': 'system', 'content': system_prompt})
                response = self.ollama_client.chat(
                    model=self.ollama_model,
                    messages=messages,
                    options={'temperature': self.temperature, 'num_predict': max_tokens}
                )
                # _make_ollama_request ile aynı pattern
                if hasattr(response, 'message'):
                    content = response.message
                    raw_response = (
                        content.content if hasattr(content, 'content') else str(content)
                    ).strip()
                elif isinstance(response, dict):
                    raw_response = response.get('message', {}).get('content', '').strip()
                else:
                    logger.error(f"Beklenmeyen Ollama yanıt tipi: {type(response)}")
                    raw_response = ""
            else:
                # HTTP fallback
                import requests as req_lib
                api_key = self.ollama_api_key
                url = "https://ollama.com/v1/chat/completions"
                messages = [{'role': 'user', 'content': user_prompt}]
                if system_prompt:
                    messages.insert(0, {'role': 'system', 'content': system_prompt})
                headers = {'Authorization': f'Bearer {api_key}', 'Content-Type': 'application/json'}
                data = {
                    'model': self.ollama_model,
                    'messages': messages,
                    'max_tokens': max_tokens, 'temperature': self.temperature, 'stream': False
                }
                resp = req_lib.post(url, json=data, headers=headers, timeout=120)
                resp.raise_for_status()
                choices = resp.json().get('choices', [])
                raw_response = choices[0].get('message', {}).get('content', '').strip() if choices else ''
            
            if not raw_response:
                return "❌ Ollama yanıtı boş geldi."
            
            logger.info("Core meaning başarılı (Ollama)")
            return raw_response
            
        except (ConnectionError, TimeoutError, ValueError) as e:
            logger.error(f"Core meaning Ollama hatası: {str(e)}", exc_info=True)

            # Fallback: Normal açıklama döndür
            try:
                normal_explanation = self.explain_word_usage(word)
                return f"""🛸 CORE MEANING MODU GEÇİCİ OLARAK KULLANILAMIYOR

    Normal AI Açıklaması:
    {normal_explanation}

    Hata: {str(e)}"""
            except (ConnectionError, TimeoutError, ValueError) as e2:
                logger.warning(f"Core meaning hatası: {e2}")
                return f"Core meaning hatası: {str(e2)}"

    def get_cohere_core_meaning(self, word) -> str:
        """✅ GÜNCELLENDİ v99: prompts_v99 modülü kullanılıyor - zaman gezgini persona kaldırıldı"""
        if not self.cohere_client:
            return "Cohere API aktif değil."
        
        user_prompt = build_core_meaning_prompt(word)
        preamble = SYSTEM_PROMPT
        max_tokens = 600
        
        try:
            response = self.cohere_client.chat(
                model=self.cohere_model,
                message=user_prompt,
                preamble=preamble if preamble else 'Sen bir İngilizce kelime analiz asistanısın. Yanıtların SADECE geçerli TOML formatında olmalı.',
                max_tokens=max_tokens,
                temperature=self.temperature,
            )
            raw_response = response.text.strip()
            
            return raw_response
        except (ConnectionError, TimeoutError, ValueError) as e:
            logger.error(f"Cohere hatası: {str(e)}", exc_info=True)
            return f"Cohere hatası: {str(e)}"

    def get_core_meaning(self, word) -> str:
        """Aktif sağlayıcıya göre tohum anlam analizi üretir.

        Groq ve NVIDIA NIM bu metot üzerinden desteklenir; Ollama/Cohere için
        özel (daha verimli) implementasyonlar kullanılmaya devam eder.
        """
        preference = (self.client_preference or "").lower()

        if preference == "ollama":
            return self.get_ollama_core_meaning(word)
        if preference == "cohere":
            return self.get_cohere_core_meaning(word)
        if preference in ("groq", "nim"):
            if preference == "groq" and not self.groq_client:
                return "❌ Groq client aktif değil."
            if preference == "nim" and not self.nim_client:
                return "❌ NVIDIA NIM client aktif değil."

            user_prompt = build_core_meaning_prompt(word)
            max_tokens = 600

            response = self.make_request(
                user_prompt, max_tokens=max_tokens, temperature=self.temperature,
                system=SYSTEM_PROMPT
            )
            return response or "AI'dan yanıt alınamadı."
        return "Desteklenmeyen sağlayıcı."

class ErrorAnalyzer:
    """TOML dosyasındaki hatalı analizleri tespit eder"""
    
    def __init__(self):
        self.grammar_words = {'the', 'of', 'as', 'a', 'an', 'in', 'on', 'at', 'to', 'for', 'with', 'and', 'but', 'or', 'from', 'into'}
    
    def scan_toml_file(self, toml_path: str) -> list:
        """TOML dosyasını tarar ve hatalı analizleri döndürür"""
        errors = []
        try:
            with open(toml_path, 'rb') as f:
                data = tomli.load(f)
            if not data:
                return errors
            
            toml_name = os.path.basename(toml_path)
            
            for section_id, section_data in data.items():
                if not section_id.startswith('s_'):
                    continue
                
                sentence = section_data.get('original_sentence', '')
                words = section_data.get('words', [])
                translation = section_data.get('translation', {})
                grammar = section_data.get('grammar', {})
                
                # HATA 1: Boş veya None words listesi
                if not words or len(words) == 0:
                    errors.append({
                        'section_id': section_id,
                        'toml_name': toml_name,
                        'sentence': sentence[:80] + '...' if len(sentence) > 80 else sentence,
                        'error_type': 'Boş words[]',
                        'details': 'Analiz başarısız - kelime listesi boş'
                    })
                    continue  # Bu section için başka kontrol yapma
                
                # HATA 2: TOML bloğu içeren original_sentence
                if 'toml' in sentence.lower() or 'original_sentence' in sentence or '```' in sentence or 'words = [' in sentence:
                    errors.append({
                        'section_id': section_id,
                        'toml_name': toml_name,
                        'sentence': sentence[:80] + '...' if len(sentence) > 80 else sentence,
                        'error_type': 'Bozuk Sentence',
                        'details': 'original_sentence TOML bloğu içeriyor'
                    })
                
                # HATA 3: Başarısız analiz - translation
                if isinstance(translation, dict):
                    turkish = translation.get('turkish', '')
                    if turkish in ['Analiz başarısız', 'Analysis failed', 'Unknown', '']:
                        errors.append({
                            'section_id': section_id,
                            'toml_name': toml_name,
                            'sentence': sentence[:80] + '...' if len(sentence) > 80 else sentence,
                            'error_type': 'Başarısız Analiz',
                            'details': f'turkish="{turkish}"'
                        })
                
                # HATA 4: Unknown grammar değerleri
                # Hem [grammar] section formatı hem flat format (grammar_structure, grammar_tense, grammar_voice)
                structure, tense, voice = '', '', ''
                
                grammar = section_data.get('grammar', {})
                if isinstance(grammar, dict) and grammar.get('structure'):
                    # [grammar] section formatı
                    structure = grammar.get('structure', '')
                    tense = grammar.get('tense', '')
                    voice = grammar.get('voice', '')
                else:
                    # Flat format (grammar_structure, grammar_tense, grammar_voice)
                    structure = section_data.get('grammar_structure', '')
                    tense = section_data.get('grammar_tense', '')
                    voice = section_data.get('grammar_voice', '')
                
                if structure in ['Unknown', ''] or tense in ['Unknown', ''] or voice in ['Unknown', '']:
                    errors.append({
                        'section_id': section_id,
                        'toml_name': toml_name,
                        'sentence': sentence[:80] + '...' if len(sentence) > 80 else sentence,
                        'error_type': 'Eksik Grammar',
                        'details': f'structure={structure}, tense={tense}, voice={voice}'
                    })
                
                # HATA 5: words listesi liste değil
                if not isinstance(words, list):
                    errors.append({
                        'section_id': section_id,
                        'toml_name': toml_name,
                        'sentence': sentence[:80] + '...' if len(sentence) > 80 else sentence,
                        'error_type': 'Hatalı Format',
                        'details': f'words tipi: {type(words).__name__}'
                    })
                    continue
                
                for word_entry in words:
                    word = word_entry.get('word', '')
                    meaning = word_entry.get('meaning', '')
                    
                    if not meaning or meaning.strip() == '':
                        errors.append({
                            'section_id': section_id,
                            'toml_name': toml_name,
                            'sentence': sentence[:80] + '...' if len(sentence) > 80 else sentence,
                            'error_type': 'Boş Meaning',
                            'details': f"word='{word}'"
                        })
                    
                    word_lower = word.lower().strip()
                    meaning_lower = meaning.lower().strip()
                    if word_lower in self.grammar_words and word_lower == meaning_lower:
                        errors.append({
                            'section_id': section_id,
                            'toml_name': toml_name,
                            'sentence': sentence[:80] + '...' if len(sentence) > 80 else sentence,
                            'error_type': 'İngilizce Meaning',
                            'details': f"word='{word}' meaning='{meaning}'"
                        })
                    
                    if meaning and not any(c in 'çğışöüÇĞİŞÖÜ' for c in meaning):
                        try:
                            zeyrek_results = _zeyrek_analyze_word(meaning)
                            if not zeyrek_results:
                                errors.append({
                                    'section_id': section_id,
                                    'toml_name': toml_name,
                                    'sentence': sentence[:80] + '...' if len(sentence) > 80 else sentence,
                                    'error_type': 'İngilizce Meaning',
                                    'details': f"word='{word}' meaning='{meaning}'"
                                })
                        except (ImportError, AttributeError, TypeError):
                            pass
        except (tomli.TOMLDecodeError, OSError, KeyError, TypeError) as e:
            logger.error(f"TOML tarama hatası: {e}")
        
        return errors
