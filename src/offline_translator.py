"""Offline English-to-Turkish translation with a local CTranslate2 OPUS-MT model."""

import importlib.util
import json
import os
import tempfile
import threading


class OfflineTranslator:
    """Loads a CTranslate2 OPUS-MT model and translates English text to Turkish."""

    REQUIRED_FILES = (
        "model.bin",
        "config.json",
        "shared_vocabulary.json",
        "source.spm",
        "target.spm",
    )
    REQUIRED_MODULES = ("ctranslate2", "sentencepiece")
    DEFAULT_MODEL_PATH = os.path.join(
        os.path.expanduser("~"), ".kelimeogren-offline-models", "opus-en-tr-ct2"
    )
    DEFAULT_CACHE_PATH = os.path.join(
        os.path.expanduser("~"), ".kelimeogren", "translation-cache.json"
    )
    MAX_CACHE_ENTRIES = 1000

    @classmethod
    def _resolve_path(cls, value, env_var, default):
        """Verilen yol, ortam değişkeni veya varsayılan yolu genişletir."""
        if value is None:
            value = os.environ.get(env_var, "").strip()
        return os.path.expanduser(os.fspath(value or default))

    @classmethod
    def resolve_model_path(cls, model_path=None):
        """Model yolunu belirler: verilen yol, ortam değişkeni veya varsayılan klasör."""
        return cls._resolve_path(
            model_path, "KELIMEOGREN_OFFLINE_MODEL", cls.DEFAULT_MODEL_PATH
        )

    @classmethod
    def resolve_cache_path(cls, cache_path=None):
        """Önbellek dosyasının yolunu belirler."""
        return cls._resolve_path(
            cache_path, "KELIMEOGREN_OFFLINE_CACHE", cls.DEFAULT_CACHE_PATH
        )

    @classmethod
    def missing_modules(cls):
        """Eksik Python paketlerini döndürür."""
        return [m for m in cls.REQUIRED_MODULES if importlib.util.find_spec(m) is None]

    def __init__(self, model_path=None, cache_path=None, persist_cache=True,
                 max_cache_entries=None):
        missing = self.missing_modules()
        if missing:
            raise RuntimeError(
                "Gerekli çevrimdışı çeviri paketleri eksik: "
                f"{', '.join(missing)}.\n"
                "Kurulum için şu komutu çalıştırın:\n"
                f"pip install {' '.join(missing)}"
            )

        model_path = self.resolve_model_path(model_path)
        if not os.path.isdir(model_path):
            raise FileNotFoundError(f"Çevrimdışı model klasörü bulunamadı: {model_path}")

        missing_files = [
            name for name in self.REQUIRED_FILES
            if not os.path.isfile(os.path.join(model_path, name))
        ]
        if missing_files:
            raise FileNotFoundError(
                "Çevrimdışı model klasöründe eksik dosyalar var: "
                f"{', '.join(missing_files)}\nKlasör: {model_path}"
            )

        self.model_path = model_path
        self._cache = {}
        self._cache_lock = threading.Lock()
        self._cache_path = self.resolve_cache_path(cache_path) if persist_cache else None
        self._max_cache_entries = (
            self.MAX_CACHE_ENTRIES if max_cache_entries is None else max_cache_entries
        )
        self._load()
        if self._cache_path:
            self._load_disk_cache()

    def _load(self):
        import ctranslate2
        import sentencepiece as sp

        with open(os.path.join(self.model_path, "config.json"), encoding="utf-8") as f:
            config = json.load(f)
        self.eos_token = config.get("eos_token", "</s>")
        self.auto_add_source_eos = bool(config.get("add_source_eos", False))

        self.translator = ctranslate2.Translator(
            self.model_path, device="cpu", compute_type="int8"
        )
        self.source_spm = sp.SentencePieceProcessor()
        self.source_spm.load(os.path.join(self.model_path, "source.spm"))
        self.target_spm = sp.SentencePieceProcessor()
        self.target_spm.load(os.path.join(self.model_path, "target.spm"))

    def _read_disk_cache(self):
        if not self._cache_path or not os.path.isfile(self._cache_path):
            return {}
        try:
            with open(self._cache_path, encoding="utf-8") as f:
                data = json.load(f)
        except (OSError, ValueError):
            return {}
        return data if isinstance(data, dict) else {}

    def _load_disk_cache(self):
        """Diskteki önbelleği belleğe yükler."""
        data = self._read_disk_cache()
        bucket = data.get(self.model_path)
        if not isinstance(bucket, dict):
            return
        with self._cache_lock:
            self._cache.update(
                {k: v for k, v in bucket.items()
                 if isinstance(k, str) and isinstance(v, str)}
            )
            self._trim_cache_unlocked()

    def _save_disk_cache(self):
        """Bellekteki önbelleği diske yazar."""
        if not self._cache_path:
            return
        cache_dir = os.path.dirname(self._cache_path)
        try:
            if cache_dir:
                os.makedirs(cache_dir, exist_ok=True)
            data = self._read_disk_cache()
            with self._cache_lock:
                data[self.model_path] = dict(self._cache)
            fd, tmp_path = tempfile.mkstemp(dir=cache_dir or None)
            try:
                with os.fdopen(fd, "w", encoding="utf-8") as f:
                    json.dump(data, f, ensure_ascii=False)
                os.replace(tmp_path, self._cache_path)
            finally:
                try:
                    os.remove(tmp_path)
                except OSError:
                    pass  # ignore intentionally
        except OSError:
            pass  # ignore intentionally

    def _trim_cache_unlocked(self):
        """Önbelleği üst sınıra indirir (en eski kayıtlar silinir)."""
        limit = self._max_cache_entries
        if not limit or limit <= 0:
            return
        while len(self._cache) > limit:
            self._cache.pop(next(iter(self._cache)))

    def encode(self, text):
        text = (text or "").strip()
        if not text:
            return []
        tokens = self.source_spm.encode(text, out_type=str)
        if self.eos_token and not self.auto_add_source_eos:
            tokens.append(self.eos_token)
        return tokens

    def decode(self, tokens):
        return self.target_spm.decode(tokens)

    def translate(self, text):
        key = (text or "").strip()
        if not key:
            raise ValueError("Translation input is empty.")
        with self._cache_lock:
            if key in self._cache:
                value = self._cache.pop(key)
                self._cache[key] = value
                return value

        tokens = self.encode(key)
        if not tokens:
            raise ValueError("Translation input is empty.")

        results = self.translator.translate_batch([tokens])
        if not results or not results[0].hypotheses:
            raise RuntimeError("Offline translation returned no result.")

        result = self.decode(results[0].hypotheses[0])
        with self._cache_lock:
            self._cache[key] = result
            self._trim_cache_unlocked()
        self._save_disk_cache()
        return result

    def clear_cache(self):
        """Çeviri önbelleğini (bellek ve disk) temizler."""
        with self._cache_lock:
            self._cache.clear()
        self._save_disk_cache()
