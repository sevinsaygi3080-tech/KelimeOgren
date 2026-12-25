#!/usr/bin/env python3
"""Gerçek yedekleme ve geri yükleme testleri."""

import json
import os
import sys
import tempfile
import unittest
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from src.backup_manager import BackupManager


class TestBackupManager(unittest.TestCase):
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
        self.manager = BackupManager(user_dir=self.user_dir)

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

    def test_restore_rejects_corrupted_zip(self):
        bad_backup = os.path.join(self.manager.backup_dir, "backup_20250103_120000.zip")
        with open(bad_backup, "wb") as f:
            f.write(b"not a zip")
        self.assertFalse(self.manager.verify_backup(bad_backup))
        with self.assertRaises(ValueError):
            self.manager.restore_backup(bad_backup)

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

    def test_get_backup_info_reads_metadata(self):
        backup_path = self.manager.create_backup(last_file=self.word_file, stats_summary="ozet")
        info = self.manager.get_backup_info(os.path.basename(backup_path))
        self.assertEqual(info["name"], os.path.basename(backup_path))
        self.assertFalse(info["is_legacy"])
        self.assertGreater(info["size_bytes"], 0)
        self.assertIsInstance(info["file_count"], int)
        self.assertGreater(info["file_count"], 0)
        self.assertTrue(info["backup_time"])
        self.assertEqual(info["last_file"], self.word_file)


if __name__ == "__main__":
    unittest.main()
