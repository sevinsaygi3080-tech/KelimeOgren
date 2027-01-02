#!/usr/bin/env python3
"""Sağlayıcı yönlendirme testleri (Groq / NVIDIA NIM).

make_request'in sağlayıcı guardini ve get_core_meaning dağıtımını doğrular.
"""

import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from src.ai_providers import (
    FALLBACK_PROVIDER_NOTICE,
    AIAssistant,
    provider_fallback_notice,
    with_provider_notice,
)


class TestProviderRouting(unittest.TestCase):
    def _new_assistant(self, preference):
        assistant = object.__new__(AIAssistant)
        assistant.client_preference = preference
        assistant.provider = preference
        assistant.max_tokens = 2048
        assistant.temperature = 0.3
        assistant.last_request_time = 0
        assistant.request_delay = 0
        assistant.ollama_client = None
        assistant.cohere_client = None
        assistant.groq_client = None
        assistant.nim_client = None
        return assistant

    def test_make_request_allows_nim(self):
        assistant = self._new_assistant("nim")
        assistant.nim_client = object()
        assistant._make_nim_request = (
            lambda prompt, max_tokens, temperature, timeout, system: "NIM yanıtı"
        )
        result = assistant.make_request("paragraf analizi")
        self.assertEqual(result, "NIM yanıtı")

    def test_make_request_rejects_unknown_provider(self):
        assistant = self._new_assistant("gemini")
        called = []

        def boom(*args, **kwargs):
            called.append(args)
            raise AssertionError("bilinmeyen sağlayıcı çağrılmamalı")

        assistant._make_nim_request = boom
        assistant._make_groq_request = boom
        assistant._make_cohere_request = boom
        assistant._make_ollama_request = boom
        result = assistant.make_request("test")
        self.assertIn("desteklenmiyor", result)
        self.assertEqual(called, [])

    def test_get_core_meaning_routes_groq_and_nim(self):
        for preference, client_attr in (("groq", "groq_client"), ("nim", "nim_client")):
            assistant = self._new_assistant(preference)
            setattr(assistant, client_attr, object())
            captured = {}

            def fake_make_request(prompt, **kwargs):
                captured["prompt"] = prompt
                return "TOHUM"

            assistant.make_request = fake_make_request
            result = assistant.get_core_meaning("river")
            self.assertEqual(result, "TOHUM")
            self.assertIn("river", captured["prompt"])

    def test_get_core_meaning_reports_missing_client(self):
        assistant = self._new_assistant("nim")
        result = assistant.get_core_meaning("river")
        self.assertIn("NVIDIA NIM", result)
        self.assertIn("API anahtarı", result)

    def test_get_core_meaning_unknown_provider(self):
        assistant = self._new_assistant("gemini")
        result = assistant.get_core_meaning("river")
        self.assertIn("Sağlayıcı seçilmedi", result)


class TestOllamaRetiredModelMigration(unittest.TestCase):
    def _new_assistant(self):
        assistant = object.__new__(AIAssistant)
        assistant.client_preference = "ollama"
        assistant.provider = "ollama"
        assistant.max_tokens = 2048
        assistant.temperature = 0.3
        assistant.last_request_time = 0
        assistant.request_delay = 0
        assistant.ollama_client = None
        assistant.cohere_client = None
        assistant.groq_client = None
        assistant.nim_client = None
        assistant.api_keys = {}
        assistant.ollama_model = "cogito-2.1:671b-cloud"
        assistant.ollama_api_key = ""
        assistant.load_api_keys = lambda: assistant.api_keys
        assistant.api_keys = {}
        assistant.saved = []
        assistant.save_api_keys = lambda keys: (assistant.saved.append(dict(keys)) or True)
        return assistant

    def test_parse_retired_model_from_error(self):
        retired = AIAssistant._parse_retired_ollama_model(
            "cogito-2.1:671b was retired on June 16, 2026."
        )
        self.assertEqual(retired, "cogito-2.1:671b")
        retired2 = AIAssistant._parse_retired_ollama_model(
            "some-model:9b was retired on January 1, 2030."
        )
        self.assertEqual(retired2, "some-model:9b")

    def test_migrates_known_retired_model(self):
        assistant = self._new_assistant()

        class FakeError:
            status_code = 410
            def __init__(self, text):
                self.error = text

        error = FakeError(
            "cogito-2.1:671b-cloud was retired on June 16, 2026. "
            "Try glm-5.3-flash:cloud."
        )
        migrated = assistant._migrate_retired_ollama_model(error)
        self.assertTrue(migrated)
        self.assertEqual(assistant.ollama_model, "glm-5.3-flash:cloud")
        self.assertEqual(len(assistant.saved), 1)
        self.assertEqual(assistant.saved[0]["ollama_model"], "glm-5.3-flash:cloud")

    def test_non_retired_error_not_migrated(self):
        assistant = self._new_assistant()

        class FakeError:
            status_code = 500
            def __init__(self, text):
                self.error = text

        self.assertFalse(assistant._migrate_retired_ollama_model(FakeError("boom")))
        self.assertEqual(assistant.ollama_model, "cogito-2.1:671b-cloud")
        self.assertEqual(assistant.saved, [])

    def test_unknown_retired_model_not_migrated(self):
        assistant = self._new_assistant()

        class FakeError:
            status_code = 410
            def __init__(self, text):
                self.error = text

        self.assertFalse(
            assistant._migrate_retired_ollama_model(FakeError("mystery-model:3b was retired."))
        )
        self.assertEqual(assistant.ollama_model, "cogito-2.1:671b-cloud")
        self.assertEqual(assistant.saved, [])

    def test_ollama_default_template_model(self):
        source = None
        with open(os.path.join(ROOT, "src", "ai_providers.py"), encoding="utf-8") as f:
            source = f.read()
        self.assertIn('model = "glm-5.3-flash:cloud"', source)
        self.assertNotIn('model = "cogito-2.1:671b-cloud"', source)


class TestModelAutoRecovery(unittest.TestCase):
    """Model hatalarında otomatik model keşfi / değiştirme testleri."""

    def _new_assistant(self, preference):
        assistant = object.__new__(AIAssistant)
        assistant.client_preference = preference
        assistant.provider = preference
        assistant.max_tokens = 2048
        assistant.temperature = 0.3
        assistant.last_request_time = 0
        assistant.request_delay = 0
        assistant.ollama_client = None
        assistant.cohere_client = None
        assistant.groq_client = None
        assistant.nim_client = None
        assistant.api_keys = {}
        assistant.ollama_model = "cogito-2.1:671b-cloud"
        assistant.groq_model = "meta-llama/llama-4-scout-17b-16e-instruct"
        assistant.nim_model = "meta/llama-3.1-8b-instruct"
        assistant.saved = []
        assistant.load_api_keys = lambda: {}
        assistant.save_api_keys = lambda keys: (assistant.saved.append(dict(keys)) or True)
        return assistant

    def test_is_model_error_detection(self):
        class E:
            status_code = 404
        self.assertTrue(AIAssistant._is_model_error(E()))
        self.assertTrue(AIAssistant._is_model_error(
            Exception("The model `x` does not exist or you do not have access to it.")
        ))
        self.assertTrue(AIAssistant._is_model_error(
            Exception("cogito-2.1:671b was retired on June 16, 2026.")
        ))
        self.assertFalse(AIAssistant._is_model_error(Exception("rate limited")))

    def test_ollama_suggested_model_from_error(self):
        assistant = self._new_assistant("ollama")

        class E:
            status_code = 410
            def __init__(self, text):
                self.error = text

        error = E("cogito-2.1:671b was retired on June 16, 2026. Try glm-5.3-flash:cloud.")
        migrated = assistant._migrate_retired_ollama_model(error)
        self.assertTrue(migrated)
        self.assertEqual(assistant.ollama_model, "glm-5.3-flash:cloud")
        self.assertEqual(assistant.saved[0]["ollama_model"], "glm-5.3-flash:cloud")

    def test_groq_model_discovery(self):
        assistant = self._new_assistant("groq")

        class FakeModels:
            def list(self):
                class Item:
                    def __init__(self, mid):
                        self.id = mid
                class Result:
                    data = [Item("llama-3.1-8b-instant"), Item("gemma2-9b-it")]
                return Result()

        class FakeClient:
            models = FakeModels()

        assistant.groq_client = FakeClient()
        self.assertEqual(assistant._discover_groq_model(), "llama-3.1-8b-instant")

    def test_nim_model_discovery(self):
        assistant = self._new_assistant("nim")

        class FakeModels:
            def list(self):
                class Item:
                    def __init__(self, mid):
                        self.id = mid
                class Result:
                    data = [Item("meta/llama-3.3-70b-instruct"), Item("other/model")]
                return Result()

        class FakeClient:
            models = FakeModels()

        assistant.nim_client = FakeClient()
        self.assertEqual(assistant._discover_nim_model(), "meta/llama-3.3-70b-instruct")

    def test_nim_model_error_triggers_discovery_and_retry(self):
        assistant = self._new_assistant("nim")

        class FakeModels:
            def list(self):
                class Item:
                    def __init__(self, mid):
                        self.id = mid
                class Result:
                    data = [Item("meta/llama-3.3-70b-instruct")]
                return Result()

        class FakeClient:
            models = FakeModels()

            def __init__(self):
                self.calls = []

            @property
            def chat(self):
                return self

            @property
            def completions(self):
                return self

            def create(self, **kwargs):
                self.calls.append(kwargs["model"])
                if kwargs["model"] == "meta/llama-3.1-8b-instruct":
                    raise Exception("Error code: 410")
                message = type("M", (), {"content": "NIM YANIT"})()
                choice = type("C", (), {"message": message})()
                return type("R", (), {"choices": [choice]})()

        assistant.nim_client = FakeClient()
        result = assistant._make_nim_request("test", 100, 0.3)
        self.assertIn("NIM YANIT", result)
        self.assertEqual(assistant.nim_model, "meta/llama-3.3-70b-instruct")
        self.assertEqual(assistant.nim_client.calls, ["meta/llama-3.1-8b-instruct", "meta/llama-3.3-70b-instruct"])

    def test_error_response_detector(self):
        self.assertTrue(AIAssistant._is_ai_error_response("❌ Ollama client aktif değil."))
        self.assertTrue(AIAssistant._is_ai_error_response("AI isteği zaman aşımı (GROQ): ..."))
        self.assertFalse(AIAssistant._is_ai_error_response('[words]\nwords = []'))
        self.assertFalse(AIAssistant._is_ai_error_response(None))


class TestProviderRequestFallback(unittest.TestCase):
    """Aktif sağlayıcı yok/başarısızsa sonrakine geçiş testleri."""

    def _new_assistant(self, preference):
        assistant = object.__new__(AIAssistant)
        assistant.client_preference = preference
        assistant.provider = preference
        assistant.max_tokens = 2048
        assistant.temperature = 0.3
        assistant.last_request_time = 0
        assistant.request_delay = 0
        assistant.ollama_client = None
        assistant.cohere_client = None
        assistant.groq_client = None
        assistant.nim_client = None
        assistant.api_keys = {}
        assistant.ollama_model = "glm-5.3-flash:cloud"
        assistant.groq_model = "llama-3.1-8b-instant"
        assistant.cohere_model = "command-a-03-2025"
        assistant.nim_model = "meta/llama-3.1-8b-instruct"
        return assistant

    def test_missing_active_client_falls_back(self):
        """Aktif sağlayıcının client'ı yoksa sonraki sağlayıcı denenir."""
        assistant = self._new_assistant("ollama")
        assistant.cohere_client = object()
        assistant._dispatch_provider_request = (
            lambda provider, *a, **k: "COHERE yanıtı" if provider == "cohere" else None
        )
        result = assistant.make_request("paragraf")
        self.assertEqual(result, "COHERE yanıtı")
        self.assertEqual(assistant.client_preference, "cohere")

    def test_failing_active_provider_falls_back(self):
        """Aktif sağlayıcı exception atarsa sonraki sağlayıcı denenir."""
        import requests as req_lib

        assistant = self._new_assistant("groq")
        assistant.groq_client = object()
        assistant.nim_client = object()

        def dispatch(provider, *args, **kwargs):
            if provider == "groq":
                raise req_lib.exceptions.ConnectionError("groq unreachable")
            return "NIM yanıtı"

        assistant._dispatch_provider_request = dispatch
        result = assistant.make_request("paragraf")
        self.assertEqual(result, "NIM yanıtı")
        self.assertEqual(assistant.client_preference, "nim")

    def test_no_provider_available_returns_error(self):
        assistant = self._new_assistant("ollama")
        result = assistant.make_request("paragraf")
        self.assertIn("Ollama", result)
        self.assertIn("API anahtarı", result)

    def test_all_providers_fail_returns_error(self):
        import requests as req_lib

        assistant = self._new_assistant("ollama")
        assistant.ollama_client = object()
        assistant.cohere_client = object()
        assistant._dispatch_provider_request = (
            lambda provider, *a, **k: (_ for _ in ()).throw(
                req_lib.exceptions.HTTPError("502 bad gateway")
            )
        )
        result = assistant.make_request("paragraf")
        self.assertIn("Sunucu hatası", result)

    def test_sdk_exception_triggers_fallback(self):
        """openai/groq/ollama SDK hataları da yedek sağlayıcıya geçişi tetiklemeli."""
        assistant = self._new_assistant("ollama")
        assistant.ollama_client = object()
        assistant.groq_client = object()

        def dispatch(provider, *args, **kwargs):
            if provider == "ollama":
                raise RuntimeError("ollama._types.ResponseError: 410 retired")
            return "GROQ yanıtı"

        assistant._dispatch_provider_request = dispatch
        result = assistant.make_request("paragraf")
        self.assertEqual(result, "GROQ yanıtı")
        self.assertEqual(assistant.client_preference, "groq")


class TestProviderFallbackNotice(unittest.TestCase):
    """Yedek sağlayıcı uyarısı ve sağlayıcı etiketi testleri."""

    def _assistant(self, preference="groq", model="llama-test"):
        assistant = object.__new__(AIAssistant)
        assistant.client_preference = preference
        assistant.provider = preference
        assistant.last_provider_used = ""
        assistant.last_request_fallback = False
        assistant.groq_model = model
        assistant.cohere_model = "command-a-03-2025"
        assistant.ollama_model = "glm-5.3-flash:cloud"
        assistant.nim_model = "meta/llama-3.1-8b-instruct"
        return assistant

    def test_no_fallback_returns_empty_notice(self):
        assistant = self._assistant()
        self.assertEqual(provider_fallback_notice(assistant), "")
        self.assertEqual(with_provider_notice("Yanıt", assistant), "Yanıt")

    def test_fallback_notice_is_prefixed(self):
        assistant = self._assistant()
        assistant.last_request_fallback = True
        self.assertEqual(provider_fallback_notice(assistant), FALLBACK_PROVIDER_NOTICE)
        self.assertEqual(
            with_provider_notice("Yanıt", assistant),
            f"{FALLBACK_PROVIDER_NOTICE}\n\nYanıt",
        )

    def test_notice_handles_missing_assistant_and_empty_content(self):
        self.assertEqual(provider_fallback_notice(None), "")
        self.assertEqual(with_provider_notice("Yanıt", None), "Yanıt")
        assistant = self._assistant()
        assistant.last_request_fallback = True
        self.assertEqual(with_provider_notice("", assistant), "")

    def test_provider_model_label_uses_last_used_provider(self):
        assistant = self._assistant()
        assistant.last_provider_used = "nim"
        self.assertEqual(
            assistant.provider_model_label(),
            "NVIDIA NIM | meta/llama-3.1-8b-instruct",
        )

    def test_provider_model_label_explicit_provider_and_no_fallback(self):
        assistant = self._assistant()
        self.assertEqual(assistant.provider_model_label("groq"), "Groq | llama-test")
        self.assertEqual(
            assistant.provider_model_label("cohere"),
            "Cohere | command-a-03-2025",
        )
        # Yedek bayrağı etiketi değiştirmez; etiket her zaman sade kalır.
        assistant.last_request_fallback = True
        self.assertEqual(assistant.provider_model_label("groq"), "Groq | llama-test")

    def test_reset_provider_status_clears_fallback(self):
        assistant = self._assistant()
        assistant.last_provider_used = "cohere"
        assistant.last_request_fallback = True
        assistant.reset_provider_status()
        self.assertEqual(assistant.last_provider_used, "")
        self.assertFalse(assistant.last_request_fallback)
        self.assertEqual(provider_fallback_notice(assistant), "")


class TestApiKeyStorage(unittest.TestCase):
    @unittest.skipIf(os.name == "nt", "Windows chmod izinlerini uygulamaz")
    def test_save_api_keys_writes_owner_only_file(self):
        import stat
        import tempfile
        from unittest.mock import patch

        with tempfile.TemporaryDirectory(prefix="kg-keys-") as tmp:
            toml_path = os.path.join(tmp, "api_keys.toml")
            # Var olan gevşek izinli dosya da sıkılaştırılmalı.
            with open(toml_path, "w", encoding="utf-8") as f:
                f.write("old")
            os.chmod(toml_path, 0o644)

            keys = {"groq": "gsk_test", "provider": "groq"}
            with patch("src.ai_providers.data_path", return_value=toml_path):
                ok = AIAssistant.save_api_keys(object(), keys)

            self.assertTrue(ok)
            mode = stat.S_IMODE(os.stat(toml_path).st_mode)
            self.assertEqual(mode, 0o600)
            with open(toml_path, "rb") as f:
                self.assertIn(b"gsk_test", f.read())


if __name__ == "__main__":
    unittest.main()