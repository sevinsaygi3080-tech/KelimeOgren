#!/usr/bin/env python3
"""Çevrimdışı / önbellekli çalışma testleri."""

import importlib.util
import os
import stat
import sys
import tempfile
import types
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "src")
if SRC not in sys.path:
    sys.path.insert(0, SRC)

try:
    import tomli_w  # noqa: F401
    HAVE_TOMLI_W = True
except ImportError:
    HAVE_TOMLI_W = False


def _ensure_tenacity_stub():
    if "tenacity" in sys.modules:
        return
    try:
        import tenacity  # noqa: F401
        return
    except ImportError:
        pass
    stub = types.ModuleType("tenacity")
    stub.retry = lambda *a, **k: (lambda func: func)
    stub.stop_after_attempt = lambda *a, **k: None
    stub.wait_exponential = lambda *a, **k: None
    stub.retry_if_exception_type = lambda *a, **k: None
    sys.modules["tenacity"] = stub


def _load_app_module():
    _ensure_tenacity_stub()
    tmp_dir = tempfile.mkdtemp(prefix="kelimeogren-offline-test-")
    old_data_dir = os.environ.get("KELIMEOGREN_DATA_DIR")
    os.environ["KELIMEOGREN_DATA_DIR"] = tmp_dir
    try:
        spec = importlib.util.spec_from_file_location(
            "kelime_ogren_offline_app",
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


class TestOfflineMode(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.module = _load_app_module()
        if cls.module is None:
            raise unittest.SkipTest("Uygulama bağımlılıkları eksik")

    def _new_assistant(self, **clients):
        assistant = object.__new__(self.module.AIAssistant)
        for name in ("groq_client", "cohere_client", "ollama_client", "nim_client"):
            setattr(assistant, name, clients.get(name))
        return assistant

    def _new_viewer(self, assistant):
        viewer = object.__new__(self.module.WordExplanationViewer)
        viewer.ai_assistant = assistant
        viewer.explanations = {}
        return viewer

    # --- Sağlayıcı kullanılabilirlik kontrolü ---

    def test_has_available_provider_false_when_no_clients(self):
        self.assertFalse(self._new_assistant().has_available_provider())

    def test_has_available_provider_true_for_each_provider(self):
        for name in ("groq_client", "cohere_client", "ollama_client", "nim_client"):
            assistant = self._new_assistant(**{name: object()})
            self.assertTrue(assistant.has_available_provider(), name)

    def test_mainapp_has_ai_client_uses_helper(self):
        available = self._new_assistant(groq_client=object())
        dummy = types.SimpleNamespace(
            data_loader=types.SimpleNamespace(ai_assistant=available)
        )
        self.assertTrue(self.module.MainApp._has_ai_client(dummy))

        unavailable = self._new_assistant()
        dummy = types.SimpleNamespace(
            data_loader=types.SimpleNamespace(ai_assistant=unavailable)
        )
        self.assertFalse(self.module.MainApp._has_ai_client(dummy))

    # --- Bağlam açıklaması önbelleği ---

    def test_context_explanation_offline_without_cache(self):
        viewer = self._new_viewer(self._new_assistant())
        result = viewer.get_ai_explanation_for_word_in_context("bank", "The bank was closed.")
        self.assertIn("AI açıklaması alınamadı", result)

    @unittest.skipUnless(HAVE_TOMLI_W, "tomli_w yok")
    def test_context_explanation_saved_to_cache_and_used_offline(self):
        online = self._new_assistant(groq_client=object())
        calls = []

        def fake_request(prompt, **kwargs):
            calls.append(prompt)
            return "Bağlam cevabı: bank = banka"

        online.make_request = fake_request
        viewer = self._new_viewer(online)

        first = viewer.get_ai_explanation_for_word_in_context("bank", "The bank was closed.")
        self.assertEqual(first, "Bağlam cevabı: bank = banka")
        self.assertEqual(len(calls), 1)

        # AI kapalı (çevrimdışı): önbellekteki cevap dönmeli, AI çağrılmamalı
        viewer.ai_assistant = self._new_assistant()
        second = viewer.get_ai_explanation_for_word_in_context("bank", "The bank was closed.")
        self.assertIn("Bağlam cevabı: bank = banka", second)
        self.assertIn("Önbellekten", second)

    # --- Kelime açıklaması önbelleği ---

    @unittest.skipUnless(HAVE_TOMLI_W, "tomli_w yok")
    def test_word_cache_roundtrip(self):
        viewer = self._new_viewer(self._new_assistant())
        viewer._save_word_to_cache("harvest", {
            "explanation": "Hasat etmek",
            "synonyms": "reap, gather",
            "examples": ["They harvest the wheat."],
        })
        cached = viewer.get_cached_explanation("Harvest")
        self.assertIsInstance(cached, dict)
        self.assertEqual(cached["explanation"], "Hasat etmek")
        self.assertEqual(cached["examples"], ["They harvest the wheat."])

    @unittest.skipUnless(HAVE_TOMLI_W, "tomli_w yok")
    def test_flashcard_load_ai_enrichment_offline_uses_cache(self):
        viewer = self._new_viewer(self._new_assistant())
        viewer._save_word_to_cache("harvest", {
            "explanation": "Hasat etmek",
            "synonyms": "reap",
            "examples": ["They harvest the wheat."],
            "visual_hint": "Tarla resmi",
        })
        dummy = types.SimpleNamespace(explanation_viewer=viewer)
        result = self.module.FlashcardMode.load_ai_enrichment(dummy, "harvest", "They harvest wheat.")
        self.assertEqual(result["explanation"], "Hasat etmek")
        self.assertEqual(result["visual_hint"], "Tarla resmi")

    # --- Zaman Gezgini kayıtlı analizi ---

    def test_get_cached_core_meaning_returns_latest(self):
        path = self.module.data_path("zaman_gezgini_analizleri.toml")
        with open(path, "w", encoding="utf-8") as f:
            f.write('[BANK_1000]\ntimestamp = "2026-01-01 10:00:00"\ncontent = "eski analiz"\n\n')
            f.write('[BANK_2000]\ntimestamp = "2026-01-02 10:00:00"\ncontent = "yeni analiz"\n\n')
            f.write('[RIVER_3000]\ntimestamp = "2026-01-03 10:00:00"\ncontent = "nehir"\n\n')
        viewer = self._new_viewer(self._new_assistant())
        self.assertEqual(viewer.get_cached_core_meaning("bank"), "yeni analiz")
        self.assertIsNone(viewer.get_cached_core_meaning("missing-word"))

    # --- Kayıtlı cümle analizi (çevrimdışı) ---

    def _new_loader(self):
        return object.__new__(self.module.WordDataLoader)

    def test_saved_sentence_analysis_found(self):
        loader = self._new_loader()
        path = self.module.data_path("kelimeler.toml")
        with open(path, "w", encoding="utf-8") as f:
            f.write(
                '[s_abc123]\n'
                'original_sentence = "The bank was closed."\n'
                'timestamp = "2026-01-01 10:00:00"\n'
                'type = "sentence_analysis"\n'
                'grammar_structure = "Subject + Verb"\n'
                'grammar_tense = "Past Simple"\n'
                'grammar_voice = "Passive"\n'
                'translation = "Banka kapalıydı."\n'
                'ai_provider = "groq"\n\n'
                '[[s_abc123.words]]\n'
                'word = "bank"\n'
                'meaning = "banka"\n'
                'element = "özne"\n'
            )
        saved = loader.get_saved_sentence_analysis("  the bank   was closed. ")
        self.assertIsNotNone(saved)
        self.assertEqual(saved["key"], "s_abc123")
        self.assertEqual(saved["translation"], "Banka kapalıydı.")
        self.assertEqual(saved["grammar"]["tense"], "Past Simple")
        self.assertEqual(saved["words"][0]["word"], "bank")

        text = loader.format_saved_analysis(saved)
        self.assertIn("Banka kapalıydı.", text)
        self.assertIn("Zaman: Past Simple", text)
        self.assertIn("bank: banka (özne)", text)

        self.assertIsNone(loader.get_saved_sentence_analysis("Unknown sentence."))

    def test_saved_sentence_analysis_handles_missing_file(self):
        loader = self._new_loader()
        missing = self.module.data_path("does_not_exist.toml")
        self.assertIsNone(loader.get_saved_sentence_analysis("Any sentence.", filename="does_not_exist.toml"))
        self.assertFalse(os.path.exists(missing))
        self.assertEqual(loader.format_saved_analysis(None), "")


if __name__ == "__main__":
    unittest.main()
