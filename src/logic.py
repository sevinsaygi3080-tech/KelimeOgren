"""Kelime Öğren - Tkinter'dan bağımsız iş mantığı.

Bu modül, arayüz (UI) kodundan ayrılmış saf işlevleri içerir. Testler
Tkinter kurmadan doğrudan bu modülü hedefleyebilir.
"""

from typing import Optional


class PersonalizationEngine:
    """Offline ML: öğrenme istatistiklerinden her kelime için başarı oranı
    (correct/total) hesaplar ve en düşük başarı oranı önce sıralar."""

    def __init__(self, stats: dict):
        self.stats = stats if isinstance(stats, dict) else {}

    def score(self, word: str) -> Optional[float]:
        if not isinstance(word, str):
            return None
        data = self.stats.get(word.lower().strip())
        if not isinstance(data, dict):
            return None
        try:
            total = int(data.get("total", 0) or 0)
            correct = int(data.get("correct", 0) or 0)
        except (TypeError, ValueError):
            return None
        if total <= 0:
            return None
        return round(correct / total, 2)

    def rank(self, words) -> list:
        with_data = []
        without_data = []
        for word in words:
            score = self.score(word)
            if score is None:
                without_data.append(word)
            else:
                with_data.append((score, word))
        with_data.sort(key=lambda item: item[0])
        return [word for _, word in with_data] + without_data


def has_ai_client(ai_assistant) -> bool:
    """En az bir AI sağlayıcısı hazır mı?"""
    if not ai_assistant:
        return False
    has_provider = getattr(ai_assistant, "has_available_provider", None)
    if callable(has_provider):
        return has_provider()
    return bool(
        getattr(ai_assistant, "cohere_client", None)
        or getattr(ai_assistant, "ollama_client", None)
        or getattr(ai_assistant, "groq_client", None)
        or getattr(ai_assistant, "nim_client", None)
    )


def build_personalization_report(entries, stats) -> str:
    """Kişiselleştirme sıralamasını metin olarak üretir (UI içermez)."""
    engine = PersonalizationEngine(stats or {})
    words = [entry.english for entry in (entries or []) if hasattr(entry, "english")]
    ranked = engine.rank(words)
    lines = ["🎯 ML Kişiselleştirme (offline, öğrenme istatistiklerinden)"]
    if not ranked:
        lines.append("İstatistik bulunamadı; sıralama yok.")
    for word in ranked:
        score = engine.score(word)
        if score is None:
            lines.append(f"- {word} (veri yok)")
        else:
            lines.append(f"- {word} (başarı: {score:.0%})")
    return "\n".join(lines)


def first_entry_text(entries):
    """İlk girişin okunacak metnini döndürür; yoksa None."""
    if not entries:
        return None
    entry = entries[0]
    text = getattr(entry, "turkish", "") or ""
    if not text:
        text = getattr(entry, "english", "") or ""
    return text or None
