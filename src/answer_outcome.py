"""Kelime Öğren - cevap sonucu sınıflaması (sabit sıra, UI mesajından ayrı)."""

from dataclasses import dataclass


@dataclass(frozen=True)
class AnswerOutcome:
    status: str  # correct / wrong / skipped / unknown
    reason_code: str = ""
    ui_message: str = ""


ANSWER_MESSAGES = {
    "correct": "Doğru! 🎉",
    "wrong": "Yanlış!",
    "skipped": "Atlandı.",
    "unknown": "Belirlenemedi.",
}


def classify_answer(is_correct, skipped=False, unknown=False) -> AnswerOutcome:
    """Cevabı sabit sırayla sınıflar: skipped -> unknown -> correct -> wrong."""
    if skipped:
        return AnswerOutcome("skipped", "user_skip", ANSWER_MESSAGES["skipped"])
    if unknown:
        return AnswerOutcome("unknown", "missing_info", ANSWER_MESSAGES["unknown"])
    if is_correct:
        return AnswerOutcome("correct", "answered_correct", ANSWER_MESSAGES["correct"])
    return AnswerOutcome("wrong", "answered_wrong", ANSWER_MESSAGES["wrong"])


def answer_outcome_message(outcome: AnswerOutcome) -> str:
    """UI mesajını kayıttan ayrı döndürür."""
    return outcome.ui_message or ANSWER_MESSAGES.get(outcome.status, "")
