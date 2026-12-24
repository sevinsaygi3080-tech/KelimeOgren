"""Kelime Öğren - son kullanılan dosya listesi yardımcıları (mixin)."""

import os

from .common import data_path, logger


class RecentFilesMixin:
    def save_recent_file(self, file_path) -> None:
        """Son kullanılan dosyayı kaydet"""
        try:
            recent_files = []
            if os.path.exists(data_path("recent_files.txt")):
                with open(data_path("recent_files.txt"), 'r', encoding='utf-8') as f:
                    recent_files = [line.strip() for line in f if line.strip()]
            if file_path in recent_files:
                recent_files.remove(file_path)
            recent_files.insert(0, file_path)
            recent_files = recent_files[:5]
            with open(data_path("recent_files.txt"), 'w', encoding='utf-8') as f:
                for path in recent_files:
                    f.write(path + '\n')
        except (OSError, PermissionError, FileNotFoundError) as e:
            logger.warning(f"Hata: {e}")

    def get_recent_files(self) -> list:
        """Son kullanılan dosyaları getir"""
        try:
            if os.path.exists(data_path("recent_files.txt")):
                with open(data_path("recent_files.txt"), 'r', encoding='utf-8') as f:
                    return [line.strip() for line in f if line.strip() and os.path.exists(line.strip())]
        except (OSError, PermissionError, FileNotFoundError) as e:
            logger.warning(f"Hata: {e}")
        return []

    def remove_recent_file(self, file_path) -> None:
        """Son kullanılan dosyalar listesinden bir dosyayı kaldırır."""
        try:
            recent_path = data_path("recent_files.txt")
            if not os.path.exists(recent_path):
                return
            with open(recent_path, 'r', encoding='utf-8') as f:
                recent_files = [line.strip() for line in f if line.strip()]
            if file_path not in recent_files:
                return
            recent_files = [p for p in recent_files if p != file_path]
            with open(recent_path, 'w', encoding='utf-8') as f:
                for path in recent_files:
                    f.write(path + '\n')
            # Kaldırılan dosya "son açılan" ise otomatik yükleme kaydını da temizle
            if getattr(self, 'last_file_path', None) == file_path:
                self.last_file_path = None
        except (OSError, PermissionError, FileNotFoundError) as e:
            logger.warning(f"Son dosya listeden kaldırılamadı: {e}")
