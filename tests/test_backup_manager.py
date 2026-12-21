#!/usr/bin/env python3
"""Gerçek yedekleme ve geri yükleme testleri."""

import importlib.util
import json
import os
import sys
import tempfile
import time
import types
import unittest
import zipfile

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
    tmp_dir = tempfile.mkdtemp(prefix="kelimeogren-backup-test-")
    old_data_dir = os.environ.get("KELIMEOGREN_DATA_DIR")
    os.environ["KELIMEOGREN_DATA_DIR"] = tmp_dir
    try:
        spec = importlib.util.spec_from_file_location(
            "kelime_ogren_backup_app",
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


class TestBackupManager(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.module = _load_app_module()
        if cls.module is None:
            raise unittest.SkipTest("Uygulama bağımlılıkları eksik")

    def setUp(self):
        self.user_dir = tempfile.mkdtemp(prefix="kg-user-")
        self.addCleanup(lambda: __import__("shutil").rmtree(self.user_dir, ignore_errors=True))
        os.makedirs(os.path.join(self.user_dir, "stats"))
        os.makedirs(os.path.join(self.user_dir, "backups"))
        os.makedirs(os.path.join(self.user_dir, "logs"))
        self.word_file = os.path.join(self.user_dir, "kelimeler.toml")
        with open(self.word_file, "w", encoding="utf-8") as f:
            f.write('[s_demo]\noriginal_sentence = "Hello world."\n')
        with open(os.path.join(self.user_dir, "stats", "learning_stats.toml"), "w", encoding="utf-8") as f:
            f.write('_streak = 3\n')
        with open(os.path.join(self.user_dir, "api_keys.toml"), "w", encoding="utf-8") as f:
            f.write('groq_api_key = "gizli"\n')
        with open(os.path.join(self.user_dir, "backups", "backup_20260101_000000.toml"), "w", encoding="utf-8") as f:
            f.write('eski = true\n')
        with open(os.path.join(self.user_dir, "logs", "app.log"), "w", encoding="utf-8") as f:
            f.write("log\n")
        self.manager = self.module.BackupManager(user_dir=self.user_dir)

    def test_backup_contains_real_data_and_excludes_secrets(self):
        backup_path = self.manager.create_backup(last_file=self.word_file, stats_summary="ozet")
        self.assertTrue(os.path.isfile(backup_path))
        with zipfile.ZipFile(backup_path) as zf:
            names = set(zf.namelist())
            self.assertIn("kelimeler.toml", names)
            self.assertIn("stats/learning_stats.toml", names)
            self.assertIn(self.manager.META_NAME, names)
            self.assertNotIn("api_keys.toml", names)
            self.assertFalse(any(n.startswith("backups/") for n in names))
            self.assertFalse(any(n.startswith("logs/") for n in names))
            meta = json.loads(zf.read(self.manager.META_NAME))
            self.assertEqual(meta["last_file"], self.word_file)
            self.assertEqual(meta["stats_summary"], "ozet")

    def test_restore_brings_back_deleted_and_modified_files(self):
        backup_path = self.manager.create_backup(last_file=self.word_file)
        os.unlink(self.word_file)
        with open(os.path.join(self.user_dir, "stats", "learning_stats.toml"), "w", encoding="utf-8") as f:
            f.write("bozuk\n")
        with open(os.path.join(self.user_dir, "api_keys.toml"), "w", encoding="utf-8") as f:
            f.write('groq_api_key = "yeni"\n')

        result = self.manager.restore_backup(os.path.basename(backup_path))

        self.assertGreaterEqual(result["files"], 2)
        with open(self.word_file, encoding="utf-8") as f:
            self.assertIn("Hello world.", f.read())
        with open(os.path.join(self.user_dir, "stats", "learning_stats.toml"), encoding="utf-8") as f:
            self.assertEqual(f.read(), "_streak = 3\n")
        with open(os.path.join(self.user_dir, "api_keys.toml"), encoding="utf-8") as f:
            self.assertEqual(f.read(), 'groq_api_key = "yeni"\n')
        self.assertEqual(result["word_file"], self.word_file)

    def test_external_file_is_backed_up_and_restored_into_user_dir(self):
        ext_dir = tempfile.mkdtemp(prefix="kg-ext-")
        self.addCleanup(lambda: __import__("shutil").rmtree(ext_dir, ignore_errors=True))
        ext_file = os.path.join(ext_dir, "disaridan.toml")
        with open(ext_file, "w", encoding="utf-8") as f:
            f.write('[s_x]\noriginal_sentence = "External."\n')

        backup_path = self.manager.create_backup(last_file=ext_file)
        with zipfile.ZipFile(backup_path) as zf:
            self.assertIn("_external/disaridan.toml", zf.namelist())

        result = self.manager.restore_backup(backup_path)
        restored_path = os.path.join(self.user_dir, "disaridan.toml")
        self.assertTrue(os.path.isfile(restored_path))
        self.assertEqual(result["word_file"], restored_path)

    def test_restore_rejects_old_toml_summary(self):
        old_name = "backup_20250101_120000.toml"
        with open(os.path.join(self.manager.backup_dir, old_name), "w", encoding="utf-8") as f:
            f.write("entries_count = 3\n")
        with self.assertRaises(ValueError):
            self.manager.restore_backup(old_name)

    def test_restore_ignores_zip_slip_entries(self):
        evil_backup = os.path.join(self.manager.backup_dir, "backup_20250102_120000.zip")
        with zipfile.ZipFile(evil_backup, "w") as zf:
            zf.writestr("../evil.txt", "kotu")
            zf.writestr("api_keys.toml", 'groq_api_key = "hack"\n')
            zf.writestr("kelimeler.toml", "iyi")
        result = self.manager.restore_backup(evil_backup)
        self.assertEqual(result["skipped"], 2)
        self.assertFalse(os.path.exists(os.path.join(os.path.dirname(self.user_dir), "evil.txt")))
        with open(os.path.join(self.user_dir, "api_keys.toml"), encoding="utf-8") as f:
            self.assertEqual(f.read(), 'groq_api_key = "gizli"\n')
        with open(self.word_file, encoding="utf-8") as f:
            self.assertEqual(f.read(), "iyi")

    def test_list_and_cleanup_keep_newest(self):
        names = [
            "backup_20260101_000001.zip",
            "backup_20260102_000001.zip",
            "backup_20260103_000001.toml",
        ]
        for n in names:
            with open(os.path.join(self.manager.backup_dir, n), "w", encoding="utf-8") as f:
                f.write("x")
        expected = [
            "backup_20260103_000001.toml",
            "backup_20260102_000001.zip",
            "backup_20260101_000001.zip",
            "backup_20260101_000000.toml",
        ]
        self.assertEqual(self.manager.list_backups(), expected)
        deleted = self.manager.cleanup_old_backups(keep=2)
        self.assertEqual(deleted, 2)
        self.assertEqual(self.manager.list_backups(), expected[:2])


if __name__ == "__main__":
    unittest.main()
