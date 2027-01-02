"""Kelime Öğren - cümle analizi ve temel anlam üretimi (mixin)."""

import re

import requests

from .ai_errors import ai_error_message, provider_name
from .provider_client_init import OLLAMA_LIB_AVAILABLE
from .analysis import AnalysisValidator, _spacy_helper
from .common import logger
from .prompts_v99 import (
    SYSTEM_PROMPT,
    build_analysis_prompt,
    build_core_meaning_prompt,
    build_retry_prompt,
)

TURKISH_CHARS = set("çğışöüÇĞİŞÖÜ")
GRAMMAR_WORD_MEANINGS = frozenset({
    "the", "of", "as", "a", "an", "in", "on", "at",
    "to", "for", "with", "and", "but", "or",
})


class AISentenceAnalysisMixin:
    def generate_enhanced_sentence_analysis(self, sentence) -> str:
        content_words, root_map = self._extract_content_words(sentence)

        max_retries = 3
        last_response = ""
        enhanced_prompt = build_analysis_prompt(sentence)

        for attempt in range(max_retries):
            response = self.make_request(enhanced_prompt, max_tokens=3000, system=SYSTEM_PROMPT, cancel_event=getattr(self, "_cancel_event", None))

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
                return response

            logger.warning(
                f"⚠️ Deneme {attempt + 1}/{max_retries}:\n"
                + "\n".join(f"  - {e}" for e in result.errors)
            )

            if attempt < max_retries - 1:
                wrong_chunk_texts = [
                    m for m in re.findall(r'text\s*=\s*"([^"]+)"', last_response)
                    if any(c in TURKISH_CHARS for c in m)
                ][:5]
                wrong_meanings = [
                    m for m in re.findall(r'meaning\s*=\s*"([^"]+)"', last_response)
                    if m.lower() in GRAMMAR_WORD_MEANINGS
                ][:5]
                enhanced_prompt = build_retry_prompt(
                    sentence=sentence,
                    errors=result.errors,
                    missing_words=result.missing_words,
                    wrong_chunk_texts=wrong_chunk_texts,
                    wrong_meanings=wrong_meanings,
                )

        logger.error(f"❌ {max_retries} denemede geçerli yanıt alınamadı")
        return None

    def _extract_content_words(self, sentence: str) -> tuple[list, dict]:
        """spaCy ile cümleden anlamlı kelimeleri çıkarır.

        Returns:
            content_words: Prompt'a gidecek orijinal form listesi
            root_map:      {lemma: [orijinal_form, ...]} — validator için
        """
        tokens = _spacy_helper.get_content_words(sentence)

        content_words = []
        root_map = {}
        seen_lemmas = set()

        for token in tokens:
            original = token["original"]
            lemma = token["lemma"]

            # Aynı lemma'dan birden fazla form — lemma'yı bir kez ekle
            if lemma not in seen_lemmas:
                seen_lemmas.add(lemma)
                content_words.append(original.lower())
            root_map.setdefault(lemma, []).append(original.lower())

        logger.info(
            f"📝 content_words: {len(content_words)} kelime "
            f"({'spaCy' if _spacy_helper.available else 'fallback'})"
        )
        logger.debug(f"  Kelimeler: {content_words}")

        return content_words, root_map

    def get_ollama_core_meaning(self, word) -> str:
        """Ollama ile tohum anlam analizi üretir."""
        try:
            if not self.ollama_client:
                return (
                    f"❌ {provider_name('ollama')} için API anahtarı tanımlı değil. "
                    "Ayarlar'dan API anahtarı girin."
                )

            user_prompt = build_core_meaning_prompt(word)
            messages = [{"role": "user", "content": user_prompt}]
            if SYSTEM_PROMPT:
                messages.insert(0, {"role": "system", "content": SYSTEM_PROMPT})
            max_tokens = 600

            if OLLAMA_LIB_AVAILABLE and hasattr(self.ollama_client, "chat"):
                response = self.ollama_client.chat(
                    model=self.ollama_model,
                    messages=messages,
                    options={"temperature": self.temperature, "num_predict": max_tokens},
                )
                raw_response = self._ollama_response_text(response)
            else:
                response = requests.post(
                    "https://ollama.com/v1/chat/completions",
                    json={
                        "model": self.ollama_model,
                        "messages": messages,
                        "max_tokens": max_tokens,
                        "temperature": self.temperature,
                        "stream": False,
                    },
                    headers={
                        "Authorization": f"Bearer {self.ollama_api_key}",
                        "Content-Type": "application/json",
                    },
                    timeout=120,
                )
                response.raise_for_status()
                choices = response.json().get("choices", [])
                raw_response = (
                    choices[0].get("message", {}).get("content", "").strip()
                    if choices else ""
                )

            if not raw_response:
                return (
                    f"❌ {provider_name('ollama')} yanıt vermedi. "
                    "Tekrar deneyin veya sağlayıcıyı değiştirin."
                )

            logger.info("Core meaning başarılı (Ollama)")
            return raw_response
        except Exception as e:
            logger.error(f"Core meaning Ollama hatası: {e}", exc_info=True)
            return ai_error_message(e, provider="ollama")

    def get_cohere_core_meaning(self, word) -> str:
        """Cohere ile tohum anlam analizi üretir."""
        if not self.cohere_client:
            return (
                f"❌ {provider_name('cohere')} için API anahtarı tanımlı değil. "
                "Ayarlar'dan API anahtarı girin."
            )

        try:
            response = self.cohere_client.chat(
                model=self.cohere_model,
                message=build_core_meaning_prompt(word),
                preamble=SYSTEM_PROMPT or (
                    "Sen bir İngilizce kelime analiz asistanısın. "
                    "Yanıtların SADECE geçerli TOML formatında olmalı."
                ),
                max_tokens=600,
                temperature=self.temperature,
            )
            return response.text.strip()
        except Exception as e:
            logger.error(f"Cohere hatası: {e}", exc_info=True)
            return ai_error_message(e, provider="cohere")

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
                return (
                    f"❌ {provider_name('groq')} için API anahtarı tanımlı değil. "
                    "Ayarlar'dan API anahtarı girin."
                )
            if preference == "nim" and not self.nim_client:
                return (
                    f"❌ {provider_name('nim')} için API anahtarı tanımlı değil. "
                    "Ayarlar'dan API anahtarı girin."
                )

            response = self.make_request(
                build_core_meaning_prompt(word),
                max_tokens=600,
                temperature=self.temperature,
                system=SYSTEM_PROMPT, cancel_event=getattr(self, "_cancel_event", None),
            )
            return response or (
                f"❌ {provider_name(preference)} yanıt vermedi. "
                "Tekrar deneyin veya sağlayıcıyı değiştirin."
            )
        return "❌ Sağlayıcı seçilmedi. Ayarlar'dan bir sağlayıcı seçin."
