#!/usr/bin/env python3
"""Cümle analizi dışa aktarma testleri (HTML ve Anki CSV)."""

import csv
import importlib.util
import os
import sys
import tempfile
import types
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "src")
if SRC not in sys.path:
    sys.path.insert(0, SRC)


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
    tmp_dir = tempfile.mkdtemp(prefix="kelimeogren-export-test-")
    old_data_dir = os.environ.get("KELIMEOGREN_DATA_DIR")
    os.environ["KELIMEOGREN_DATA_DIR"] = tmp_dir
    try:
        spec = importlib.util.spec_from_file_location(
            "kelime_ogren_export_app",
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


SAMPLE_SAVED = {
    "key": "s_demo",
    "sentence": "The bank was closed.",
    "translation": "Banka kapalıydı.",
    "grammar": {"structure": "Subject + Verb", "tense": "Past Simple", "voice": "Passive"},
    "words": [
        {"word": "bank", "meaning": "banka", "element": "özne"},
        {"word": "closed", "meaning": "kapalı", "element": "yüklem"},
    ],
}


class TestExport(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.module = _load_app_module()
        if cls.module is None:
            raise unittest.SkipTest("Uygulama bağımlılıkları eksik")

    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="kelimeogren-export-out-")

    def _new_loader(self):
        return object.__new__(self.module.WordDataLoader)

    # --- build_analysis_html ---

    def test_html_contains_all_sections(self):
        page = self.module.build_analysis_html(
            "The bank was closed.",
            "Banka kapalıydı.",
            {"structure": "Subject + Verb", "tense": "Past Simple"},
            SAMPLE_SAVED["words"],
        )
        self.assertIn("<!DOCTYPE html>", page)
        self.assertIn('charset="utf-8"', page)
        self.assertIn("The bank was closed.", page)
        self.assertIn("Banka kapalıydı.", page)
        self.assertIn("Yapı", page)
        self.assertIn("Subject + Verb", page)
        self.assertIn("Zaman", page)
        self.assertIn("Past Simple", page)
        self.assertIn("<td>bank</td>", page)
        self.assertIn("<td>banka</td>", page)
        self.assertIn("<td>özne</td>", page)
        self.assertIn("Cümle Öğesi", page)

    def test_html_escapes_user_content(self):
        page = self.module.build_analysis_html(
            '<script>alert("x")</script> & "test"',
            "Çeviri <b>yok</b>",
            {},
            [{"word": "<img src=x>", "meaning": "a&b", "element": ""}],
        )
        self.assertNotIn("<script>", page)
        self.assertIn("&lt;script&gt;", page)
        self.assertIn("&amp;", page)
        self.assertNotIn("<img src=x>", page)

    def test_html_omits_empty_sections(self):
        page = self.module.build_analysis_html("Only sentence.", "", {}, [])
        self.assertIn("Only sentence.", page)
        self.assertNotIn("Türkçe Çeviri", page)
        self.assertNotIn("Dilbilgisi", page)
        self.assertNotIn("Kelimeler", page)

    def test_html_accepts_turkish_grammar_labels_and_tuples(self):
        page = self.module.build_analysis_html(
            "Sentence.", "", {"Yapı": "SV", "Zaman": "Present"}, [("word", "kelime", "özne")],
        )
        self.assertIn("Yapı", page)
        self.assertIn("Present", page)
        self.assertIn("<td>word</td>", page)

    # --- export_saved_analysis_to_html ---

    def test_export_html_writes_file(self):
        loader = self._new_loader()
        out = os.path.join(self.tmp, "analiz.html")
        self.assertTrue(loader.export_saved_analysis_to_html(SAMPLE_SAVED, out))
        self.assertTrue(os.path.isfile(out))
        with open(out, encoding="utf-8") as f:
            content = f.read()
        self.assertIn("Banka kapalıydı.", content)
        self.assertIn("Past Simple", content)
        self.assertIn("<td>closed</td>", content)

    def test_export_html_returns_false_on_bad_path(self):
        loader = self._new_loader()
        bad = os.path.join(self.tmp, "no_such_dir", "x", "analiz.html")
        self.assertFalse(loader.export_saved_analysis_to_html(SAMPLE_SAVED, bad))

    # --- export_saved_analysis_to_anki_csv ---

    def test_export_anki_csv_writes_rows(self):
        loader = self._new_loader()
        out = os.path.join(self.tmp, "anki.csv")
        self.assertTrue(loader.export_saved_analysis_to_anki_csv(SAMPLE_SAVED, out))
        with open(out, encoding="utf-8", newline="") as f:
            rows = list(csv.reader(f, delimiter=";"))
        self.assertEqual(rows[0], ["Front", "Back", "Example"])
        self.assertEqual(rows[1], ["bank", "banka", "The bank was closed."])
        self.assertEqual(rows[2], ["closed", "kapalı", "The bank was closed."])
        self.assertEqual(len(rows), 3)

    def test_export_anki_csv_skips_invalid_words(self):
        loader = self._new_loader()
        saved = {
            "sentence": "Some sentence.",
            "words": [{"word": "", "meaning": "bos"}, "bozuk", {"word": "ok", "meaning": "tamam"}],
        }
        out = os.path.join(self.tmp, "anki2.csv")
        self.assertTrue(loader.export_saved_analysis_to_anki_csv(saved, out))
        with open(out, encoding="utf-8", newline="") as f:
            rows = list(csv.reader(f, delimiter=";"))
        self.assertEqual(rows[1:], [["ok", "tamam", "Some sentence."]])

    def test_export_anki_csv_returns_false_on_bad_path(self):
        loader = self._new_loader()
        bad = os.path.join(self.tmp, "missing_dir", "anki.csv")
        self.assertFalse(loader.export_saved_analysis_to_anki_csv(SAMPLE_SAVED, bad))


if __name__ == "__main__":
    unittest.main()
