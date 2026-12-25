"""Kelime Öğren - öğrenme istatistikleri.

Modüller:
- stats_storage: istatistik dosyası yolu, unique_id, yükleme/kaydetme
- stats_progress: kelime ilerlemesi ve günlük seri
- stats_schedule: aralıklı tekrar planı
- stats_summary: ustalık, CEFR ve özet
"""

import os

from .common import logger
from .stats_progress import StatsProgressMixin
from .stats_schedule import StatsScheduleMixin
from .stats_storage import _STATS_RESERVED_KEYS, StatsStorageMixin
from .stats_summary import WORDFREQ_AVAILABLE, StatsSummaryMixin

__all__ = ["LearningStats", "WORDFREQ_AVAILABLE", "_STATS_RESERVED_KEYS"]


class LearningStats(
    StatsProgressMixin,
    StatsScheduleMixin,
    StatsSummaryMixin,
    StatsStorageMixin,
):
    # Hata 11 (Option A): session_words feature tamamen kaldırıldı
    # - get_recent_session_words() kaldırıldı
    # - add_session_words() kaldırıldı
    # - _select_words_by_session'de kullanımı kaldırıldı

    def __init__(self, current_toml_file=None):
        # JSON-TOML: Sadece TOML kullanılır
        # STATS-FIX: Dosya bazlı istatistik takibi - her TOML dosyası için ayrı stats dosyası
        self.current_toml_file = current_toml_file
        # STATS-ORG: Eski stats dosyalarını stats/ klasörüne taşı
        self._migrate_old_stats_files()
        self.stats_file = self._get_stats_file_path(current_toml_file)
        self.stats = self.load_stats()

    def set_current_toml_file(self, toml_file) -> None:
        """Aktif TOML dosyasını değiştir ve istatistikleri yeniden yükle"""
        if toml_file == self.current_toml_file:
            return  # Dosya değişmedi, işlem gerekmez

        # Eski istatistikleri kaydet
        self.save_stats()

        # Yeni TOML dosyasına unique_id ekle (yoksa)
        self._ensure_unique_id_in_toml(toml_file)

        # Yeni dosya için stats dosyası yolunu hesapla
        self.current_toml_file = toml_file
        self.stats_file = self._get_stats_file_path(toml_file)

        # Yeni istatistikleri yükle
        self.stats = self.load_stats()
        logger.info(f"📊 İstatistik dosyası değiştirildi: {self.stats_file}")

        # Dosya yoksa boş istatistik dosyası oluştur (ilk kullanım için)
        if not os.path.exists(self.stats_file):
            self.save_stats()
