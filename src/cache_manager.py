"""Kelime Öğren - önbellek yöneticisi."""

import os
import threading
from typing import Any, Optional

try:
    import tomllib as tomli
except ImportError:
    import tomli

from .common import data_path, logger

class CacheManager:
    MAX_CACHE_SIZE = 1000  # Cache boyut limiti
    
    def __init__(self, cache_file="cache.toml"):
        self.cache_file = data_path(cache_file)
        self._dirty = False
        self._lock = threading.Lock()
        self.cache = self._load_from_disk()

    def _load_from_disk(self) -> dict:
        """Önbelleği diskten yükler. Hata olursa boş dict döner."""
        if not os.path.exists(self.cache_file):
            return {}
        try:
            try:
                import tomllib
            except ImportError:
                try:
                    import tomli as tomllib
                except ImportError:
                    logger.warning("TOML okuyucu yok, boş cache başlatılıyor")
                    return {}
            with open(self.cache_file, 'rb') as f:
                data = tomllib.load(f)
            if not isinstance(data, dict):
                logger.warning(f"Cache dosyası dict değil, sıfırlanıyor: {self.cache_file}")
                return {}
            logger.info(f"✅ Cache yüklendi: {len(data)} kayıt — {self.cache_file}")
            return data
        except (tomli.TOMLDecodeError, OSError, FileNotFoundError) as e:
            logger.error(f"Cache okunamadı: {e}")
            return {}


    def save_cache(self) -> None:
        """Önbelleği dosyaya kaydeder (atomik write)."""
        try:
            import tomli_w
        except ImportError:
            logger.error("TOML yazıcı yok (pip install tomli_w), cache kaydedilemedi")
            return
        
        with self._lock:
            cache_snapshot = dict(self.cache)
        
        import tempfile
        fd, tmp_path = tempfile.mkstemp(dir=os.path.dirname(self.cache_file), suffix='.tmp')
        try:
            with os.fdopen(fd, 'wb') as f:
                tomli_w.dump(cache_snapshot, f)
            os.replace(tmp_path, self.cache_file)
            logger.info(f"Önbellek kaydedildi: {self.cache_file}")
        except (OSError, PermissionError, IOError) as e:
            logger.error(f"Cache kaydedilemedi: {e}")
            try:
                os.unlink(tmp_path)
            except OSError:
                pass

    def get(self, key: str) -> Optional[Any]:
        """Belirli bir anahtar için önbelleğe bakar."""
        with self._lock:
            return self.cache.get(key)


    def set(self, key: str, value: Any):
        """Bir anahtar-değer çiftini önbelleğe ekler ve dirty flag ayarlar."""
        with self._lock:
            if len(self.cache) >= self.MAX_CACHE_SIZE:
                # En eski girdiyi sil (insertion order Python 3.7+)
                oldest = next(iter(self.cache))
                del self.cache[oldest]
            self.cache[key] = value
            self._dirty = True

    def has(self, key: str) -> bool:
        """Belirli bir anahtarın önbellekte olup olmadığını kontrol eder."""
        with self._lock:
            return key in self.cache

    def flush(self) -> None:
        """Dirty flag varsa önbelleği diske yazar."""
        with self._lock:
            if not self._dirty:
                return
            self._dirty = False
        self.save_cache()

