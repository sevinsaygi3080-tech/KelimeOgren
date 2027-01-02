"""Kelime Öğren - AI sağlayıcı hataları için kısa Türkçe mesajlar."""

import re

PROVIDER_NAMES = {
    "ollama": "Ollama",
    "cohere": "Cohere",
    "groq": "Groq",
    "nim": "NVIDIA NIM",
}

_CREDIT_QUOTA_MARKERS = (
    "402",
    "payment required",
    "payment",
    "insufficient_quota",
    "insufficient credit",
    "credit",
    "credits",
    "quota",
    "billing",
    "balance",
    "kredi",
    "kota",
    "yetersiz bakiye",
)


def provider_name(provider: str = "") -> str:
    """Sağlayıcı anahtarını kullanıcıya gösterilecek ada çevirir."""
    key = str(provider or "").strip().lower()
    if not key:
        return "AI"
    return PROVIDER_NAMES.get(key, key.upper())


def _exception_status(exc, status=None):
    if status is not None:
        try:
            return int(status)
        except (TypeError, ValueError):
            pass
    for attr in ("status_code", "code"):
        value = getattr(exc, attr, None)
        if isinstance(value, int):
            return value
    response = getattr(exc, "response", None)
    value = getattr(response, "status_code", None)
    if isinstance(value, int):
        return value
    return None


def _exception_text(exc=None, text: str = "") -> str:
    parts = [str(text or "")]
    if exc is not None:
        parts.append(str(exc))
        response = getattr(exc, "response", None)
        body = getattr(response, "text", "") if response is not None else ""
        if body and len(body) <= 2000:
            parts.append(str(body))
    return " ".join(parts).lower()


def _status_from_text(text: str):
    match = re.search(r"(?:error code|http|status)[^0-9]{0,12}(\d{3})", text)
    if match:
        return int(match.group(1))
    match = re.search(r"\b(402|401|403|404|429|5\d\d)\b", text)
    if match:
        return int(match.group(1))
    return None


def is_credit_or_quota_error(exc=None, status=None, text: str = "") -> bool:
    """402, kredi veya kota hatası mı? Kontrol eder."""
    resolved_status = _exception_status(exc, status)
    combined = _exception_text(exc, text)
    if resolved_status == 402:
        return True
    if any(marker in combined for marker in _CREDIT_QUOTA_MARKERS):
        return True
    if resolved_status == 429 and any(
        marker in combined for marker in ("quota", "kota", "credit", "kredi", "limit")
    ):
        return True
    return False


def credit_quota_message(provider: str = "") -> str:
    """Kredi veya kota hatası için sağlayıcı adı ve çözüm önerisi içeren mesaj."""
    name = provider_name(provider)
    return (
        f"❌ {name}: Kredi veya kota yetersiz. "
        "Sağlayıcıyı değiştirin veya hesabınıza kredi yükleyin."
    )


def ai_error_message(exc=None, provider: str = "", status=None, text: str = "") -> str:
    """AI hatasını ham hata göstermeden kısa Türkçe mesaja çevirir."""
    name = provider_name(provider)
    resolved_status = _exception_status(exc, status)
    combined = _exception_text(exc, text)
    if resolved_status is None:
        resolved_status = _status_from_text(combined)

    if is_credit_or_quota_error(exc, resolved_status, combined):
        return credit_quota_message(provider)
    if resolved_status == 401 or any(
        marker in combined for marker in ("unauthorized", "invalid api key", "api key")
    ):
        return (
            f"❌ {name}: API anahtarı geçersiz. "
            "Ayarlar'dan API anahtarını kontrol edin."
        )
    if resolved_status == 403 or "forbidden" in combined:
        return (
            f"❌ {name}: Erişim reddedildi. "
            "API anahtarının izinlerini kontrol edin veya sağlayıcıyı değiştirin."
        )
    if resolved_status == 404 or any(
        marker in combined for marker in ("model_not_found", "model bulunamadı", "retired")
    ):
        return (
            f"❌ {name}: Model bulunamadı. "
            "Model adını kontrol edin veya sağlayıcıyı değiştirin."
        )
    if resolved_status == 429:
        return (
            f"❌ {name}: Çok fazla istek gönderildi. "
            "Biraz bekleyin veya sağlayıcıyı değiştirin."
        )
    if "timeout" in combined or "timed out" in combined or "zaman aşımı" in combined:
        return (
            f"❌ {name}: İstek zaman aşımına uğradı. "
            "Tekrar deneyin veya sağlayıcıyı değiştirin."
        )
    if "connection" in combined or "bağlantı" in combined:
        return (
            f"❌ {name}: Bağlantı kurulamadı. "
            "İnterneti kontrol edin veya sağlayıcıyı değiştirin."
        )
    if resolved_status is not None and resolved_status >= 500:
        return (
            f"❌ {name}: Sunucu hatası. "
            "Tekrar deneyin veya sağlayıcıyı değiştirin."
        )
    return (
        f"❌ {name}: AI isteği başarısız. "
        "Tekrar deneyin veya sağlayıcıyı değiştirin."
    )


def sanitize_ai_error(error, provider: str = "") -> str:
    """Bir istisna veya hata metnini güvenli, kısa Türkçe mesaja çevirir."""
    name = provider_name(provider)
    if isinstance(error, str):
        text = error.strip()
        if text.startswith(f"❌ {name}:"):
            return text
    return ai_error_message(error if not isinstance(error, str) else None,
                            provider=provider, text=str(error or ""))
