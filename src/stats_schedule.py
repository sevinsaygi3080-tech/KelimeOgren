"""Kelime Öğren - aralıklı tekrar planı (mixin)."""

import time

from .stats_storage import _STATS_RESERVED_KEYS


class StatsScheduleMixin:
    _REVIEW_EASE_START = 2.5
    _REVIEW_EASE_MIN = 1.3
    _REVIEW_SECONDS_PER_DAY = 86400

    def _update_review_schedule(self, entry: dict, is_correct: bool, now: float = None) -> None:
        """Aralıklı tekrar planını güncelle (SM-2 benzeri basit model).

        Doğru cevap: aralık sırayla 1 gün, 3 gün, sonra her seferinde
        aralık x kolaylık çarpanı olur. Yanlış cevap: aralık sıfırlanır,
        kelime hemen tekrar listesine döner ve kolaylık çarpanı düşer.
        """
        if now is None:
            now = time.time()
        ease = float(entry.get('ease', self._REVIEW_EASE_START))
        repetitions = int(entry.get('repetitions', 0))
        interval = float(entry.get('interval_days', 0) or 0)
        if is_correct:
            repetitions += 1
            if repetitions == 1:
                interval = 1.0
            elif repetitions == 2:
                interval = 3.0
            else:
                interval = round(max(1.0, interval) * ease, 2)
        else:
            repetitions = 0
            interval = 0.0
            ease = max(self._REVIEW_EASE_MIN, ease - 0.2)
        entry['ease'] = round(ease, 2)
        entry['repetitions'] = repetitions
        entry['interval_days'] = interval
        entry['due'] = now + interval * self._REVIEW_SECONDS_PER_DAY if interval > 0 else now

    def get_due_timestamp(self, word: str) -> float:
        """Kelimenin tekrar zamanı (epoch saniye). Hiç çalışılmamışsa 0."""
        data = self.stats.get(word)
        if not isinstance(data, dict):
            return 0
        if 'due' in data:
            try:
                return float(data['due'])
            except (TypeError, ValueError):
                return 0
        # Eski kayıtlarda due alanı yok: son tekrar + 1 gün kabul et
        try:
            last = float(data.get('last_review', 0) or 0)
        except (TypeError, ValueError):
            last = 0
        return last + self._REVIEW_SECONDS_PER_DAY if last else 0

    def is_word_due(self, word: str, now: float = None) -> bool:
        """Kelimenin tekrar zamanı gelmiş mi?"""
        if now is None:
            now = time.time()
        return self.get_due_timestamp(word) <= now

    def get_due_words(self, now: float = None) -> list:
        """Tekrar zamanı gelmiş kelimeler (en gecikmiş önce)."""
        if now is None:
            now = time.time()
        due_words = [
            word for word, data in self.stats.items()
            if word not in _STATS_RESERVED_KEYS
            and isinstance(data, dict)
            and self.get_due_timestamp(word) <= now
        ]
        return sorted(due_words, key=lambda w: self.get_due_timestamp(w))
