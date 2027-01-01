"""Kelime Öğren - ustalık, CEFR seviyesi ve istatistik özeti (mixin)."""

from .common import WORDFREQ_AVAILABLE, logger, zipf_frequency
from .stats_storage import _STATS_RESERVED_KEYS
from .score_breakdown import mastery_breakdown


class StatsSummaryMixin:
    def get_mastery_level(self, word) -> float:
        if not word or word in _STATS_RESERVED_KEYS:
            return 0
        # STATS-3 FIX: Tip kontrolü - dict olmayan değerler için (örn: _streak integer)
        if word not in self.stats or not isinstance(self.stats[word], dict):
            return 0
        if self.stats[word].get('total', 0) == 0:
            return 0
        return (self.stats[word]['correct'] / self.stats[word]['total']) * 100

    def get_mastery_breakdown(self, word):
        """Kelimenin ustalık skorunu gözlem/hesap/varsayım olarak döndürür."""
        if not word or word in _STATS_RESERVED_KEYS:
            return None
        if word not in self.stats or not isinstance(self.stats[word], dict):
            return None
        stats = self.stats[word]
        return mastery_breakdown(stats.get('correct', 0), stats.get('total', 0))

    def get_weak_words(self, threshold=60) -> list:
        # STATS-3 FIX: Sadece dict tipindeki kelime istatistiklerini kontrol et
        return [word for word, stats in self.stats.items()
                if word not in _STATS_RESERVED_KEYS
                and isinstance(stats, dict)
                and self.get_mastery_level(word) < threshold]

    def get_cefr_level(self, word) -> str:
        """Kelimenin CEFR seviyesini belirle (Zipf skoru kullanarak)"""
        if not WORDFREQ_AVAILABLE:
            return "?"
        try:
            score = zipf_frequency(word.lower(), 'en')
            for threshold, level in ((5.5, "A1"), (4.5, "A2"), (3.5, "B1"), (2.5, "B2"), (1.5, "C1")):
                if score >= threshold:
                    return level
            return "C2"
        except (ImportError, ValueError, TypeError) as e:
            logger.warning(f"CEFR hesaplama hatası: {e}")
            return "?"

    def get_stats_summary(self) -> str:
        total_words = len([w for w in self.stats if w not in _STATS_RESERVED_KEYS])
        if total_words == 0:
            return "Henüz çalışma yapılmadı - İstatistikler çalışma sonrası görünecek"
        mastered = len([word for word in self.stats if word not in _STATS_RESERVED_KEYS and self.get_mastery_level(word) >= 80])
        weak = len(self.get_weak_words())
        streak = self.stats.get('_streak', 0)

        # Ortalama cevap süresi
        avg_times = [s.get('avg_time_ms', 0) for s in self.stats.values() if isinstance(s, dict) and s.get('avg_time_ms', 0) > 0]
        avg_time_str = f"{int(sum(avg_times)/len(avg_times)/1000)}sn" if avg_times else ""

        # CEFR seviyesi dağılımı (sadece wordfreq yüklüyse)
        a_total = b_total = c_total = 0
        if WORDFREQ_AVAILABLE:
            cefr_counts = {"A1": 0, "A2": 0, "B1": 0, "B2": 0, "C1": 0, "C2": 0}
            for word in self.stats:
                if word in _STATS_RESERVED_KEYS or not isinstance(self.stats[word], dict):
                    continue
                # STATS-FIX: CEFR seviyesini get_cefr_level() ile hesapla (istatistik dosyasında saklanmaz)
                cefr_level = self.get_cefr_level(word)
                if cefr_level in cefr_counts:
                    cefr_counts[cefr_level] += 1

            a_total = cefr_counts["A1"] + cefr_counts["A2"]
            b_total = cefr_counts["B1"] + cefr_counts["B2"]
            c_total = cefr_counts["C1"] + cefr_counts["C2"]

        # Build stats string with conditional average time display
        stats_parts = [f"🔥 Seri: {streak} gün"]
        if avg_time_str:
            stats_parts.append(f"⏱️ Ort: {avg_time_str}")
        stats_parts.append(f"Toplam: {total_words} | Öğrenilen: {mastered} | Zayıf: {weak}")
        due_count = len(self.get_due_words())
        if due_count:
            stats_parts.append(f"⏰ Tekrar zamanı: {due_count}")
        if WORDFREQ_AVAILABLE:
            stats_parts.append(f"A={a_total} B={b_total} C={c_total}")
        return "\n".join(stats_parts)
