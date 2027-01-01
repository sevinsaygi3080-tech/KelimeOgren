"""Kelime Öğren - kilitlenme sinyali (nötr, yargısız)."""

from dataclasses import dataclass


@dataclass(frozen=True)
class StuckSignalResult:
    stuck_signal: bool
    record: str  # "stuck" veya "repeat"
    message: str  # nötr kullanıcı metni


STUCK_MESSAGE = "Bu öğe birkaç turdur değişmiyor."
REPEAT_MESSAGE = ""


def evaluate_stuck_signal(recent_behaviors, new_info_arrived, behavior_changed) -> StuckSignalResult:
    """Üç sinyal birlikte varsa kilitlenme sinyali üretir.

    Sinyaller:
    1) aynı davranış/sonuç tekrar ediyor,
    2) yeni bilgi geldi,
    3) davranış yine değişmedi.
    """
    behaviors = list(recent_behaviors or [])
    same_repeats = len(behaviors) >= 2 and all(b == behaviors[0] for b in behaviors)
    if same_repeats and bool(new_info_arrived) and not bool(behavior_changed):
        return StuckSignalResult(True, "stuck", STUCK_MESSAGE)
    return StuckSignalResult(False, "repeat", REPEAT_MESSAGE)
