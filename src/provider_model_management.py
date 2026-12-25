"""Kelime Öğren - AI sağlayıcı model yönetimi (mixin)."""

import re

from .common import logger


class ProviderModelManagementMixin:
    # Ollama Cloud'un emekliye ayırdığı modeller ve yerine geçen modeller.
    # Kaynak: API'nin 410 Gone yanıtları (örn. "cogito-2.1:671b was retired...").
    OLLAMA_RETIRED_MODEL_REPLACEMENTS = {
        "cogito-2.1:671b-cloud": "glm-5.3-flash:cloud",
        "cogito-2.1:671b": "glm-5.3-flash:cloud",
    }

    @staticmethod
    def _normalize_model_name(name: str) -> str:
        """Model adlarını karşılaştırma için normalize eder.

        Ollama Cloud modelleri ':cloud' / '-cloud' ekleriyle yazılır; API hata
        metninde bu ek genellikle düşer, bu yüzden eki yok sayarız.
        """
        normalized = (name or "").strip().lower()
        for suffix in (":cloud", "-cloud"):
            if normalized.endswith(suffix):
                normalized = normalized[: -len(suffix)]
        return normalized

    @classmethod
    def _parse_retired_ollama_model(cls, error_text: str) -> str:
        """Hata metninden emekliye ayrılmış Ollama model adını çıkarır."""
        for model in cls.OLLAMA_RETIRED_MODEL_REPLACEMENTS:
            if model in error_text:
                return model
        match = re.search(r"([A-Za-z0-9_.:-]+:\S+) was retired", error_text)
        if match:
            return match.group(1)
        return ""

    def _migrate_retired_ollama_model(self, exc) -> bool:
        """Emekliye ayrılmış Ollama modelini güncel modelle değiştirir ve kalıcı kaydeder.

        Returns:
            True  → model değiştirildi, istek yeni modelle tekrarlanabilir
            False → bu hata model emekliliği değil, işlem yapılmadı
        """
        try:
            status_code = getattr(exc, "status_code", None)
            error_text = str(getattr(exc, "error", None) or exc)
            if status_code not in (410, 404) and "retired" not in error_text.lower():
                return False

            retired_model = self._parse_retired_ollama_model(error_text)
            if not retired_model:
                return False

            # Önce bilinen eşleşme, yoksa API'nin önerdiği model (\"Try X.\")
            replacement = self.OLLAMA_RETIRED_MODEL_REPLACEMENTS.get(retired_model)
            if not replacement:
                replacement = self._resolve_model_replacement("ollama", exc)
            if not replacement:
                logger.warning(
                    f"⚠️ Ollama modeli emekliye ayrılmış: {retired_model} "
                    "(örnek yok, elle güncelleyin)"
                )
                return False

            current = self._normalize_model_name(self.ollama_model)
            retired_norm = self._normalize_model_name(retired_model)
            replacement_norm = self._normalize_model_name(replacement)
            if current and current not in (retired_norm, replacement_norm):
                return False

            logger.warning(
                f"♻️ Ollama modeli emekliye ayrılmış: {retired_model} → {replacement}"
            )
            self.ollama_model = replacement

            # Kalıcı kaydet — bir daha aynı hatayla karşılaşılmasın
            try:
                self.api_keys = self.load_api_keys()
                self.api_keys["ollama_model"] = replacement
                self.save_api_keys(self.api_keys)
            except (OSError, ValueError, TypeError) as e:
                logger.error(f"Yeni Ollama modeli kaydedilemedi: {e}", exc_info=True)
            return True
        except (AttributeError, TypeError, ValueError) as e:
            logger.error(f"Ollama model geçişi analiz hatası: {e}", exc_info=True)
            return False

    def _persist_provider_model(self, provider: str, model: str) -> None:
        """Seçilen modeli api_keys.toml dosyasına kalıcı olarak yazar."""
        key = self.PROVIDER_MODEL_KEYS.get(provider)
        if not key or not model:
            return
        try:
            self.api_keys = self.load_api_keys()
            self.api_keys[key] = model
            self.save_api_keys(self.api_keys)
            logger.info(f"💾 {provider.upper()} modeli kaydedildi: {model}")
        except (OSError, ValueError, TypeError) as e:
            logger.error(f"{provider.upper()} modeli kaydedilemedi: {e}", exc_info=True)

    @staticmethod
    def _extract_model_ids(models) -> list:
        """OpenAI/Groq uyumlu model listesi çıktısından model kimliklerini toplar."""
        data = getattr(models, "data", None)
        if data is None and isinstance(models, dict):
            data = models.get("data")
        ids = []
        for item in data or []:
            model_id = getattr(item, "id", None)
            if model_id is None and isinstance(item, dict):
                model_id = item.get("id")
            if model_id:
                ids.append(str(model_id))
        return ids

    # Sohbet dışı modeller (görsel/ses/embedding) otomatik seçilmez
    NON_CHAT_MODEL_MARKERS = (
        "whisper", "guard", "moderation", "embed", "tts", "speech", "audio",
    )

    @classmethod
    def _filter_chat_models(cls, model_ids: list) -> list:
        """Sadece sohbet (chat) için uygun model kimliklerini bırakır."""
        return [
            model_id for model_id in model_ids
            if not any(marker in model_id.lower() for marker in cls.NON_CHAT_MODEL_MARKERS)
        ]

    def _discover_chat_models(self, client, provider: str) -> list:
        """Sağlayıcı hesabındaki sohbet modeli kimliklerini döndürür."""
        if not client:
            return []
        label = "NIM" if provider == "nim" else provider.capitalize()
        try:
            ids = self._extract_model_ids(client.models.list())
        except Exception as e:
            logger.error(f"{label} model listesi alınamadı: {e}", exc_info=True)
            return []
        return self._filter_chat_models(ids)

    def _discover_groq_model(self) -> str:
        """Groq hesabında kullanılabilir bir sohbet modeli bulur."""
        ids = self._discover_chat_models(self.groq_client, "groq")
        if not ids:
            return ""
        for preferred in ("llama-3.1-8b-instant", "llama-3.3-70b-versatile", "llama3-8b-8192"):
            for model_id in ids:
                if preferred in model_id:
                    return model_id
        llama_ids = [m for m in ids if "llama" in m.lower()]
        return (llama_ids or ids)[0]

    def _discover_nim_model(self) -> str:
        """NVIDIA NIM'de kullanılabilir bir model bulur."""
        ids = self._discover_chat_models(self.nim_client, "nim")
        for keyword in ("nemotron", "llama-3.3", "llama-3.1", "llama", "instruct"):
            for model_id in ids:
                if keyword in model_id.lower():
                    return model_id
        return ids[0] if ids else ""

    def _discover_ollama_model(self) -> str:
        """Ollama Cloud'da kullanılabilir bir model bulur."""
        client = self.ollama_client
        if not client or isinstance(client, dict):
            return ""
        try:
            listing = client.list()
            models = getattr(listing, "models", None)
            if models is None and isinstance(listing, dict):
                models = listing.get("models")
            ids = []
            for item in models or []:
                model_id = getattr(item, "model", None) or getattr(item, "name", None)
                if model_id is None and isinstance(item, dict):
                    model_id = item.get("model") or item.get("name")
                if model_id:
                    ids.append(str(model_id))
        except Exception as e:
            logger.debug(f"Ollama model listesi alınamadı: {e}")
            return ""
        if not ids:
            return ""
        cloud_ids = [m for m in ids if "cloud" in m.lower()]
        return (cloud_ids or ids)[0]

    def _resolve_model_replacement(self, provider: str, exc) -> str:
        """Model hatasına göre çalışan yeni bir model adı çözer."""
        error_text = str(getattr(exc, "error", None) or exc)

        if provider == "ollama":
            # API'nin önerdiği modeli kullan: "... Try glm-5.3-flash:cloud."
            match = re.search(r"[Tt]ry\s+([A-Za-z0-9_.:/-]+)", error_text)
            if match:
                suggested = match.group(1).strip().rstrip(".,")
                if suggested and suggested != self.ollama_model:
                    return suggested
            retired = self._parse_retired_ollama_model(error_text)
            replacement = self.OLLAMA_RETIRED_MODEL_REPLACEMENTS.get(retired)
            if replacement:
                return replacement
            return self._discover_ollama_model()

        if provider == "groq":
            return self._discover_groq_model()
        if provider == "nim":
            return self._discover_nim_model()
        return ""
