"""Kelime Öğren - istatistik dosyası yolu ve TOML yükleme/kaydetme (mixin)."""

import datetime
import glob
import hashlib
import os
import tempfile
import uuid

import tomllib

import tomli_w

from .common import data_path, logger

_RESERVED_KEYS = ('_streak', '_last_study_date')
_STATS_RESERVED_KEYS = frozenset({*_RESERVED_KEYS, 'session_words'})


def _atomic_toml_write(filename, data) -> None:
    """TOML verisini geçici dosyaya yazıp atomik olarak hedefe taşır."""
    fd, tmp_path = tempfile.mkstemp(dir=os.path.dirname(filename), suffix='.tmp')
    with os.fdopen(fd, 'wb') as f:
        tomli_w.dump(data, f)
    os.replace(tmp_path, filename)


def _unique_id_from_data(data):
    meta = data.get('meta')
    return meta.get('unique_id') if isinstance(meta, dict) else None


class StatsStorageMixin:
    def _get_stats_file_path(self, toml_file) -> str:
        """TOML dosyası için istatistik dosyası yolunu oluştur - stats/ klasöründe"""
        # Stats klasörünü oluştur (varsa hata vermez)
        stats_dir = data_path("stats")
        try:
            os.makedirs(stats_dir, exist_ok=True)
        except OSError as e:
            logger.warning(f"İstatistik klasörü oluşturulamadı: {e}")

        if not toml_file:
            # Varsayılan global stats - artık stats/ klasöründe
            return os.path.join(stats_dir, "learning_stats.toml")

        # Önce TOML dosyasından unique_id'yi okumayı dene
        unique_id = self._read_unique_id_from_toml(toml_file)

        if unique_id:
            # TOML'da unique_id varsa bunu kullan
            stats_filename = f"learning_stats_{unique_id}.toml"
        else:
            # Yoksa dosya adından hash oluştur (geriye dönük uyumluluk)
            file_name = os.path.basename(toml_file)
            file_hash = hashlib.blake2b(file_name.encode('utf-8'), digest_size=4).hexdigest()
            stats_filename = f"learning_stats_{file_hash}.toml"

        # YENİ: stats/ altına kaydet
        return os.path.join(stats_dir, stats_filename)

    def _read_unique_id_from_toml(self, toml_file):
        """TOML dosyasından unique_id oku"""
        if not os.path.exists(toml_file):
            return None

        try:
            with open(toml_file, 'rb') as f:
                data = tomllib.load(f)
            # [meta] section'ındaki unique_id'yi oku
            return _unique_id_from_data(data)
        except (OSError, ValueError, KeyError, TypeError) as e:
            logger.debug(f"unique_id okuma hatası: {e}")
            return None

    def _migrate_old_stats_files(self) -> None:
        """Eski stats dosyalarını stats/ klasörüne taşı (bir kerelik migrasyon)"""
        stats_dir = data_path("stats")
        # Stats klasörü zaten varsa migrasyon yapılmış demektir
        if os.path.exists(stats_dir):
            return

        # Taşınacak dosyalar:
        # 1. Root'taki learning_stats_*.toml dosyaları
        # 2. Root'taki learning_stats.toml (varsayılan)
        old_stats_files = glob.glob(data_path("learning_stats_*.toml"))
        default_stats = data_path("learning_stats.toml")
        if os.path.exists(default_stats):
            old_stats_files.append(default_stats)

        if not old_stats_files:
            return

        # Stats klasörünü oluştur
        os.makedirs(stats_dir, exist_ok=True)

        migrated_count = 0
        for old_file in old_stats_files:
            filename = os.path.basename(old_file)
            try:
                if os.path.exists(old_file):
                    # Dosyayı taşı
                    os.rename(old_file, os.path.join(stats_dir, filename))
                    migrated_count += 1
                    logger.info(f"📁 Stats taşındı: {filename} → stats/")
            except OSError as e:
                logger.warning(f"⚠️ Stats taşınamadı {filename}: {e}")

        if migrated_count > 0:
            logger.info(f"✅ {migrated_count} stats dosyası stats/ klasörüne taşındı")

    def _ensure_unique_id_in_toml(self, toml_file):
        """TOML dosyasına unique_id ekle (yoksa)"""
        if not os.path.exists(toml_file):
            return None

        try:
            with open(toml_file, 'rb') as f:
                data = tomllib.load(f)

            # Zaten unique_id varsa return et
            existing = _unique_id_from_data(data)
            if existing:
                return existing

            # Yeni unique_id oluştur ve [meta] section ekle
            unique_id = str(uuid.uuid4())[:8]
            meta = data.setdefault('meta', {})
            meta['unique_id'] = unique_id
            meta['created_at'] = str(datetime.datetime.now())

            # TOML dosyasını güncelle
            _atomic_toml_write(toml_file, data)

            logger.info(f"✅ TOML dosyasına unique_id eklendi: {unique_id} -> {toml_file}")
            return unique_id
        except (OSError, ValueError) as e:
            logger.warning(f"unique_id ekleme hatası: {e}")
            return None

    def load_stats(self) -> dict:
        # JSON-TOML: Sadece TOML kullanılır
        try:
            if not os.path.exists(self.stats_file):
                return {}
            with open(self.stats_file, 'rb') as f:
                toml_data = tomllib.load(f)
        except (OSError, ValueError, TypeError) as e:
            logger.warning(f"İstatistik yükleme hatası: {e}")
            return {}

        # TOML'dan stats formatına çevir
        stats = {key: toml_data[key] for key in _RESERVED_KEYS if key in toml_data}
        # session_words TOML'dan yüklenmez - her oturumda sıfırdan başlar (STATS-5)
        words = toml_data.get('words', {})
        if not isinstance(words, dict):
            logger.warning(f"Bozuk istatistik dosyası (words bölümü): {self.stats_file}")
            words = {}
        for word, data in words.items():
            if word != 'session_words' and isinstance(data, dict):
                stats[word] = data

        logger.info(f"✅ İstatistik yüklendi (TOML): {self.stats_file}")
        return stats

    def save_stats(self) -> None:
        """Atomik yazma ile istatistikleri kaydet (Sadece TOML formatı)"""
        # session_words TOML'a kaydedilmez - sadece bellekte saklanır (STATS-5)
        toml_data = {key: self.stats[key] for key in _RESERVED_KEYS if key in self.stats}
        toml_data['words'] = {
            key: value for key, value in self.stats.items()
            if key not in _STATS_RESERVED_KEYS and isinstance(value, dict)
        }
        try:
            _atomic_toml_write(self.stats_file, toml_data)
            logger.info(f"✅ İstatistik kaydedildi (TOML): {self.stats_file}")
        except OSError as e:
            logger.error(f"Stats kaydetme hatası: {e}")
