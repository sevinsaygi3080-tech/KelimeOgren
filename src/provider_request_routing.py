"""Kelime Öğren - AI sağlayıcı istek yönlendirme ve yanıt yardımcıları (mixin)."""

from .common import logger


class ProviderRequestRoutingMixin:
    @staticmethod
    def _is_ai_error_response(response) -> bool:
        """AI'dan hata metni mi geldi (gerçek analiz değil)?"""
        if not response or not isinstance(response, str):
            return False
        text = response.strip()
        return (
            text.startswith("❌")
            or text.startswith("AI isteği")
            or "sağlayıcısı desteklenmiyor" in text
            or "client aktif değil" in text
        )

    @staticmethod
    def _is_model_error(exc) -> bool:
        """Hata, model adından kaynaklanıyor mu (404/410/model_not_found)?"""
        status_code = getattr(exc, "status_code", None)
        text = str(exc).lower()
        return (
            status_code in (404, 410)
            or "model_not_found" in text
            or "does not exist" in text
            or "was retired" in text
            or "no such model" in text
            or "error code: 404" in text
            or "error code: 410" in text
        )

    @staticmethod
    def _ollama_response_text(response) -> str:
        """Ollama yanıtından metin içeriğini çıkarır (nesne veya dict)."""
        content = getattr(response, "message", None)
        if content is not None:
            return (getattr(content, "content", None) or str(content)).strip()
        if isinstance(response, dict):
            return ((response.get("message") or {}).get("content") or "").strip()
        if response is not None:
            logger.error(f"Beklenmeyen Ollama yanıt tipi: {type(response)}")
        return ""

    def _provider_client(self, provider: str):
        """Sağlayıcı adına karşılık gelen client nesnesini döndürür."""
        return getattr(self, f"{provider}_client", None)

    def _provider_request_order(self) -> list:
        """Client'ı hazır sağlayıcıları sıralı döndürür; aktif sağlayıcı başa alınır."""
        order = [
            provider for provider in self.PROVIDER_FALLBACK_ORDER
            if self._provider_client(provider)
        ]
        preference = (self.client_preference or "").lower()
        if preference in order:
            order.remove(preference)
            order.insert(0, preference)
        return order

    def _dispatch_provider_request(
        self, provider, prompt, max_tokens, temperature, timeout, system, cancel_event=None
    ):
        """İlgili sağlayıcının istek metodunu çağırır."""
        method_name = self.PROVIDER_REQUEST_METHODS.get(provider)
        if not method_name:
            return None
        return getattr(self, method_name)(
            prompt, max_tokens, temperature, timeout, system, cancel_event=cancel_event
        )
