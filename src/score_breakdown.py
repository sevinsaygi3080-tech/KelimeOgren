"""Kelime Öğren - gözlem / hesap / varsayım ayrımı."""

from dataclasses import dataclass


# Varsayımlar (sürümlü)
MASTERY_WEIGHTS_V1 = {"correct_weight": 1.0, "total_weight": 1.0}
MASTERY_VERSION = "v1"


@dataclass(frozen=True)
class ScoreBreakdown:
    observed: dict  # gözlenen veri
    computed: dict  # hesaplanan skor
    assumed: dict  # varsayımlar (ağırlıklar, eşikler)


def mastery_breakdown(correct: int, total: int, version: str = MASTERY_VERSION) -> ScoreBreakdown:
    """Ustalık skorunu gözlem/hesap/varsayım olarak ayırır."""
    observed = {"correct": int(correct), "total": int(total)}
    score = (correct / total * 100) if total else 0.0
    computed = {"mastery": score, "version": version}
    assumed = {"weights": MASTERY_WEIGHTS_V1, "mastery_threshold": 80, "weak_threshold": 60}
    return ScoreBreakdown(observed=observed, computed=computed, assumed=assumed)
