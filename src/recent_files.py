"""Kelime Öğren - son kullanılan dosya listesi yardımcıları (mixin)."""

import os
import tempfile

from .common import data_path, logger


def _atomic_text_write(path, content) -> None:
    """Metni geçici dosyaya yazıp atomik olarak hedefe taşır."""
    fd, tmp_path = tempfile.mkstemp(
        dir=os.path.dirname(path) or ".", suffix=".tmp"
    )
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(content)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp_path, path)
    except Exception:
        try:
            os.unlink(tmp_path)
        except OSError:
            pass
        raise


class RecentFilesMixin:
    def save_recent_file(self, file_path) -> None:
        """Son kullanılan dosyayı kaydet"""
        try:
            recent_files = []
            if os.path.exists(data_path("recent_files.txt")):
                with open(data_path("recent_files.txt"), 'r', encoding='utf-8') as f:
                    recent_files = [line.strip() for line in f if line.strip()]
            recent_files = [path for path in recent_files if path != file_path]
            recent_files.insert(0, file_path)
            recent_files = recent_files[:5]
            content = "".join(path + '\n' for path in recent_files)
            _atomic_text_write(data_path("recent_files.txt"), content)
        except OSError as e:
            logger.warning(f"Hata: {e}")

    def get_recent_files(self) -> list:
        """Son kullanılan dosyaları getir"""
        try:
            if os.path.exists(data_path("recent_files.txt")):
                with open(data_path("recent_files.txt"), 'r', encoding='utf-8') as f:
                    return [line.strip() for line in f if line.strip() and os.path.exists(line.strip())]
        except OSError as e:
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
            content = "".join(path + '\n' for path in recent_files)
            _atomic_text_write(recent_path, content)
            # Kaldırılan dosya "son açılan" ise otomatik yükleme kaydını da temizle
            if getattr(self, 'last_file_path', None) == file_path:
                self.last_file_path = None
        except OSError as e:
            logger.warning(f"Son dosya listeden kaldırılamadı: {e}")
