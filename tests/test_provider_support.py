#!/usr/bin/env python3
"""Sağlayıcı yönlendirme testleri (Groq / NVIDIA NIM).

make_request'in sağlayıcı guardini ve get_core_meaning dağıtımını doğrular.
"""

import importlib.util
import os
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "src")
if SRC not in sys.path:
    sys.path.insert(0, SRC)


def _load_app_module():
    tmp_dir = tempfile.mkdtemp(prefix="kelimeogren-provider-test-")
    old_data_dir = os.environ.get("KELIMEOGREN_DATA_DIR")
    os.environ["KELIMEOGREN_DATA_DIR"] = tmp_dir
    try:
        spec = importlib.util.spec_from_file_location(
            "kelime_ogren_provider_app",
            os.path.join(ROOT, "kelime_ogren-v101.py"),
        )
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module
    except (ImportError, SystemExit):
        return None
    finally:
        if old_data_dir is None:
            os.environ.pop("KELIMEOGREN_DATA_DIR", None)
        else:
            os.environ["KELIMEOGREN_DATA_DIR"] = old_data_dir


class TestProviderRouting(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.module = _load_app_module()
        if cls.module is None:
            raise unittest.SkipTest("Uygulama bağımlılıkları eksik")

    def _new_assistant(self, preference):
        assistant = object.__new__(self.module.AIAssistant)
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
        self.assertIn("client aktif değil", result)

    def test_get_core_meaning_unknown_provider(self):
        assistant = self._new_assistant("gemini")
        self.assertEqual(assistant.get_core_meaning("river"), "Desteklenmeyen sağlayıcı.")


class TestOllamaRetiredModelMigration(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.module = _load_app_module()
        if cls.module is None:
            raise unittest.SkipTest("Uygulama bağımlılıkları eksik")

    def _new_assistant(self):
        assistant = object.__new__(self.module.AIAssistant)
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
        retired = self.module.AIAssistant._parse_retired_ollama_model(
            "cogito-2.1:671b was retired on June 16, 2026."
        )
        self.assertEqual(retired, "cogito-2.1:671b")
        retired2 = self.module.AIAssistant._parse_retired_ollama_model(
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

    @classmethod
    def setUpClass(cls):
        cls.module = _load_app_module()
        if cls.module is None:
            raise unittest.SkipTest("Uygulama bağımlılıkları eksik")

    def _new_assistant(self, preference):
        assistant = object.__new__(self.module.AIAssistant)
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
        self.assertTrue(self.module.AIAssistant._is_model_error(E()))
        self.assertTrue(self.module.AIAssistant._is_model_error(
            Exception("The model `x` does not exist or you do not have access to it.")
        ))
        self.assertTrue(self.module.AIAssistant._is_model_error(
            Exception("cogito-2.1:671b was retired on June 16, 2026.")
        ))
        self.assertFalse(self.module.AIAssistant._is_model_error(Exception("rate limited")))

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
        self.assertTrue(self.module.AIAssistant._is_ai_error_response("❌ Ollama client aktif değil."))
        self.assertTrue(self.module.AIAssistant._is_ai_error_response("AI isteği zaman aşımı (GROQ): ..."))
        self.assertFalse(self.module.AIAssistant._is_ai_error_response('[words]\nwords = []'))
        self.assertFalse(self.module.AIAssistant._is_ai_error_response(None))


class TestProviderRequestFallback(unittest.TestCase):
    """Aktif sağlayıcı yok/başarısızsa sonrakine geçiş testleri."""

    @classmethod
    def setUpClass(cls):
        cls.module = _load_app_module()
        if cls.module is None:
            raise unittest.SkipTest("Uygulama bağımlılıkları eksik")

    def _new_assistant(self, preference):
        assistant = object.__new__(self.module.AIAssistant)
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
        self.assertIn("client aktif değil", result)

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
        self.assertIn("HTTP hatası", result)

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


if __name__ == "__main__":
    unittest.main()