"""Kelime Öğren - AI sağlayıcı istemcileri ve model yönetimi (mixin)."""

from .provider_client_init import ProviderClientInitMixin
from .provider_model_management import ProviderModelManagementMixin
from .provider_request_routing import ProviderRequestRoutingMixin


class ProviderClientsMixin(
    ProviderClientInitMixin,
    ProviderModelManagementMixin,
    ProviderRequestRoutingMixin,
):
    PROVIDER_LABELS = {
        "ollama": "Ollama",
        "cohere": "Cohere",
        "groq": "Groq",
        "nim": "NVIDIA NIM",
    }

    # Sağlayıcı yedekleme sırası: aktif sağlayıcı yok/başarısız olursa bu sıra denenir
    PROVIDER_FALLBACK_ORDER = ("ollama", "cohere", "groq", "nim")

    # Aktif sağlayıcı hazır değilse başlangıçta denenecek sağlayıcılar
    PROVIDER_FALLBACK_PREFERENCE = {
        "ollama": ("cohere", "groq", "nim"),
        "cohere": ("ollama", "groq"),
        "groq": ("ollama", "cohere", "nim"),
        "nim": ("ollama", "groq", "cohere"),
    }

    # Model adı → api_keys.toml anahtarı
    PROVIDER_MODEL_KEYS = {
        "ollama": "ollama_model",
        "groq": "groq_model",
        "nim": "nim_model",
        "cohere": "cohere_model",
    }

    PROVIDER_REQUEST_METHODS = {
        "ollama": "_make_ollama_request",
        "cohere": "_make_cohere_request",
        "groq": "_make_groq_request",
        "nim": "_make_nim_request",
    }
