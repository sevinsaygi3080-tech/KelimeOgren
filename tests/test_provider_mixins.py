#!/usr/bin/env python3
"""AI sağlayıcı mixin modülleri için doğrudan testler."""

import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from src.ai_providers import AIAssistant
from src.provider_client_init import ProviderClientInitMixin
from src.provider_model_management import ProviderModelManagementMixin
from src.provider_request_routing import ProviderRequestRoutingMixin


class TestProviderRequestRoutingMixin(unittest.TestCase):
    def test_is_ai_error_response_detects_error_text(self):
        self.assertTrue(ProviderRequestRoutingMixin._is_ai_error_response("❌ hata"))
        self.assertTrue(ProviderRequestRoutingMixin._is_ai_error_response("AI isteği başarısız"))
        self.assertTrue(ProviderRequestRoutingMixin._is_ai_error_response("x sağlayıcısı desteklenmiyor"))
        self.assertFalse(ProviderRequestRoutingMixin._is_ai_error_response("normal yanıt"))
        self.assertFalse(ProviderRequestRoutingMixin._is_ai_error_response(None))

    def test_is_model_error_detects_model_errors(self):
        class E:
            status_code = 404

        self.assertTrue(ProviderRequestRoutingMixin._is_model_error(E()))
        self.assertTrue(ProviderRequestRoutingMixin._is_model_error(Exception("model does not exist")))
        self.assertTrue(ProviderRequestRoutingMixin._is_model_error(Exception("was retired")))
        self.assertFalse(ProviderRequestRoutingMixin._is_model_error(Exception("timeout")))

    def test_ollama_response_text_from_object_and_dict(self):
        class Msg:
            content = "merhaba"

        class Resp:
            message = Msg()

        self.assertEqual(ProviderRequestRoutingMixin._ollama_response_text(Resp()), "merhaba")
        self.assertEqual(ProviderRequestRoutingMixin._ollama_response_text({"message": {"content": "selam"}}), "selam")
        self.assertEqual(ProviderRequestRoutingMixin._ollama_response_text({}), "")

    def test_provider_request_order_prefers_active(self):
        assistant = object.__new__(AIAssistant)
        assistant.PROVIDER_FALLBACK_ORDER = ("ollama", "cohere", "groq", "nim")
        assistant.client_preference = "groq"
        assistant.ollama_client = object()
        assistant.cohere_client = None
        assistant.groq_client = object()
        assistant.nim_client = object()
        self.assertEqual(assistant._provider_request_order(), ["groq", "ollama", "nim"])


class TestProviderModelManagementMixin(unittest.TestCase):
    def test_normalize_model_name_removes_cloud_suffix(self):
        self.assertEqual(ProviderModelManagementMixin._normalize_model_name("glm-5:cloud"), "glm-5")
        self.assertEqual(ProviderModelManagementMixin._normalize_model_name("glm-5-cloud"), "glm-5")
        self.assertEqual(ProviderModelManagementMixin._normalize_model_name("  X  "), "x")

    def test_extract_and_filter_model_ids(self):
        class Item:
            def __init__(self, model_id):
                self.id = model_id

        class Listing:
            data = [Item("llama-chat"), Item("whisper-large"), Item("embed-v1")]

        ids = ProviderModelManagementMixin._extract_model_ids(Listing())
        self.assertEqual(ids, ["llama-chat", "whisper-large", "embed-v1"])
        self.assertEqual(ProviderModelManagementMixin._filter_chat_models(ids), ["llama-chat"])

    def test_parse_retired_ollama_model(self):
        retired = ProviderModelManagementMixin._parse_retired_ollama_model(
            "cogito-2.1:671b was retired on June 16, 2026."
        )
        self.assertEqual(retired, "cogito-2.1:671b")

    def test_discover_groq_model_prefers_llama(self):
        assistant = object.__new__(AIAssistant)

        class Models:
            def list(self):
                class Item:
                    def __init__(self, mid):
                        self.id = mid

                class Result:
                    data = [Item("gemma2-9b-it"), Item("llama-3.1-8b-instant")]

                return Result()

        class Client:
            models = Models()

        assistant.groq_client = Client()
        self.assertEqual(assistant._discover_groq_model(), "llama-3.1-8b-instant")


class TestProviderClientInitMixin(unittest.TestCase):
    def test_set_api_key_rejects_empty(self):
        assistant = object.__new__(AIAssistant)
        assistant.client_preference = "groq"
        self.assertFalse(ProviderClientInitMixin.set_api_key(assistant, "   ", "groq"))

    def test_set_api_key_rejects_unknown_provider(self):
        assistant = object.__new__(AIAssistant)
        assistant.client_preference = "groq"
        self.assertFalse(ProviderClientInitMixin.set_api_key(assistant, "abc123456789012345678901234567890", "unknown"))


class TestProviderFacadeInheritance(unittest.TestCase):
    def test_ai_assistant_inherits_provider_mixins(self):
        self.assertTrue(issubclass(AIAssistant, ProviderClientInitMixin))
        self.assertTrue(issubclass(AIAssistant, ProviderModelManagementMixin))
        self.assertTrue(issubclass(AIAssistant, ProviderRequestRoutingMixin))


if __name__ == "__main__":
    unittest.main()
