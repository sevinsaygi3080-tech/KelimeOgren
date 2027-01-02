"""Kelime Öğren - AI istek yönlendirme ve sağlayıcı istekleri (mixin)."""

import json
import time

import requests
from tenacity import retry, retry_if_exception_type, stop_after_attempt, wait_exponential

from .provider_client_init import (
    COHERE_AVAILABLE,
    OLLAMA_LIB_AVAILABLE,
    cohere,
)
from .ai_errors import ai_error_message, provider_name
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


class AIRequestCancelled(Exception):
    """Kullanıcı isteği iptal etti."""


def _is_cancelled(cancel_event) -> bool:
    return cancel_event is not None and getattr(cancel_event, "is_set", lambda: False)()


def _raise_if_cancelled(cancel_event) -> None:
    if _is_cancelled(cancel_event):
        raise AIRequestCancelled()


def _sleep_with_cancel(delay, cancel_event) -> None:
    if delay <= 0:
        return
    if cancel_event is None:
        time.sleep(delay)
        return
    cancel_event.wait(delay)


def _retry_on(exc_types):
    return retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=4, max=10),
        retry=retry_if_exception_type(exc_types),
    )


class AIRequestMixin:
    def make_request(self, prompt, max_tokens=None, temperature=None, timeout=None, system=None,
                     requested_provider=None, cancel_event=None) -> str:
        """AI isteği gönderir; aktif sağlayıcı yoksa veya hata verirse
        hazır diğer sağlayıcılara otomatik olarak yedeklenir."""
        self.reset_provider_status()
        if not self.client_preference:
            return "AI sağlayıcısı seçilmemiş."

        requested_provider = self.client_preference.lower()
        if requested_provider not in self.PROVIDER_REQUEST_METHODS:
            return (
                f"❌ {provider_name(requested_provider)} sağlayıcısı desteklenmiyor. "
                "Sağlayıcıyı değiştirin."
            )

        # Aktif sağlayıcı yoksa bile hazır diğer sağlayıcılar denenir
        candidates = self._provider_request_order()
        if not candidates:
            return (
                f"❌ {provider_name(requested_provider)} için API anahtarı tanımlı değil. "
                "Ayarlar'dan API anahtarı girin veya çevrimdışı modu kullanın."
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

        if _is_cancelled(cancel_event):
            return None

        elapsed = time.time() - self.last_request_time
        if elapsed < self.request_delay:
            _sleep_with_cancel(self.request_delay - elapsed, cancel_event)
        if _is_cancelled(cancel_event):
            return None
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

            if _is_cancelled(cancel_event):
                return None
            try:
                response = self._dispatch_provider_request(
                    provider, prompt, max_tokens, temperature, timeout, system, cancel_event=cancel_event
                )
            except AIRequestCancelled:
                return None
            except requests.exceptions.Timeout as e:
                logger.error(f"make_request timeout [{provider}]: {e}", exc_info=True)
                last_error = ai_error_message(provider=provider, text="timeout")
                continue
            except requests.exceptions.ConnectionError as e:
                logger.error(f"make_request connection error [{provider}]: {e}", exc_info=True)
                last_error = ai_error_message(e, provider=provider, text="connection")
                continue
            except requests.exceptions.HTTPError as e:
                logger.error(f"make_request HTTP error [{provider}]: {e}", exc_info=True)
                status = getattr(getattr(e, "response", None), "status_code", None)
                last_error = ai_error_message(e, provider=provider, status=status)
                continue
            except Exception as e:
                # Sağlayıcı SDK hataları (openai.APIStatusError, groq.NotFoundError,
                # ollama.ResponseError vb.) de yedek sağlayıcıya geçişi tetiklemeli.
                logger.error(f"make_request hatası [{provider}]: {e}", exc_info=True)
                last_error = ai_error_message(e, provider=provider)
                continue

            if _is_cancelled(cancel_event):
                return None

            if response and str(response).strip():
                self.last_provider_used = provider
                self.last_request_fallback = provider != initial_provider
                cache[cache_key] = response
                if len(cache) > 256:
                    cache.pop(next(iter(cache)))
                return response

            last_error = (
                f"❌ {provider_name(provider)} yanıt vermedi. "
                "Tekrar deneyin veya sağlayıcıyı değiştirin."
            )

        return last_error or "❌ AI isteği başarısız. Tekrar deneyin veya sağlayıcıyı değiştirin."

    @_retry_on(COHERE_RETRY_ERRORS)
    def _make_cohere_request(self, prompt, max_tokens, temperature, timeout=None, system=None, cancel_event=None) -> str:
        try:
            _raise_if_cancelled(cancel_event)
            if not self.cohere_client:
                return None
            preamble = system or DEFAULT_SYSTEM_PROMPT
            _raise_if_cancelled(cancel_event)
            response = self.cohere_client.chat(
                model=self.cohere_model,
                message=prompt,
                preamble=preamble,
                max_tokens=max_tokens,
                temperature=temperature,
            )
            _raise_if_cancelled(cancel_event)
            raw_text = response.text.strip()

            # Minimum uzunluk kontrolü
            if len(raw_text) < 100 and ("Tablo:" in prompt or "Format:" in prompt):
                return "Cohere yanıtı eksik geldi. Lütfen sağlayıcıyı değiştirin veya tekrar deneyin."

            return raw_text
        except AIRequestCancelled:
            raise
        except Exception as e:
            logger.error(f"Cohere istek hatası: {e}", exc_info=True)
            raise

    @_retry_on(REQUEST_ERRORS)
    def _make_groq_request(self, prompt, max_tokens, temperature, timeout=None, system=None,
                           allow_model_fix: bool = True, cancel_event=None) -> str:
        try:
            _raise_if_cancelled(cancel_event)
            if not self.groq_client:
                return None
            system_content = system or DEFAULT_SYSTEM_PROMPT
            try:
                _raise_if_cancelled(cancel_event)
                response = self.groq_client.chat.completions.create(
                    model=self.groq_model,
                    messages=[
                        {"role": "system", "content": system_content},
                        {"role": "user", "content": prompt},
                    ],
                    max_tokens=max_tokens,
                    temperature=temperature,
                )
            except AIRequestCancelled:
                raise
            except Exception as e:
                # Model adı hatalı/emekliye ayrılmış → çalışan model bul, tekrar dene
                if allow_model_fix and self._is_model_error(e) and not _is_cancelled(cancel_event):
                    new_model = self._resolve_model_replacement("groq", e)
                    if new_model:
                        _raise_if_cancelled(cancel_event)
                        logger.warning(
                            f"♻️ Groq modeli değiştiriliyor: {self.groq_model} → {new_model}"
                        )
                        self.groq_model = new_model
                        self._persist_provider_model("groq", new_model)
                        return self._make_groq_request(
                            prompt, max_tokens, temperature, timeout, system,
                            allow_model_fix=False, cancel_event=cancel_event,
                        )
                raise
            _raise_if_cancelled(cancel_event)
            raw_text = response.choices[0].message.content.strip()

            # Minimum uzunluk kontrolü
            if len(raw_text) < 100 and ("Tablo:" in prompt or "Format:" in prompt):
                return "Groq yanıtı eksik geldi. Lütfen sağlayıcıyı değiştirin veya tekrar deneyin."

            return raw_text
        except AIRequestCancelled:
            raise
        except Exception as e:
            logger.error(f"Groq istek hatası: {e}", exc_info=True)
            raise

    @_retry_on(REQUEST_ERRORS)
    def _make_ollama_request(self, prompt, max_tokens, temperature, timeout=None, system=None,
                             allow_model_migration: bool = True, cancel_event=None) -> str:
        """Ollama API isteği gönder - native ollama kütüphanesi veya HTTP fallback"""
        try:
            _raise_if_cancelled(cancel_event)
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
                    _raise_if_cancelled(cancel_event)
                    response = self.ollama_client.chat(
                        model=self.ollama_model,
                        messages=messages,
                        options={
                            "temperature": temperature,
                            "num_predict": max_tokens,
                        },
                    )
                except AIRequestCancelled:
                    raise
                except Exception as e:
                    # Emekliye ayrılmış model → güncel modele geç, isteği bir kez tekrarla
                    if allow_model_migration and self._migrate_retired_ollama_model(e) and not _is_cancelled(cancel_event):
                        return self._make_ollama_request(
                            prompt, max_tokens, temperature, timeout, system,
                            allow_model_migration=False, cancel_event=cancel_event,
                        )
                    raise

                _raise_if_cancelled(cancel_event)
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

            _raise_if_cancelled(cancel_event)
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
                stream=True,
            )
            try:
                response.raise_for_status()
                chunks = []
                for chunk in response.iter_content(chunk_size=8192, decode_unicode=True):
                    _raise_if_cancelled(cancel_event)
                    if chunk:
                        chunks.append(chunk)
                body = "".join(chunks)
            except Exception as e:
                if not isinstance(e, AIRequestCancelled):
                    if allow_model_migration and self._migrate_retired_ollama_model(e) and not _is_cancelled(cancel_event):
                        return self._make_ollama_request(
                            prompt, max_tokens, temperature, timeout, system,
                            allow_model_migration=False, cancel_event=cancel_event,
                        )
                raise
            finally:
                response.close()

            _raise_if_cancelled(cancel_event)
            choices = json.loads(body).get("choices", [])
            raw_text = (
                choices[0].get("message", {}).get("content", "").strip()
                if choices else ""
            )
            if not raw_text:
                logger.warning("Ollama yanıtı boş geldi (HTTP fallback)")
                return None

            logger.info(f"✅ Ollama Cloud yanıtı alındı (HTTP fallback): {len(raw_text)} karakter")
            return raw_text
        except AIRequestCancelled:
            raise
        except Exception as e:
            logger.error(f"Ollama Cloud istek hatası: {type(e).__name__}: {e}", exc_info=True)
            raise

    @_retry_on(REQUEST_ERRORS)
    def _make_nim_request(self, prompt, max_tokens, temperature, timeout=None, system=None,
                          allow_model_fix: bool = True, cancel_event=None) -> str:
        """NVIDIA NIM isteği - OpenAI API uyumlu"""
        _raise_if_cancelled(cancel_event)
        if not self.nim_client:
            return None

        system_content = system or NIM_SYSTEM_PROMPT
        try:
            _raise_if_cancelled(cancel_event)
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
        except AIRequestCancelled:
            raise
        except Exception as e:
            # Model emekliye ayrılmış (410) veya erişilemiyor (404) → çalışan model bul
            if allow_model_fix and self._is_model_error(e) and not _is_cancelled(cancel_event):
                new_model = self._resolve_model_replacement("nim", e)
                if new_model:
                    _raise_if_cancelled(cancel_event)
                    logger.warning(
                        f"♻️ NIM modeli değiştiriliyor: {self.nim_model} → {new_model}"
                    )
                    self.nim_model = new_model
                    self._persist_provider_model("nim", new_model)
                    return self._make_nim_request(
                        prompt, max_tokens, temperature, timeout, system,
                        allow_model_fix=False, cancel_event=cancel_event,
                    )
            logger.error(f"NIM API hatası: {e}", exc_info=True)
            raise

        _raise_if_cancelled(cancel_event)
        msg = response.choices[0].message
        # Bazı reasoning modelleri (nemotron vb.) content=None, reasoning_content=dolu döndürür
        raw_text = (getattr(msg, "content", None) or getattr(msg, "reasoning_content", None) or "").strip()

        if not raw_text:
            return None  # boş yanıt → fallback

        if len(raw_text) < 100 and ("Tablo:" in prompt or "Format:" in prompt):
            return "NIM yanıtı eksik geldi. Lütfen sağlayıcıyı değiştirin."

        return raw_text
