"""Kelime Öğren - kelime ilerlemesi ve günlük seri güncellemesi (mixin)."""

import time
from datetime import datetime, timedelta

from .common import logger
from .stats_storage import _STATS_RESERVED_KEYS


class StatsProgressMixin:
    def update_word_progress(self, word, is_correct, response_time_ms=None) -> None:
        """Kelime ilerlemesini güncelle (opsiyonel cevap süresi ile)"""
        if not word or word in _STATS_RESERVED_KEYS:
            return
        if not isinstance(word, str):
            logger.warning("update_word_progress: string değil, atlandı")
            return
        if len(word.strip()) < 2:
            return
        now = time.time()
        word = word.strip().lower()
        if word not in self.stats or not isinstance(self.stats[word], dict):
            self.stats[word] = {'correct': 0, 'total': 0, 'last_review': now, 'avg_time_ms': 0}
        entry = self.stats[word]
        entry['total'] += 1
        entry['last_review'] = now
        if is_correct:
            entry['correct'] += 1
        # Aralıklı tekrar planını güncelle
        self._update_review_schedule(entry, is_correct, now)
        # Cevap süresi kaydet (moving average)
        if response_time_ms is not None and response_time_ms > 0:
            old_avg = entry.get('avg_time_ms', 0)
            total = entry['total']
            # Yeni ortalama = (eski * (n-1) + yeni) / n
            entry['avg_time_ms'] = int((old_avg * (total - 1) + response_time_ms) / total)
        # Her güncellemede streak kontrolü
        self._update_daily_streak()
        self.save_stats()

    def _update_daily_streak(self) -> None:
        """Günlük çalışma zincirini güncelle (özel metod)"""
        today = datetime.now().date()
        last_date_str = self.stats.get('_last_study_date')
        streak = self.stats.get('_streak', 0)

        if last_date_str:
            last_date = datetime.fromisoformat(last_date_str).date()
            if last_date == today:
                return  # Bugün zaten güncellendi
            elif last_date == today - timedelta(days=1):
                streak += 1  # Zincir devam etti
            else:
                streak = 1  # Zincir kırıldı, yeniden başla
        else:
            streak = 1  # İlk çalışma

        self.stats['_streak'] = streak
        self.stats['_last_study_date'] = today.isoformat()
