#!/usr/bin/env python3
"""AI sağlayıcı hata mesajları için testler (kredi/kota, 402, ham hata gizleme)."""

import os
import sys
import unittest

import requests

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from src.ai_errors import (
    ai_error_message,
    credit_quota_message,
    is_credit_or_quota_error,
    sanitize_ai_error,
)
from src.ai_providers import AIAssistant


class TestCreditQuotaDetection(unittest.TestCase):
    def test_402_http_error_is_credit_error(self):
        response = requests.Response()
        response.status_code = 402
        error = requests.HTTPError("402 Client Error: Payment Required")
        error.response = response
        self.assertTrue(is_credit_or_quota_error(error))

    def test_quota_text_is_credit_error(self):
        self.assertTrue(is_credit_or_quota_error(text="insufficient_quota"))
        self.assertTrue(is_credit_or_quota_error(text="Kredi veya kota yetersiz (OLLAMA)"))

    def test_generic_error_is_not_credit_error(self):
        self.assertFalse(is_credit_or_quota_error(text="502 bad gateway"))

    def test_credit_message_has_provider_and_hint(self):
        message = credit_quota_message("ollama")
        self.assertIn("Ollama", message)
        self.assertIn("Kredi veya kota yetersiz", message)
        self.assertIn("Sağlayıcıyı değiştirin", message)
        self.assertIn("kredi yükleyin", message)

    def test_raw_exception_text_is_not_exposed(self):
        error = RuntimeError("secret-raw-payment-detail-402")
        message = ai_error_message(error, provider="groq")
        self.assertIn("Groq", message)
        self.assertIn("Kredi veya kota yetersiz", message)
        self.assertNotIn("secret-raw-payment-detail", message)

    def test_sanitize_keeps_friendly_message(self):
        friendly = credit_quota_message("nim")
        self.assertEqual(sanitize_ai_error(friendly, "nim"), friendly)
        sanitized = sanitize_ai_error("some raw failure", "nim")
        self.assertNotIn("some raw failure", sanitized)
        self.assertIn("NVIDIA NIM", sanitized)


class TestMakeRequestCreditError(unittest.TestCase):
    def _assistant(self):
        assistant = object.__new__(AIAssistant)
        assistant.client_preference = "ollama"
        assistant.provider = "ollama"
        assistant.max_tokens = 2048
        assistant.temperature = 0.3
        assistant.last_request_time = 0
        assistant.request_delay = 0
        assistant.ollama_client = object()
        assistant.cohere_client = None
        assistant.groq_client = None
        assistant.nim_client = None
        assistant.last_request_fallback = False
        assistant.last_provider_used = ""
        return assistant

    def test_http_402_returns_provider_message_with_hint(self):
        assistant = self._assistant()

        def dispatch(provider, *args, **kwargs):
            response = requests.Response()
            response.status_code = 402
            response._content = b'{"error": "payment required"}'
            error = requests.HTTPError("402 Client Error: Payment Required")
            error.response = response
            raise error

        assistant._dispatch_provider_request = dispatch
        result = assistant.make_request("paragraf")
        self.assertIn("Ollama", result)
        self.assertIn("Kredi veya kota yetersiz", result)
        self.assertIn("Sağlayıcıyı değiştirin", result)
        self.assertNotIn("Client Error", result)
        self.assertNotIn("payment required", result)

    def test_generic_error_hides_raw_text(self):
        assistant = self._assistant()

        def dispatch(provider, *args, **kwargs):
            raise RuntimeError("raw-db-password-error")

        assistant._dispatch_provider_request = dispatch
        result = assistant.make_request("paragraf")
        self.assertIn("Ollama", result)
        self.assertNotIn("raw-db-password-error", result)


if __name__ == "__main__":
    unittest.main()
