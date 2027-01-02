"""Kelime Öğren - AI istek yönlendirme ve sağlayıcı istekleri (mixin)."""

import time

import requests
from tenacity import retry, retry_if_exception_type, stop_after_attempt, wait_exponential

from .provider_client_init import (
    COHERE_AVAILABLE,
    OLLAMA_LIB_AVAILABLE,
    cohere,
)
from .common import logger

DEFAULT_SYSTEM_PROMPT = (
    "Sen bir İngilizce kelime analiz asistanısın. Yanıtların SADECE geçerli TOML "
    "formatında olmalı. Hiçbir açıklama, markdown veya ek metin ekleme. "
    "Türkçe açıklama istendiğinde TÜRKÇE yanıt ver."
)
NIM_SYSTEM_PROMPT = (
    "You are an English language analysis assistant. "
    "Respond ONLY in valid TOML format. No explanations, markdown, or extra text."
)

REQUEST_ERRORS = (
    requests.exceptions.Timeout,
    requests.exceptions.ConnectionError,
    requests.exceptions.HTTPError,
)
COHERE_RETRY_ERRORS = REQUEST_ERRORS + (
    (cohere.TooManyRequestsError,) if COHERE_AVAILABLE else ()
)


def _retry_on(exc_types):
    return retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=4, max=10),
        retry=retry_if_exception_type(exc_types),
    )


class AIRequestMixin:
    def make_request(self, prompt, max_tokens=None, temperature=None, timeout=None, system=None) -> str:
        """AI isteği gönderir; aktif sağlayıcı yoksa veya hata verirse
        hazır diğer sağlayıcılara otomatik olarak yedeklenir."""
        self.reset_provider_status()
        if not self.client_preference:
            return "AI sağlayıcısı seçilmemiş."

        requested_provider = self.client_preference.lower()
        if requested_provider not in self.PROVIDER_REQUEST_METHODS:
            return (
                f"{requested_provider.upper()} sağlayıcısı desteklenmiyor. "
                "Sadece Ollama, Cohere, Groq ve NVIDIA NIM kullanın."
            )

        # Aktif sağlayıcı yoksa bile hazır diğer sağlayıcılar denenir
        candidates = self._provider_request_order()
        if not candidates:
            return (
                f"❌ {requested_provider.upper()} client aktif değil ve "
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

        cache_key = (requested_provider, prompt, max_tokens, temperature, system or "")
        cache = getattr(self, "_response_cache", None)
        if cache is None:
            cache = {}
            self._response_cache = cache
        cached = cache.get(cache_key)
        if cached is not None:
            return cached

        elapsed = time.time() - self.last_request_time
        if elapsed < self.request_delay:
            time.sleep(self.request_delay - elapsed)
        self.last_request_time = time.time()

        initial_provider = requested_provider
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
                last_error = f"AI isteği zaman aşımı ({provider.upper()})"
                continue
            except requests.exceptions.ConnectionError as e:
                logger.error(f"make_request connection error [{provider}]: {e}", exc_info=True)
                last_error = f"AI isteği bağlantı hatası ({provider.upper()})"
                continue
            except requests.exceptions.HTTPError as e:
                logger.error(f"make_request HTTP error [{provider}]: {e}", exc_info=True)
                status = getattr(getattr(e, "response", None), "status_code", None)
                friendly = {
                    401: "API anahtarı geçersiz",
                    402: "Kredi veya kota yetersiz",
                    403: "Erişim reddedildi",
                    404: "Model bulunamadı",
                    429: "Çok fazla istek",
                }.get(status)
                if friendly is None and status is not None and status >= 500:
                    friendly = "Sunucu hatası"
                if friendly is None:
                    friendly = "AI isteği HTTP hatası"
                last_error = f"{friendly} ({provider.upper()})"
                continue
            except Exception as e:
                # Sağlayıcı SDK hataları (openai.APIStatusError, groq.NotFoundError,
                # ollama.ResponseError vb.) de yedek sağlayıcıya geçişi tetiklemeli.
                logger.error(f"make_request hatası [{provider}]: {e}", exc_info=True)
                text = str(e).lower()
                if "402" in text or "payment" in text:
                    friendly = "Kredi veya kota yetersiz"
                elif "401" in text or "unauthorized" in text or "api key" in text:
                    friendly = "API anahtarı geçersiz"
                elif "timeout" in text or "timed out" in text:
                    friendly = "Zaman aşımı"
                elif "connection" in text:
                    friendly = "Bağlantı hatası"
                else:
                    friendly = "AI isteği başarısız"
                last_error = f"{friendly} ({provider.upper()})"
                continue

            if response and str(response).strip():
                self.last_provider_used = provider
                self.last_request_fallback = provider != initial_provider
                cache[cache_key] = response
                if len(cache) > 256:
                    cache.pop(next(iter(cache)))
                return response

            last_error = f"❌ {provider.upper()} yanıt alınamadı."

        return last_error or "❌ Hiçbir AI sağlayıcısı yanıt vermedi."

    @_retry_on(COHERE_RETRY_ERRORS)
    def _make_cohere_request(self, prompt, max_tokens, temperature, timeout=None, system=None) -> str:
        try:
            if not self.cohere_client:
                return None
            preamble = system or DEFAULT_SYSTEM_PROMPT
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
        except Exception as e:
            logger.error(f"Cohere istek hatası: {e}", exc_info=True)
            raise

    @_retry_on(REQUEST_ERRORS)
    def _make_groq_request(self, prompt, max_tokens, temperature, timeout=None, system=None,
                           allow_model_fix: bool = True) -> str:
        try:
            if not self.groq_client:
                return None
            system_content = system or DEFAULT_SYSTEM_PROMPT
            try:
                response = self.groq_client.chat.completions.create(
                    model=self.groq_model,
                    messages=[
                        {"role": "system", "content": system_content},
                        {"role": "user", "content": prompt},
                    ],
                    max_tokens=max_tokens,
                    temperature=temperature,
                )
            except Exception as e:
                # Model adı hatalı/emekliye ayrılmış → çalışan model bul, tekrar dene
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
                            allow_model_fix=False,
                        )
                raise
            raw_text = response.choices[0].message.content.strip()

            # Minimum uzunluk kontrolü
            if len(raw_text) < 100 and ("Tablo:" in prompt or "Format:" in prompt):
                return "Groq yanıtı eksik geldi. Lütfen sağlayıcıyı değiştirin veya tekrar deneyin."

            return raw_text
        except Exception as e:
            logger.error(f"Groq istek hatası: {e}", exc_info=True)
            raise

    @_retry_on(REQUEST_ERRORS)
    def _make_ollama_request(self, prompt, max_tokens, temperature, timeout=None, system=None,
                             allow_model_migration: bool = True) -> str:
        """Ollama API isteği gönder - native ollama kütüphanesi veya HTTP fallback"""
        try:
            if not self.ollama_client:
                return None

            system_content = system or DEFAULT_SYSTEM_PROMPT
            messages = [
                {"role": "system", "content": system_content},
                {"role": "user", "content": prompt},
            ]

            # ✅ Native ollama Python kütüphanesi (OllamaClient instance)
            if OLLAMA_LIB_AVAILABLE and hasattr(self.ollama_client, "chat"):
                try:
                    response = self.ollama_client.chat(
                        model=self.ollama_model,
                        messages=messages,
                        options={
                            "temperature": temperature,
                            "num_predict": max_tokens,
                        },
                    )
                except Exception as e:
                    # Emekliye ayrılmış model → güncel modele geç, isteği bir kez tekrarla
                    if allow_model_migration and self._migrate_retired_ollama_model(e):
                        return self._make_ollama_request(
                            prompt, max_tokens, temperature, timeout, system,
                            allow_model_migration=False,
                        )
                    raise

                raw_text = self._ollama_response_text(response)
                if not raw_text:
                    logger.warning("Ollama Cloud yanıtı boş geldi (native lib) - Cohere'ye geçiş yapılıyor")
                    if self.cohere_client:
                        self.client_preference = "cohere"
                        self.provider = "cohere"
                        logger.info("🔄 Otomatik geçiş: Ollama → Cohere")
                    return None
                logger.info(f"✅ Ollama Cloud yanıtı alındı (native lib): {len(raw_text)} karakter")
                return raw_text

            # Fallback: HTTP API (native kütüphane yoksa veya dict client ise)
            if isinstance(self.ollama_client, dict):
                host = self.ollama_client["host"]
                api_key = self.ollama_client.get("api_key", "")
            else:
                host = "https://ollama.com"
                api_key = self.ollama_api_key

            response = requests.post(
                f"{host}/v1/chat/completions",
                json={
                    "model": self.ollama_model,
                    "messages": messages,
                    "max_tokens": max_tokens,
                    "temperature": temperature,
                    "stream": False,
                },
                headers={
                    "Authorization": f"Bearer {api_key}",
                    "Content-Type": "application/json",
                },
                timeout=120,
            )
            try:
                response.raise_for_status()
            except Exception as e:
                if allow_model_migration and self._migrate_retired_ollama_model(e):
                    return self._make_ollama_request(
                        prompt, max_tokens, temperature, timeout, system,
                        allow_model_migration=False,
                    )
                raise

            choices = response.json().get("choices", [])
            raw_text = (
                choices[0].get("message", {}).get("content", "").strip()
                if choices else ""
            )
            if not raw_text:
                logger.warning("Ollama yanıtı boş geldi (HTTP fallback)")
                return None

            logger.info(f"✅ Ollama Cloud yanıtı alındı (HTTP fallback): {len(raw_text)} karakter")
            return raw_text
        except Exception as e:
            logger.error(f"Ollama Cloud istek hatası: {type(e).__name__}: {e}", exc_info=True)
            raise

    @_retry_on(REQUEST_ERRORS)
    def _make_nim_request(self, prompt, max_tokens, temperature, timeout=None, system=None,
                          allow_model_fix: bool = True) -> str:
        """NVIDIA NIM isteği - OpenAI API uyumlu"""
        if not self.nim_client:
            return None

        system_content = system or NIM_SYSTEM_PROMPT
        try:
            response = self.nim_client.chat.completions.create(
                model=self.nim_model or "meta/llama-3.1-8b-instruct",
                messages=[
                    {"role": "system", "content": system_content},
                    {"role": "user", "content": prompt},
                ],
                max_tokens=max_tokens,
                temperature=temperature,
                stream=False,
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
                        allow_model_fix=False,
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
