"""Kelime Öğren - veri yükleme, istatistik ve yedekleme."""

import csv
import datetime
import hashlib
import json
import os
import re
import threading
import time
import tkinter as tk
from dataclasses import dataclass
from tkinter import filedialog, messagebox
from typing import Any, List, Optional

try:
    import tomllib as tomli
except ImportError:
    import tomli

try:
    from wordfreq import zipf_frequency
    WORDFREQ_AVAILABLE = True
except ImportError:
    zipf_frequency = None
    WORDFREQ_AVAILABLE = False
    # logger bu noktada henüz tanımlı değil, bu yüzden print kullanılıyor
    print("⚠️ wordfreq kütüphanesi bulunamadı. CEFR seviyesi belirleme devre dışı.")

from .ai_providers import AIAssistant
from .analysis import (
    _spacy_helper,
    extract_chunks_from_analysis,
    extract_sentence_elements_from_analysis,
)
from .common import (
    USER_DIR,
    _sentence_analysis_lock,
    _sentence_key,
    _toml_str,
    build_analysis_html,
    data_path,
    logger,
)

@dataclass
class WordEntry:
    english: str
    turkish: str
    sentence: str
    english_raw: Optional[str] = None
    turkish_sentence: str = ""
    hint: str = ""
    table_html: str = ""
    cefr_level: Optional[str] = None  # #3: CEFR seviyesi (A1, A2, B1, B2, C1, C2)
    zeyrek_is_turkish: Optional[bool] = False  # Zeyrek dil tespiti (True=Türkçe, False=İngilizce)
    language: str = "İngilizce→Türkçe"  # Dil etiketi (örn. "İngilizce→Türkçe")

_STATS_RESERVED_KEYS = frozenset({'_streak', '_last_study_date', 'session_words'})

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

class BackupManager:
    """Kullanıcı verilerinin (kelime dosyaları, istatistikler, açıklamalar)
    sıkıştırılmış yedeğini alır ve geri yükler. API anahtarları yedeğe girmez."""

    BACKUP_PATTERN = re.compile(r'^backup_(\d{8})_(\d{6})\.(zip|toml)$')
    EXCLUDED_FILES = frozenset({'api_keys.toml'})
    EXCLUDED_DIRS = frozenset({'backups', 'logs'})
    META_NAME = '_backup_meta.json'
    EXTERNAL_PREFIX = '_external/'

    def __init__(self, user_dir: str = None):
        self.user_dir = os.path.abspath(user_dir if user_dir else USER_DIR)
        self.backup_dir = os.path.join(self.user_dir, 'backups')

    def create_backup(self, last_file: str = None, stats_summary: str = "") -> str:
        """Kullanıcı verilerinden zip yedeği oluşturur; dosya yolunu döndürür."""
        import zipfile

        os.makedirs(self.backup_dir, exist_ok=True)
        timestamp = time.strftime("%Y%m%d_%H%M%S")
        backup_file = os.path.join(self.backup_dir, f"backup_{timestamp}.zip")
        tmp_path = backup_file + ".tmp"
        file_count = 0
        external_files = []

        try:
            with zipfile.ZipFile(tmp_path, 'w', zipfile.ZIP_DEFLATED) as zf:
                user_real = os.path.realpath(self.user_dir)
                for root, dirs, files in os.walk(self.user_dir):
                    dirs[:] = [d for d in dirs if d not in self.EXCLUDED_DIRS]
                    for name in files:
                        if name in self.EXCLUDED_FILES or name.endswith('.tmp'):
                            continue
                        full = os.path.join(root, name)
                        if os.path.islink(full) or not os.path.isfile(full):
                            continue
                        rel = os.path.relpath(full, self.user_dir).replace(os.sep, '/')
                        zf.write(full, arcname=rel)
                        file_count += 1

                # Yüklenen kelime dosyası user_dir dışındaysa ayrıca ekle
                if last_file and os.path.isfile(last_file):
                    last_real = os.path.realpath(last_file)
                    inside = last_real == user_real or last_real.startswith(user_real + os.sep)
                    if not inside:
                        zf.write(last_file, arcname=self.EXTERNAL_PREFIX + os.path.basename(last_file))
                        external_files.append(last_file)
                        file_count += 1

                meta = {
                    'backup_time': timestamp,
                    'last_file': last_file or '',
                    'external_files': external_files,
                    'stats_summary': stats_summary or '',
                    'file_count': file_count,
                    'format_version': 2,
                }
                zf.writestr(self.META_NAME, json.dumps(meta, ensure_ascii=False, indent=2))
            os.replace(tmp_path, backup_file)
            logger.info(f"✅ Gerçek yedek oluşturuldu: {backup_file} ({file_count} dosya)")
            return backup_file
        except Exception:
            if os.path.exists(tmp_path):
                try:
                    os.unlink(tmp_path)
                except OSError:
                    pass
            raise

    def list_backups(self) -> list:
        """Yedek dosyalarını yeniden eskiye sıralı döndürür."""
        if not os.path.isdir(self.backup_dir):
            return []
        items = []
        for name in os.listdir(self.backup_dir):
            m = self.BACKUP_PATTERN.match(name)
            if m:
                items.append((m.group(1) + m.group(2), name))
        items.sort(reverse=True)
        return [name for _, name in items]

    def _safe_rel(self, name: str):
        """Zip içi yolu güvenli biçimde doğrular; geçersizse None döner."""
        norm = name.replace('\\', '/')
        if not norm or norm.startswith('/') or ':' in norm.split('/')[0]:
            return None
        parts = [p for p in norm.split('/') if p]
        if not parts or any(p in ('..', '.') for p in parts):
            return None
        return '/'.join(parts)

    def restore_backup(self, backup: str) -> dict:
        """Zip yedeğini user_dir içine geri yükler. API anahtarlarına dokunmaz."""
        import shutil
        import tempfile
        import zipfile

        name = os.path.basename(backup)
        path = backup if os.path.exists(backup) else os.path.join(self.backup_dir, name)
        if not os.path.isfile(path):
            raise FileNotFoundError(f"Yedek bulunamadı: {name}")
        if not path.lower().endswith('.zip'):
            raise ValueError("Eski özet yedekleri (.toml) kelime verisi içermez; geri yüklenemez.")

        restored = 0
        skipped = 0
        meta = {}
        restored_word_file = None
        staging = tempfile.mkdtemp(prefix="kelimeogren-restore-")
        try:
            with zipfile.ZipFile(path, 'r') as zf:
                for info in zf.infolist():
                    if info.is_dir():
                        continue
                    safe = self._safe_rel(info.filename)
                    if safe is None:
                        skipped += 1
                        continue
                    if safe == self.META_NAME:
                        try:
                            meta = json.loads(zf.read(info))
                        except (ValueError, TypeError):
                            meta = {}
                        continue
                    parts = safe.split('/')
                    if parts[0] in self.EXCLUDED_DIRS or parts[-1] in self.EXCLUDED_FILES:
                        skipped += 1
                        continue
                    if parts[0] == '_external':
                        if len(parts) < 2:
                            skipped += 1
                            continue
                        target_rel = parts[-1]
                    else:
                        target_rel = safe
                    stage_path = os.path.join(staging, target_rel.replace('/', os.sep))
                    os.makedirs(os.path.dirname(stage_path), exist_ok=True)
                    with zf.open(info) as src, open(stage_path, 'wb') as dst:
                        shutil.copyfileobj(src, dst)
                    restored += 1
                    if parts[0] == '_external':
                        restored_word_file = os.path.join(self.user_dir, target_rel)
                # staging'den user_dir'e atomik kopyala
                for root, _, files in os.walk(staging):
                    for fname in files:
                        src = os.path.join(root, fname)
                        rel = os.path.relpath(src, staging)
                        dst = os.path.join(self.user_dir, rel)
                        os.makedirs(os.path.dirname(dst), exist_ok=True)
                        tmp_dst = dst + '.restore.tmp'
                        shutil.copy2(src, tmp_dst)
                        os.replace(tmp_dst, dst)
            logger.info(f"✅ Yedek geri yüklendi: {name} ({restored} dosya)")
        finally:
            shutil.rmtree(staging, ignore_errors=True)

        if not restored_word_file:
            candidate = meta.get('last_file') or ''
            if candidate and os.path.isfile(candidate):
                restored_word_file = candidate
            elif candidate:
                fallback = os.path.join(self.user_dir, os.path.basename(candidate))
                if os.path.isfile(fallback):
                    restored_word_file = fallback
        return {
            'files': restored,
            'skipped': skipped,
            'meta': meta,
            'word_file': restored_word_file,
        }

    def cleanup_old_backups(self, keep: int = 10) -> int:
        """Yedeklerden son `keep` tanesini saklar; silinen sayısını döndürür."""
        if not os.path.isdir(self.backup_dir):
            return 0
        items = []
        for name in os.listdir(self.backup_dir):
            m = self.BACKUP_PATTERN.match(name)
            if m:
                items.append((m.group(1) + m.group(2), name))
        items.sort(reverse=True)
        deleted = 0
        for _, name in items[keep:]:
            try:
                os.unlink(os.path.join(self.backup_dir, name))
                deleted += 1
            except OSError as e:
                logger.warning(f"Yedek silinemedi {name}: {e}")
        return deleted

class LearningStats:
    def __init__(self, current_toml_file=None):
        # JSON-TOML: Sadece TOML kullanılır
        # STATS-FIX: Dosya bazlı istatistik takibi - her TOML dosyası için ayrı stats dosyası
        self.current_toml_file = current_toml_file
        # STATS-ORG: Eski stats dosyalarını stats/ klasörüne taşı
        self._migrate_old_stats_files()
        self.stats_file = self._get_stats_file_path(current_toml_file)
        self.stats = self.load_stats()

    def _get_stats_file_path(self, toml_file) -> str:
        """TOML dosyası için istatistik dosyası yolunu oluştur - stats/ klasöründe"""
        # Stats klasörünü oluştur (varsa hata vermez)
        stats_dir = data_path("stats")
        os.makedirs(stats_dir, exist_ok=True)
        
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
    
    def _read_unique_id_from_toml(self, toml_file) -> Optional[str]:
        """TOML dosyasından unique_id oku"""
        if not os.path.exists(toml_file):
            return None
        
        try:
            try:
                import tomllib
            except ImportError:
                import tomli as tomllib
            
            with open(toml_file, 'rb') as f:
                data = tomllib.load(f)
            
            # [meta] section'ındaki unique_id'yi oku
            if 'meta' in data and 'unique_id' in data['meta']:
                return data['meta']['unique_id']
            
            return None
        except (tomllib.TOMLDecodeError, OSError, KeyError, TypeError) as e:
            logger.debug(f"unique_id okuma hatası: {e}")
            return None

    def _migrate_old_stats_files(self) -> None:
        """Eski stats dosyalarını stats/ klasörüne taşı (bir kerelik migrasyon)"""
        import glob
        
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
            new_path = os.path.join(stats_dir, filename)
            
            try:
                if os.path.exists(old_file):
                    # Dosyayı taşı
                    os.rename(old_file, new_path)
                    migrated_count += 1
                    logger.info(f"📁 Stats taşındı: {filename} → stats/")
            except (OSError, PermissionError, FileNotFoundError) as e:
                logger.warning(f"⚠️ Stats taşınamadı {filename}: {e}")

        if migrated_count > 0:
            logger.info(f"✅ {migrated_count} stats dosyası stats/ klasörüne taşındı")
    
    def _ensure_unique_id_in_toml(self, toml_file) -> Optional[str]:
        """TOML dosyasına unique_id ekle (yoksa)"""
        if not os.path.exists(toml_file):
            return None
        
        try:
            try:
                import tomllib
            except ImportError:
                import tomli as tomllib

            try:
                import tomli_w
            except ImportError:
                logger.error("tomli_w bulunamadı — pip install tomli-w")
                return None
            
            with open(toml_file, 'rb') as f:
                data = tomllib.load(f)
            
            # Zaten unique_id varsa return et
            if 'meta' in data and 'unique_id' in data['meta']:
                return data['meta']['unique_id']
            
            # Yeni unique_id oluştur
            import uuid
            unique_id = str(uuid.uuid4())[:8]
            
            # [meta] section ekle
            if 'meta' not in data:
                data['meta'] = {}
            data['meta']['unique_id'] = unique_id
            data['meta']['created_at'] = str(datetime.datetime.now())
            
            # TOML dosyasını güncelle
            import tempfile
            fd, tmp_path = tempfile.mkstemp(dir=os.path.dirname(toml_file), suffix='.tmp')
            with os.fdopen(fd, 'wb') as f:
                tomli_w.dump(data, f)
            os.replace(tmp_path, toml_file)
            
            logger.info(f"✅ TOML dosyasına unique_id eklendi: {unique_id} -> {toml_file}")
            return unique_id
        except (OSError, PermissionError, tomllib.TOMLDecodeError) as e:
            logger.warning(f"unique_id ekleme hatası: {e}")
            return None

    def set_current_toml_file(self, toml_file) -> None:
        """Aktif TOML dosyasını değiştir ve istatistikleri yeniden yükle"""
        if toml_file == self.current_toml_file:
            return  # Dosya değişmedi, işlem gerekmez
        
        # Eski istatistikleri kaydet
        self.save_stats()
        
        # Yeni TOML dosyasına unique_id ekle (yoksa)
        self._ensure_unique_id_in_toml(toml_file)
        
        # Yeni dosya için stats dosyası yolunu hesapla
        self.current_toml_file = toml_file
        self.stats_file = self._get_stats_file_path(toml_file)
        
        # Yeni istatistikleri yükle
        self.stats = self.load_stats()
        logger.info(f"📊 İstatistik dosyası değiştirildi: {self.stats_file}")
        
        # Dosya yoksa boş istatistik dosyası oluştur (ilk kullanım için)
        if not os.path.exists(self.stats_file):
            self.save_stats()

    def load_stats(self) -> dict:
        # JSON-TOML: Sadece TOML kullanılır
        try:
            try:
                import tomllib
            except ImportError:
                try:
                    import tomli as tomllib
                except ImportError:
                    logger.warning("TOML okuyucu yok (pip install tomli), boş stats başlatılıyor")
                    return {}
            if os.path.exists(self.stats_file):
                with open(self.stats_file, 'rb') as f:
                    toml_data = tomllib.load(f)
                
                # TOML'dan stats formatına çevir
                stats = {}
                # Reserved keys
                reserved = ['_streak', '_last_study_date']
                for key in reserved:
                    if key in toml_data:
                        stats[key] = toml_data[key]

                # session_words TOML'dan yüklenmez - her oturumda sıfırdan başlar (STATS-5)
                # Eski TOML'da string olarak varsa, yoksay

                # Kelime istatistikleri (session_words hariç)
                if 'words' in toml_data:
                    for word, data in toml_data['words'].items():
                        if word != 'session_words':  # Skip session_words if it's in words section
                            stats[word] = data
                
                logger.info(f"✅ İstatistik yüklendi (TOML): {self.stats_file}")
                return stats
        except (OSError, PermissionError) as e:
            logger.warning(f"İstatistik dosyası erişim hatası: {e}")
        except (tomli.TOMLDecodeError, ValueError, TypeError) as e:
            logger.warning(f"İstatistik yükleme hatası (parse): {e}", exc_info=True)

        return {}

    def save_stats(self) -> None:
        """Atomik yazma ile istatistikleri kaydet (Sadece TOML formatı)"""
        try:
            import tempfile
            
            # JSON-TOML: TOML formatına çevir
            toml_data = {}
            reserved = ['_streak', '_last_study_date']
            for key in reserved:
                if key in self.stats:
                    toml_data[key] = self.stats[key]

            # session_words TOML'a kaydedilmez - sadece bellekte saklanır (STATS-5)

            # Kelime istatistikleri (reserved keys hariç)
            toml_data['words'] = {}
            for key, value in self.stats.items():
                if key not in reserved and key != 'session_words' and isinstance(value, dict):
                    toml_data['words'][key] = value
            
            # TOML olarak kaydet (tomli_w yoksa manuel yaz)
            try:
                import tomli_w
                fd, tmp_path = tempfile.mkstemp(dir=os.path.dirname(self.stats_file), suffix='.tmp')
                with os.fdopen(fd, 'wb') as f:
                    tomli_w.dump(toml_data, f)
                os.replace(tmp_path, self.stats_file)
                logger.info(f"✅ İstatistik kaydedildi (TOML): {self.stats_file}")
            except ImportError:
                # tomli_w yoksa manuel TOML yaz
                fd, tmp_path = tempfile.mkstemp(dir=os.path.dirname(self.stats_file), suffix='.tmp')
                with os.fdopen(fd, 'w', encoding='utf-8') as f:
                    # TOML header
                    f.write('# Learning Statistics\n# JSON-TOML migration\n\n')
                    # Reserved keys
                    for key in reserved:
                        if key in toml_data:
                            val = toml_data[key]
                            if isinstance(val, (int, float)):
                                f.write(f'{key} = {val}\n')
                            else:
                                f.write(f'{key} = "{val}"\n')
                    # Words section
                    f.write('\n[words]\n')
                    for word, data in toml_data.get('words', {}).items():
                        f.write(f'\n[words.{word}]\n')
                        f.write(f'correct = {data.get("correct", 0)}\n')
                        f.write(f'total = {data.get("total", 0)}\n')
                        f.write(f'last_review = {data.get("last_review", 0)}\n')
                        if 'avg_time_ms' in data:
                            f.write(f'avg_time_ms = {data["avg_time_ms"]}\n')
                        for extra_key in ('ease', 'repetitions', 'interval_days', 'due'):
                            if extra_key in data:
                                f.write(f'{extra_key} = {data[extra_key]}\n')
                os.replace(tmp_path, self.stats_file)
                logger.info(f"✅ İstatistik kaydedildi (TOML manual): {self.stats_file}")
                
        except (OSError, PermissionError, IOError) as e:
            logger.error(f"Stats kaydetme hatası: {e}")

    def update_word_progress(self, word, is_correct, response_time_ms=None) -> None:
        """Kelime ilerlemesini güncelle (opsiyonel cevap süresi ile)"""
        if not word or word in _STATS_RESERVED_KEYS:
            return
        if not isinstance(word, str):
            logger.warning(f"update_word_progress: string değil, atlandı")
            return
        if len(word.strip()) < 2:
            return
        now = time.time()
        word = word.strip().lower()
        if word not in self.stats or not isinstance(self.stats[word], dict):
            self.stats[word] = {'correct': 0, 'total': 0, 'last_review': now, 'avg_time_ms': 0}
        entry = self.stats[word]
        entry['total'] += 1
        entry['last_review'] = now
        if is_correct:
            entry['correct'] += 1
        # Aralıklı tekrar planını güncelle
        self._update_review_schedule(entry, is_correct, now)
        # Cevap süresi kaydet (moving average)
        if response_time_ms is not None and response_time_ms > 0:
            old_avg = entry.get('avg_time_ms', 0)
            total = entry['total']
            # Yeni ortalama = (eski * (n-1) + yeni) / n
            entry['avg_time_ms'] = int((old_avg * (total - 1) + response_time_ms) / total)
        # Her güncellemede streak kontrolü
        self._update_daily_streak()
        self.save_stats()

    _REVIEW_EASE_START = 2.5
    _REVIEW_EASE_MIN = 1.3
    _REVIEW_SECONDS_PER_DAY = 86400

    def _update_review_schedule(self, entry: dict, is_correct: bool, now: float = None) -> None:
        """Aralıklı tekrar planını güncelle (SM-2 benzeri basit model).

        Doğru cevap: aralık sırayla 1 gün, 3 gün, sonra her seferinde
        aralık x kolaylık çarpanı olur. Yanlış cevap: aralık sıfırlanır,
        kelime hemen tekrar listesine döner ve kolaylık çarpanı düşer.
        """
        if now is None:
            now = time.time()
        ease = float(entry.get('ease', self._REVIEW_EASE_START))
        repetitions = int(entry.get('repetitions', 0))
        interval = float(entry.get('interval_days', 0) or 0)
        if is_correct:
            repetitions += 1
            if repetitions == 1:
                interval = 1.0
            elif repetitions == 2:
                interval = 3.0
            else:
                interval = round(max(1.0, interval) * ease, 2)
        else:
            repetitions = 0
            interval = 0.0
            ease = max(self._REVIEW_EASE_MIN, ease - 0.2)
        entry['ease'] = round(ease, 2)
        entry['repetitions'] = repetitions
        entry['interval_days'] = interval
        entry['due'] = now + interval * self._REVIEW_SECONDS_PER_DAY if interval > 0 else now

    def get_due_timestamp(self, word: str) -> float:
        """Kelimenin tekrar zamanı (epoch saniye). Hiç çalışılmamışsa 0."""
        data = self.stats.get(word)
        if not isinstance(data, dict):
            return 0
        if 'due' in data:
            try:
                return float(data['due'])
            except (TypeError, ValueError):
                return 0
        # Eski kayıtlarda due alanı yok: son tekrar + 1 gün kabul et
        try:
            last = float(data.get('last_review', 0) or 0)
        except (TypeError, ValueError):
            last = 0
        return last + self._REVIEW_SECONDS_PER_DAY if last else 0

    def is_word_due(self, word: str, now: float = None) -> bool:
        """Kelimenin tekrar zamanı gelmiş mi?"""
        if now is None:
            now = time.time()
        return self.get_due_timestamp(word) <= now

    def get_due_words(self, now: float = None) -> list:
        """Tekrar zamanı gelmiş kelimeler (en gecikmiş önce)."""
        if now is None:
            now = time.time()
        due_words = [
            word for word, data in self.stats.items()
            if word not in _STATS_RESERVED_KEYS
            and isinstance(data, dict)
            and self.get_due_timestamp(word) <= now
        ]
        return sorted(due_words, key=lambda w: self.get_due_timestamp(w))

    def get_mastery_level(self, word) -> float:
        if not word or word in _STATS_RESERVED_KEYS:
            return 0
        # STATS-3 FIX: Tip kontrolü - dict olmayan değerler için (örn: _streak integer)
        if word not in self.stats or not isinstance(self.stats[word], dict):
            return 0
        if self.stats[word].get('total', 0) == 0:
            return 0
        return (self.stats[word]['correct'] / self.stats[word]['total']) * 100

    def get_weak_words(self, threshold=60) -> list:
        # STATS-3 FIX: Sadece dict tipindeki kelime istatistiklerini kontrol et
        return [word for word, stats in self.stats.items()
                if word not in _STATS_RESERVED_KEYS
                and isinstance(stats, dict)
                and self.get_mastery_level(word) < threshold]

    def get_cefr_level(self, word) -> str:
        """Kelimenin CEFR seviyesini belirle (Zipf skoru kullanarak)"""
        if not WORDFREQ_AVAILABLE:
            return "?"
        try:
            score = zipf_frequency(word.lower(), 'en')
            if score >= 5.5: return "A1"
            elif score >= 4.5: return "A2"
            elif score >= 3.5: return "B1"
            elif score >= 2.5: return "B2"
            elif score >= 1.5: return "C1"
            else: return "C2"
        except (ImportError, ValueError, TypeError) as e:
            logger.warning(f"CEFR hesaplama hatası: {e}")
            return "?"

    def get_stats_summary(self) -> str:
        total_words = len([w for w in self.stats if w not in _STATS_RESERVED_KEYS])
        if total_words == 0:
            return "Henüz çalışma yapılmadı - İstatistikler çalışma sonrası görünecek"
        mastered = len([word for word in self.stats if word not in _STATS_RESERVED_KEYS and self.get_mastery_level(word) >= 80])
        weak = len(self.get_weak_words())
        streak = self.stats.get('_streak', 0)
        
        # Ortalama cevap süresi
        avg_times = [s.get('avg_time_ms', 0) for s in self.stats.values() if isinstance(s, dict) and s.get('avg_time_ms', 0) > 0]
        avg_time_str = f"{int(sum(avg_times)/len(avg_times)/1000)}sn" if avg_times else ""

        # CEFR seviyesi dağılımı (sadece wordfreq yüklüyse)
        if WORDFREQ_AVAILABLE:
            cefr_counts = {"A1": 0, "A2": 0, "B1": 0, "B2": 0, "C1": 0, "C2": 0}
            for word in self.stats:
                if word in _STATS_RESERVED_KEYS or not isinstance(self.stats[word], dict):
                    continue
                # STATS-FIX: CEFR seviyesini get_cefr_level() ile hesapla (istatistik dosyasında saklanmaz)
                cefr_level = self.get_cefr_level(word)
                if cefr_level in cefr_counts:
                    cefr_counts[cefr_level] += 1

            a_total = cefr_counts["A1"] + cefr_counts["A2"]
            b_total = cefr_counts["B1"] + cefr_counts["B2"]
            c_total = cefr_counts["C1"] + cefr_counts["C2"]

        # Build stats string with conditional average time display
        stats_parts = [f"🔥 Seri: {streak} gün"]
        if avg_time_str:
            stats_parts.append(f"⏱️ Ort: {avg_time_str}")
        stats_parts.append(f"Toplam: {total_words} | Öğrenilen: {mastered} | Zayıf: {weak}")
        due_count = len(self.get_due_words())
        if due_count:
            stats_parts.append(f"⏰ Tekrar zamanı: {due_count}")
        if WORDFREQ_AVAILABLE:
            stats_parts.append(f"A={a_total} B={b_total} C={c_total}")
        return "\n".join(stats_parts)

    # Hata 11 (Option A): session_words feature tamamen kaldırıldı
    # - get_recent_session_words() kaldırıldı
    # - add_session_words() kaldırıldı
    # - _select_words_by_session'de kullanımı kaldırıldı

    def _update_daily_streak(self) -> None:
        """Günlük çalışma zincirini güncelle (özel metod)"""
        from datetime import datetime, timedelta
        today = datetime.now().date()
        last_date_str = self.stats.get('_last_study_date')
        streak = self.stats.get('_streak', 0)
        
        if last_date_str:
            last_date = datetime.fromisoformat(last_date_str).date()
            if last_date == today:
                return  # Bugün zaten güncellendi
            elif last_date == today - timedelta(days=1):
                streak += 1  # Zincir devam etti
            else:
                streak = 1  # Zincir kırıldı, yeniden başla
        else:
            streak = 1  # İlk çalışma
        
        self.stats['_streak'] = streak
        self.stats['_last_study_date'] = today.isoformat()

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

class WordDataLoader:
    def __init__(self):
        self.entries = []
        self.last_file_path = None
        self.phonetic_dict = {
            "apple": "æpl", "book": "bʊk", "house": "haʊs", "water": "wɔːtər",
            "happy": "hæpi", "hello": "həˈloʊ", "world": "wɜːrld", "people": "piːpl",
            "time": "taɪm", "good": "gʊd", "make": "meɪk", "work": "wɜːrk",
            "life": "laɪf", "day": "deɪ", "way": "weɪ", "man": "mæn",
            "woman": "wʊmən", "child": "tʃaɪld", "year": "jɪr", "government": "gʌvərnmənt",
            "company": "kʌmpəni", "system": "sɪstəm", "program": "proʊgræm", "question": "kwestʃən",
            "right": "raɪt", "number": "nʌmbər", "point": "pɔɪnt", "home": "hoʊm",
            "school": "skuːl", "place": "pleɪs", "money": "mʌni", "business": "bɪznəs",
            "important": "ɪmˈpɔrtənt", "different": "dɪfərənt", "another": "ənʌðər",
            "because": "bɪkɔz", "through": "θru", "thought": "θɔt", "enough": "ɪnʌf",
            "beautiful": "bjuːtəfəl", "education": "edʒuˈkeɪʃən", "information": "ɪnfərˈmeɪʃən",
            "development": "dɪˈveləpmənt", "experience": "ɪkˈspɪriəns", "environment": "ɪnˈvaɪrənmənt"
        }
        user_safe = {"courage", "lord", "nothing", "prophet", "based", "without",
                     "moreover", "by", "success", "recipe", "our", "find",
                     "before", "one", "institute"}
        phon_keys = set(self.phonetic_dict.keys())
        self.COMMON_WORDS = set(w.lower() for w in (user_safe | phon_keys))
        self.COMMON_WORDS.update(self.load_common_words_from_file())
        logger.info(f"Toplam sık kelime sayısı: {len(self.COMMON_WORDS)}")
        self.DEFAULT_PROPER_NOUNS = set()
        self.user_approved_nouns: dict[str, bool] = {}
        self.load_proper_nouns_from_file()
        self.ai_assistant = AIAssistant()
        self.api_status = "Pasif"
        # API key'ler artık api_keys.toml'dan yükleniyor (AIAssistant içinde)
        self.last_file_hash = None
        self.last_modification_time = None
        self.last_content_hash = None
        # STATS-FIX: LearningStats WordDataLoader'dan kaldırıldı - sadece KelimeOgrenApp'de kullanılır


    def get_enhanced_phonetic_pronunciation(self, word) -> str:
        """Gelişmiş fonetik telaffuz sistemi"""
        word_lower = word.lower().strip()
        # Tek birleşik sözlük kullan
        if word_lower in self.phonetic_dict:
            return self.phonetic_dict[word_lower]
        return f"/{word}/"

    def advanced_approximate_pronunciation(self, word) -> str:
        """Gelişmiş yaklaşık telaffuz algoritması"""
        pronunciation = word.lower()
        # Gelişmiş değiştirme kuralları
        advanced_replacements = {
            # Özel kombinasyonlar
            'ch': 'ç', 'sh': 'ş', 'th': 't', 'ph': 'f', 'gh': 'f',
            'tion': 'şın', 'sion': 'jın', 'cial': 'şıl', 'tial': 'şıl',
            'ough': 'of', 'augh': 'of', 'eigh': 'ey', 'igh': 'ay',
            # Sesli harf kalıpları
            'ai': 'ey', 'ay': 'ey', 'ea': 'i', 'ee': 'i', 'ei': 'ay',
            'ie': 'ay', 'oa': 'o', 'oe': 'o', 'ue': 'u', 'ui': 'u',
            'ey': 'i', 'oy': 'oy', 'oi': 'oy',
            # Ünsüz kalıpları
            'ck': 'k', 'dg': 'c', 'tch': 'ç', 'dge': 'c',
            'kn': 'n', 'gn': 'n', 'pn': 'n', 'ps': 's',
            'rh': 'r', 'wr': 'r', 'wh': 'v', 'mb': 'm'
        }
        # Özel kelimeler için öncelikli kontrol
        for pattern, replacement in advanced_replacements.items():
            if pattern in pronunciation:
                pronunciation = pronunciation.replace(pattern, replacement)
        # Temel kurallar (mevcut sistem)
        basic_replacements = {
            'tion': 'şın', 'sion': 'jın', 'ch': 'ç', 'sh': 'ş', 'th': 't',
            'ph': 'f', 'gh': 'f', 'ck': 'k', 'qu': 'kv', 'x': 'ks',
            'y': 'i', 'ee': 'i', 'ea': 'i', 'oo': 'u', 'ou': 'av',
            'ow': 'ov', 'ay': 'ey', 'ai': 'ey', 'ey': 'i', 'ie': 'ay',
            'igh': 'ay', 'oy': 'oy', 'oi': 'oy', 'ar': 'ar', 'er': 'ır',
            'ir': 'ır', 'or': 'or', 'ur': 'ır'
        }
        for eng, phon in basic_replacements.items():
            pronunciation = pronunciation.replace(eng, phon)
        return f"/{pronunciation}/"

    def get_phonetic_pronunciation(self, word, context="") -> str:
        """Gelişmiş fonetik telaffuz (mevcut fonksiyonun güncellenmiş hali)"""
        word_lower = word.lower().strip()
        
        # 0. Context-aware telaffuz (spaCy POS ile)
        if context and _spacy_helper.available:
            pos = _spacy_helper.get_pos(word, context)
            # Context-aware özel sözlük
            context_pronunciations = {
                ("read", "VERB"): "/riːd/",
                ("read", "NOUN"): "/red/",
                ("tear", "VERB"): "/teər/",
                ("tear", "NOUN"): "/tɪər/",
                ("wind", "VERB"): "/waɪnd/",
                ("wind", "NOUN"): "/wɪnd/",
                ("bow", "VERB"): "/baʊ/",
                ("bow", "NOUN"): "/boʊ/",
                ("sow", "VERB"): "/saʊ/",
                ("sow", "NOUN"): "/soʊ/",
                ("close", "VERB"): "/kloʊz/",
                ("close", "ADJ"): "/kloʊs/",
                ("use", "VERB"): "/juːz/",
                ("use", "NOUN"): "/juːs/",
            }
            key = (word_lower, pos)
            if key in context_pronunciations:
                return context_pronunciations[key]
        
        # 1. Önce gelişmiş IPA sözlüğünde ara
        enhanced_result = self.get_enhanced_phonetic_pronunciation(word_lower)
        if enhanced_result and enhanced_result != "/" + word_lower + "/":
            return enhanced_result
        # 2. Mevcut sistemle devam et
        if word_lower in self.phonetic_dict:
            return self.phonetic_dict[word_lower]
        # 3. Gelişmiş yaklaşık telaffuz
        return self.advanced_approximate_pronunciation(word_lower)

    def get_turkish_approximation(self, word) -> str:
        """Türkçe yaklaşık okunuş"""
        word_lower = word.lower()
        # Özel kelimeler için hazır okunuşlar
        turkish_approx_dict = {
            "apple": "epıl", "book": "buk", "house": "havs", 
            "water": "votır", "beautiful": "bütiful", 
            "information": "informeyşın", "development": "divelıpmınt",
            "experience": "ekspiriıns", "environment": "envayrınmınt",
            "government": "gavırnmınt", "company": "kampıni",
            "system": "sistım", "program": "progırem",
            "question": "kuvesçın", "people": "pipıl",
            "important": "importınt", "different": "difırınt",
            "another": "ınadır", "because": "bikoz",
            "through": "tıru", "thought": "tot", "enough": "inaf",
            "though": "do", "although": "oldou", "throughout": "tıruaut",
            "thorough": "torou", "weather": "vedır", "clothes": "klovz",
            "months": "mants", "sixth": "sikst", "twelfth": "tvelft"
        }
        if word_lower in turkish_approx_dict:
            return turkish_approx_dict[word_lower]
        # Dinamik yaklaşık okunuş
        return self.dynamic_turkish_approximation(word_lower)

    def dynamic_turkish_approximation(self, word) -> str:
        """Dinamik Türkçe yaklaşık okunuş"""
        approx = word
        # Türkçe ses kuralları
        turkish_rules = {
            'th': 't', 'ph': 'f', 'gh': 'f', 'sh': 'ş', 'ch': 'ç',
            'tion': 'şın', 'sion': 'jın', 'cial': 'şıl', 'tial': 'şıl',
            'ough': 'of', 'augh': 'of', 'eigh': 'ey',
            'ai': 'ey', 'ay': 'ey', 'ea': 'i', 'ee': 'i',
            'ie': 'ay', 'oa': 'o', 'oo': 'u', 'ou': 'av',
            'ow': 'ov', 'oy': 'oy', 'ur': 'ör', 'ir': 'ör',
            'er': 'ır', 'ar': 'ar', 'or': 'or'
        }
        for eng, tur in turkish_rules.items():
            approx = approx.replace(eng, tur)
        return approx

    def get_pronunciation_with_details(self, word, context="") -> dict:
        """Detaylı telaffuz bilgisi - telaffuz araçlarını kullanır"""
        word_lower = word.lower().strip()
        
        # 1. IPA (context-aware telaffuz ile)
        ipa = self.get_phonetic_pronunciation(word, context)
        
        # 2. Türkçe yaklaşık okunuş
        turkish_approx = self.get_turkish_approximation(word)
        
        # 3. spaCy POS (context-aware)
        pos = "UNKNOWN"
        if _spacy_helper.available:
            pos = _spacy_helper.get_pos(word, context)
        
        # 4. wordfreq Zipf skoru (zorluk)
        zipf_score = 0.0
        cefr_level = "N/A"
        if WORDFREQ_AVAILABLE:
            zipf_score = zipf_frequency(word_lower, 'en')
            # Zipf'ten CEFR tahmini - _calculate_cefr() ile aynı eşikler
            if zipf_score >= 5.5:
                cefr_level = "A1"
            elif zipf_score >= 4.5:
                cefr_level = "A2"
            elif zipf_score >= 3.5:
                cefr_level = "B1"
            elif zipf_score >= 2.5:
                cefr_level = "B2"
            elif zipf_score >= 1.5:
                cefr_level = "C1"
            elif zipf_score > 0:
                cefr_level = "C2"
            else:
                cefr_level = "?"
        
        # 5. Kural tabanlı yaklaşık telaffuz
        rule_based = self.advanced_approximate_pronunciation(word)
        
        # 6. AI telaffuz zorluğu analizi
        ai_difficulty = "N/A"
        try:
            ai_difficulty = self.ai_assistant.analyze_pronunciation_difficulty(word)
        except (ConnectionError, TimeoutError, ValueError, AttributeError):
            pass
        
        return {
            'word': word,
            'ipa': ipa,
            'turkish_approx': turkish_approx,
            'audio_available': word_lower in self.phonetic_dict,
            'pos': pos,
            'zipf_score': round(zipf_score, 2),
            'cefr_level': cefr_level,
            'rule_based': rule_based,
            'ai_difficulty': ai_difficulty,
            'context': context
        }


    def set_api_key(self, api_key, provider=None) -> bool:
        """API key'i ayarla ve api_keys.toml'a kaydet.
        
        Args:
            api_key: API key
            provider: 'ollama' veya 'cohere' (None ise varsayılan kullanılır)
            
        Returns:
            True → başarılı
            False → hata
        """
        success = self.ai_assistant.set_api_key(api_key, provider)
        if success:
            self.api_status = "Aktif"
            # api_keys.toml'a kaydet
            api_keys = self.ai_assistant.api_keys.copy()
            provider = provider or self.ai_assistant.client_preference or 'ollama'
            if provider == 'ollama':
                api_keys['ollama_key'] = api_key.strip()
            elif provider == 'cohere':
                api_keys['cohere'] = api_key.strip()
            elif provider == 'groq':
                api_keys['groq'] = api_key.strip()
            elif provider == 'nim':
                api_keys['nim'] = api_key.strip()
            self.ai_assistant.save_api_keys(api_keys)
        else:
            self.api_status = "Hata"
        return success

    def load_proper_nouns_from_file(self) -> None:
        file_path = data_path("proper_nouns.txt")
        if os.path.exists(file_path):
            with open(file_path, 'r', encoding='utf-8') as f:
                self.DEFAULT_PROPER_NOUNS = set(line.strip().lower() for line in f if line.strip())
            logger.info(f"Harici proper nouns yüklendi: {len(self.DEFAULT_PROPER_NOUNS)} adet")
        else:
            default_proper = {"tehran", "iran", "syria", "egypt", "iraq", "turkey",
                              "london", "paris", "new", "york", "pharaoh", "moscow", 
                              "beijing", "rome", "spain", "germany", "united", "states", 
                              "america", "usa", "uk", "iranian"}
            self.DEFAULT_PROPER_NOUNS = set(w.lower() for w in default_proper)
            self.save_proper_nouns_to_file()

    def save_proper_nouns_to_file(self) -> None:
        file_path = data_path("proper_nouns.txt")
        with open(file_path, 'w', encoding='utf-8') as f:
            for noun in sorted(self.DEFAULT_PROPER_NOUNS):
                f.write(noun + '\n')
        logger.info(f"Proper nouns kaydedildi: {file_path} ({len(self.DEFAULT_PROPER_NOUNS)} adet)")

    def generate_approximate_pronunciation(self, word) -> str:
        """Yaklaşık telaffuz oluştur - advanced kullan"""
        return self.advanced_approximate_pronunciation(word)

    def get_file_hash(self, file_path) -> str:
        hasher = hashlib.blake2b(digest_size=32)
        try:
            with open(file_path, 'rb') as f:
                for chunk in iter(lambda: f.read(4096), b""):
                    hasher.update(chunk)
            return hasher.hexdigest()
        except (OSError, PermissionError, FileNotFoundError) as e:
            logger.warning(f"Dosya hash hesaplanamadı: {file_path} - {e}")
            return None

    def should_reload_file(self, file_path) -> bool:
        if not file_path or not os.path.isfile(file_path):
            return True
        if getattr(self, 'last_file_path', None) != file_path:
            return True
        current_hash = self.get_file_hash(file_path)
        if getattr(self, 'last_file_hash', None) != current_hash:
            return True
        current_mod_time = os.path.getmtime(file_path)
        if getattr(self, 'last_modification_time', None) != current_mod_time:
            return True
        return False

    def load_entries_from_anki_csv(self, file_path) -> list:
        """Anki CSV dosyasından (Front;Back;Example) WordEntry listesi üretir."""
        entries = []
        with open(file_path, newline="", encoding="utf-8") as f:
            reader = csv.reader(f, delimiter=";")
            header = next(reader, None)
            if not header or [h.strip().lower() for h in header[:3]] != ["front", "back", "example"]:
                raise ValueError("Anki CSV başlığı 'Front;Back;Example' olmalıdır")
            for row in reader:
                if len(row) < 2 or not row[0].strip():
                    continue
                example = row[2].strip() if len(row) > 2 else ""
                entries.append(WordEntry(english=row[0].strip(), turkish=row[1].strip(), sentence=example, language="İngilizce→Türkçe"))
        return entries

    def load_entries_from_quizlet_txt(self, file_path) -> list:
        """Quizlet TXT dosyasından (İngilizce ↔ Türkçe) WordEntry listesi üretir."""
        entries = []
        with open(file_path, encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line or line.startswith("#"):
                    continue
                parts = line.split("\t")
                if len(parts) < 2:
                    raise ValueError("Quizlet satırı İngilizce ve Türkçe olmalı (tab ile ayrılmalı)")
                english = parts[0].strip()
                turkish = parts[1].strip()
                if not english:
                    continue
                entries.append(WordEntry(english=english, turkish=turkish, sentence="", language="İngilizce→Türkçe"))
        return entries

    def load_from_toml_file(self, file_path=None, parent_window=None, on_complete=None) -> bool:
        """TOML dosyasını arka planda yükler. Sonuç on_complete(bool) ile bildirilir."""
        if not file_path:
            file_path = filedialog.askopenfilename(
                title="Kelime dosyasını seçin",
                filetypes=[("TOML files", "*.toml")]
            )
        if not file_path:
            return False

        # Format kontrolü - sadece kelimeler.toml formatına uygun dosyaları kabul et
        if not self._is_valid_kelime_toml_format(file_path):
            messagebox.showerror(
                "Hata",
                "Seçilen dosya kelimeler.toml formatında değil.\n\n"
                "Lütfen sadece kelimeler.toml formatındaki dosyaları seçin."
            )
            return False

        self.save_recent_file(file_path)

        # Loading penceresi — yalnızca main thread'de oluştur
        loading = None
        if parent_window:
            loading = tk.Toplevel(parent_window)
            loading.title("Dosya Yükleniyor...")
            loading.geometry("300x100")
            loading.configure(bg="#f8f9fa")
            tk.Label(
                loading,
                text="Dosya yükleniyor, lütfen bekleyin...",
                font=("Arial", 11),
                bg="#f8f9fa",
            ).pack(expand=True, pady=20)
            loading.update()

        def _ui(fn):
            """Callable'ı main thread'de güvenle çalıştır."""
            if parent_window:
                parent_window.after(0, fn)
            else:
                try:
                    fn()
                except (tk.TclError, TypeError, AttributeError) as e:
                    logger.debug(f"load_in_background fn hatası: {e}")

        def _destroy_loading():
            try:
                if loading and loading.winfo_exists():
                    loading.destroy()
            except tk.TclError:
                pass

        def load_in_background():
            success = False
            error_msg = None
            new_entries = []
            try:
                self.last_file_path = file_path

                new_entries = self.parse_kelimeler_toml_native(file_path)

                if not new_entries:
                    with open(file_path, 'r', encoding='utf-8') as f:
                        content = f.read()
                    new_entries = self.parse_toml_content_universal(content)

                if not new_entries:
                    with open(file_path, 'r', encoding='utf-8') as f:
                        content = f.read()
                    new_entries = self.parse_kelimeler_toml_table(content)

                success = len(new_entries) > 0

            except (OSError, PermissionError, tomli.TOMLDecodeError, ValueError) as e:
                error_msg = str(e)
                logger.error(f"load_in_background hatası: {e}", exc_info=True)

            finally:
                # ✅ Tüm UI işlemleri main thread'e yönlendir
                _ui(_destroy_loading)

                if success:
                    _ui(lambda entries=new_entries: setattr(self, 'entries', entries))

                if error_msg:
                    _ui(lambda msg=error_msg: messagebox.showerror(
                        "Hata", f"Dosya okunurken hata: {msg}"
                    ))

                if on_complete:
                    _ui(lambda ok=success: on_complete(ok))

        threading.Thread(target=load_in_background, daemon=True).start()
        return True  # Async — gerçek sonuç on_complete callback ile gelir

    def save_recent_file(self, file_path) -> None:
        """Son kullanılan dosyayı kaydet"""
        try:
            recent_files = []
            if os.path.exists(data_path("recent_files.txt")):
                with open(data_path("recent_files.txt"), 'r', encoding='utf-8') as f:
                    recent_files = [line.strip() for line in f if line.strip()]
            if file_path in recent_files:
                recent_files.remove(file_path)
            recent_files.insert(0, file_path)
            recent_files = recent_files[:5]
            with open(data_path("recent_files.txt"), 'w', encoding='utf-8') as f:
                for path in recent_files:
                    f.write(path + '\n')
        except (OSError, PermissionError, FileNotFoundError) as e:
            logger.warning(f"Hata: {e}")

    def get_recent_files(self) -> list:
        """Son kullanılan dosyaları getir"""
        try:
            if os.path.exists(data_path("recent_files.txt")):
                with open(data_path("recent_files.txt"), 'r', encoding='utf-8') as f:
                    return [line.strip() for line in f if line.strip() and os.path.exists(line.strip())]
        except (OSError, PermissionError, FileNotFoundError) as e:
            logger.warning(f"Hata: {e}")
        return []

    def remove_recent_file(self, file_path) -> None:
        """Son kullanılan dosyalar listesinden bir dosyayı kaldırır."""
        try:
            recent_path = data_path("recent_files.txt")
            if not os.path.exists(recent_path):
                return
            with open(recent_path, 'r', encoding='utf-8') as f:
                recent_files = [line.strip() for line in f if line.strip()]
            if file_path not in recent_files:
                return
            recent_files = [p for p in recent_files if p != file_path]
            with open(recent_path, 'w', encoding='utf-8') as f:
                for path in recent_files:
                    f.write(path + '\n')
            # Kaldırılan dosya "son açılan" ise otomatik yükleme kaydını da temizle
            if getattr(self, 'last_file_path', None) == file_path:
                self.last_file_path = None
        except (OSError, PermissionError, FileNotFoundError) as e:
            logger.warning(f"Son dosya listeden kaldırılamadı: {e}")

    def parse_toml_content_universal(self, content) -> dict:
        """GÜNCELLENMİŞ: Hem Groq hem Cohere formatlarını doğru şekilde işler"""
        entries = []
        
        # Yeni format [s_xxx] algılanırsa native parser'a yönlendir
        if re.search(r'\[s_[a-f0-9]+\]', content):
            logger.warning(
                "parse_toml_content_universal: yeni [s_xxx] formatı algılandı."
                " Native parser (parse_kelimeler_toml_native) kullanın."
            )
            return []   # Çağıran taraf native parser'a yönlenmeli
        
        # Hem Groq hem Cohere formatları için bölüm ayırıcı
        sections = re.split(r'\[words\]', content)
        
        # sections[0]'dan cümleyi önceden çıkar
        header = sections[0] if sections else ''
        pre_extracted_sentence = self.extract_english_sentence_universal(header)
        
        for section_idx, section in enumerate(sections):
            if section_idx == 0:
                continue
            if len(section.strip()) < 100:
                continue
                
            # Önce section içinde ara, bulamazsan header'dan al:
            english_sentence = self.extract_english_sentence_universal(section)
            if not english_sentence:
                english_sentence = pre_extracted_sentence
            if not english_sentence:
                continue
                
            turkish_translation = self.extract_turkish_translation_enhanced(section)
            if (not turkish_translation or turkish_translation == "Çeviri bulunamadı") and pre_extracted_sentence:
                turkish_translation = self.extract_turkish_translation_enhanced(content)
            if not turkish_translation or turkish_translation == "Çeviri bulunamadı":
                turkish_translation = "Çeviri mevcut değil"
                
            # EVRENSEL kelime çiftleri ayrıştırıcı
            # Tam section'ı table_html olarak sakla (inline panel için)
            full_section_html = section
            # DÜZELTME 4: [chunks] sadece [words]'dan sonra geliyorsa kes
            words_start = re.search(r'\[words\]', section, re.IGNORECASE)
            chunk_cut = re.search(r'\[chunks\]', section, re.IGNORECASE)

            if chunk_cut:
                if words_start is None:
                    section = section[:chunk_cut.start()]
                elif chunk_cut.start() > words_start.start():
                    section = section[:chunk_cut.start()]
                else:
                    logger.warning("⚠️ [chunks] bölümü [words]'dan önce — kesim atlandı")
            word_pairs = self.extract_word_pairs_universal_enhanced(section)
            # table_html: kelime+chunk tablosunu içeren ham metin (inline panel)
            table_html = full_section_html
            
            for word_pair in word_pairs:
                # HATA 30 DÜZELTMESİ: Chunk phrase'lerini atla (boşluk içeren kelimeler)
                if ' ' in word_pair['english'] or ' ' in word_pair['turkish']:
                    continue  # Chunk phrase, WordEntry olarak ekleme
                if word_pair['english'].lower() in english_sentence.lower():
                    entry = WordEntry(
                        english=word_pair["english"],
                        english_raw=word_pair.get("english_raw", word_pair["english"]),
                        turkish=word_pair["turkish"],
                        sentence=english_sentence,
                        turkish_sentence=turkish_translation,
                        hint=word_pair.get("hint", "Context from sentence analysis"),
                        table_html=table_html  # TOML verisini sakla
                    )
                    entries.append(entry)
                    
        return self.filter_proper_nouns(entries)

    def extract_word_pairs_universal_enhanced(self, section) -> list:
        """TOML formatında kelime çiftleri çıkar - Markdown desteği kaldırıldı"""
        word_pairs = []
        
        # TOML array formatı - [[words.words]] bölümünde
        # word = "kelime", meaning = "anlam", element = "öğe"
        toml_array_pattern = r'word\s*=\s*"([^"]+)"\s*,\s*meaning\s*=\s*"([^"]+)"\s*,\s*element\s*=\s*"([^"]+)"'
        matches = re.findall(toml_array_pattern, section, re.MULTILINE)
        
        skip_words = {
            'us', 'its', 'me', 'he', 'to', 'as', 'am', 'is', 'was', 'and', 
            'the', 'a', 'an', 'of', 'in', 'on', 'at', 'for', 'we', 'this', 
            'that', 'but', 'these', 'their', 'will', 'not', 'were', 'if', 
            'can', 'are', 'you', 'going', 'my', 'they', 'his', 'i', 'it', 
            'kelime', 'word'
        }
        
        for match in matches:
            english_raw = match[0].strip()
            turkish_meaning_raw = match[1].strip()
            sentence_element = match[2].strip()
            
            # Filtreleme
            english_clean = re.sub(r'[^\w\s]', '', english_raw).strip()
            
            if (len(english_clean) < 2 or 
                english_clean.lower() in skip_words or
                english_clean.lower() in ['kelime', 'word']):
                continue
                
            # Türkçe anlamı temizle
            turkish_meaning = turkish_meaning_raw
            # Parantez içlerini ve ek açıklamaları temizle
            turkish_meaning = re.sub(r'\([^)]*\)', '', turkish_meaning)
            # Kısa virgüllü anlamlarda (≤40 karakter) anlamı olduğu gibi koru
            if ',' in turkish_meaning and len(turkish_meaning) > 40:
                turkish_meaning = turkish_meaning.split(',')[0].strip()
            
            # Fazla boşlukları temizle
            turkish_meaning = ' '.join(turkish_meaning.split())
            
            if len(turkish_meaning) < 2:
                continue
                
            cleaned_raw = english_raw.strip().strip('"\'')
            
            word_pairs.append({
                "english_raw": cleaned_raw,
                "english": cleaned_raw.lower(),
                "turkish": turkish_meaning,
                "hint": f"Cümle öğesi: {sentence_element}"
            })
            
        # Eğer tablo formatında veri bulunamazsa, alternatif yöntemler dene
        if not word_pairs:
            word_pairs = self.extract_word_pairs_alternative(section)
                
        return word_pairs

    def extract_word_pairs_alternative(self, section) -> list:
        """ALTERNATİF: Tablo formatı dışındaki kelime çiftlerini çıkar - TOML formatı için"""
        word_pairs = []
        
        # TOML formatı için alternatif pattern
        patterns = [
            # word = "kelime", meaning = "anlam" formatı
            r'word\s*=\s*"([^"]+)"\s*,\s*meaning\s*=\s*"([^"]+)"',
            # Kelime: Anlam formatı (fallback)
            r'(\b\w+\b)\s*:\s*([^\n]+)',
        ]
        
        for pattern in patterns:
            matches = re.findall(pattern, section, re.IGNORECASE | re.MULTILINE)
            for match in matches:
                english_word = match[0].strip()
                turkish_meaning = match[1].strip()
                
                # Basit filtreleme
                if (len(english_word) < 2 or 
                    english_word.lower() in ['kelime', 'word', 'the', 'a', 'an', 'and', 'or']):
                    continue
                    
                word_pairs.append({
                    "english_raw": english_word,
                    "english": english_word.lower(),
                    "turkish": turkish_meaning,
                    "hint": "Alternatif TOML format"
                })
        
        return word_pairs

    def extract_english_sentence_universal(self, section) -> str:
        """TOML formatında İngilizce cümle çıkar - Markdown desteği kaldırıldı"""
        patterns = [
            # TOML formatı - [words] bölümünde
            r'original_sentence\s*=\s*"([^"]+)"',
            r'sentence\s*=\s*"([^"]+)"',
            # [translation] bölümünde
            r'english\s*=\s*"([^"]+)"',
        ]
        
        for pattern in patterns:
            match = re.search(pattern, section, re.IGNORECASE)
            if match:
                sentence = match.group(1).strip().strip('"')
                if len(sentence) > 10:  # Anlamlı uzunluk kontrolü
                    return sentence
                
        return None

    def extract_turkish_translation_enhanced(self, section) -> str:
        """TOML formatında Türkçe çeviri çıkar - Markdown desteği kaldırıldı"""
        # TOML formatı - [translation] bölümünde
        toml_patterns = [
            r'\[translation\].*?turkish\s*=\s*"([^"]+)"',
            r'\[translation\].*?translation\s*=\s*"([^"]+)"',
        ]
        
        for pattern in toml_patterns:
            match = re.search(pattern, section, re.IGNORECASE | re.DOTALL)
            if match:
                translation = match.group(1).strip('" ')
                if len(translation) > 2:
                    return translation
        
        return "Çeviri bulunamadı"

    def is_probably_proper_noun(self, eng_raw, sentence) -> bool:
        """
        Kelimenin özel isim olup olmadığını belirler.
        spaCy NER varsa kullan — yoksa mevcut kural tabanlı sistem.
        """
        try:
            if not eng_raw:
                return False
            token = eng_raw.strip()
            token_lower = token.lower()

            # Cache kontrolü
            if token_lower in self.user_approved_nouns:
                return self.user_approved_nouns[token_lower]

            # Bilinen common words
            if token_lower in self.COMMON_WORDS:
                return False

            # spaCy NER ile özel isim tespiti
            if _spacy_helper.available and sentence:
                try:
                    entities = _spacy_helper.get_entities(sentence)
                    entity_texts = {
                        ent['text'].lower()
                        for ent in entities
                        if ent['label'] in {
                            'PERSON', 'ORG', 'GPE',    # Kişi, kurum, yer
                            'LOC', 'NORP', 'FAC',       # Konum, milliyet, tesis
                            'EVENT', 'WORK_OF_ART',     # Olay, eser
                            'LAW', 'LANGUAGE',           # Yasa, dil
                        }
                    }
                    if token_lower in entity_texts:
                        logger.debug(
                            f"spaCy NER: '{eng_raw}' özel isim olarak tespit edildi"
                        )
                        return True
                except (AttributeError, IndexError, TypeError) as e:
                    logger.debug(f"spaCy NER hatası: {e}")

            # Mevcut kural tabanlı kontroller
            if token_lower in self.DEFAULT_PROPER_NOUNS:
                return True

            if len(token) <= 2:
                return False

            if any(ch.isupper() for ch in token[1:]):
                return True

            if re.fullmatch(r'[A-ZÇĞİÖŞÜ]{2,}', token):
                return True

            if token[0].isupper() and token[1:].islower():
                return False

            return False
        except (AttributeError, TypeError, ValueError) as e:
            logger.error(f"is_probably_proper_noun hata: {e}", exc_info=True)
            return False

    def ask_user_during_study(self, word, sentence) -> bool:
        title = "Bu Kelimeyi Filtrele?"
        message = f"""Kelime: "{word}"
Cümle: "{sentence}"
Bu kelimeyi bir sonraki oturumlarda filtrelemek (çalışmaya dahil etmemek) istiyor musunuz?
Evet: Kelime kalıcı olarak filtrelenir.
Hayır: Kelime çalışmaya dahil edilmeye devam eder."""
        user_response = messagebox.askyesno(title, message)

        # Kullanıcı "Evet" dediğinde TOML'a kaydet
        if user_response:
            self.add_filtered_word_to_toml(word)

        return user_response

    def filter_proper_nouns(self, entries) -> list:
        filtered = []
        removed = []
        for i, e in enumerate(entries):
            if i % 50 == 0:
                logger.info(f"Filtreleme: {i}/{len(entries)}")
            eng_raw = e.english_raw if hasattr(e, 'english_raw') else e.english
            sentence = e.sentence if hasattr(e, 'sentence') else ''
            try:
                if self.is_probably_proper_noun(eng_raw, sentence):
                    removed.append((eng_raw, sentence))
                else:
                    filtered.append(e)
            except (AttributeError, TypeError, ValueError) as ex:
                logger.error(f"Filter hata: {ex} -- ekleniyor: {eng_raw}", exc_info=True)
                filtered.append(e)
        return filtered

    def load_common_words_from_file(self) -> None:
        """Sık kullanılan kelimeleri dosyadan yükle"""
        file_path = data_path("common_words.txt")
        if os.path.exists(file_path):
            try:
                with open(file_path, 'r', encoding='utf-8') as f:
                    words = {line.strip().lower() for line in f if line.strip() and not line.startswith('#')}
                logger.info(f"Sık kelimeler yüklendi: {len(words)} adet")
                return words
            except (OSError, PermissionError, FileNotFoundError) as e:
                logger.error(f"Sık kelimeler yüklenemedi: {e}")
        return set()


    def _is_valid_kelime_toml_format(self, file_path: str) -> bool:
        """
        Dosya kelimeler.toml formatında mı kontrol et.

        kelimeler.toml formatı:
        - [s_...] section başlığı
        - original_sentence alanı
        - [[...words]] array formatında kelimeler
        - [meta] section opsiyonel (ilk section olabilir)

        Diğer formatlar (ai_aciklamalar.toml vb.):
        - [KELIME_...] section başlığı
        - content alanı
        """
        try:
            # Mevcut _load_toml_safe metodunu kullan — fallback mantığı orada var
            data = self._load_toml_safe(file_path)
            if data is None:
                logger.warning(f"Dosya parse edilemedi: {file_path}")
                return False
            if not data:
                logger.warning(f"Dosya boş: {file_path}")
                return False
            
            # İlk section'ı kontrol et
            first_key = list(data.keys())[0]
            logger.info(f"İlk section: {first_key}")
            
            # Eğer ilk section [meta] ise, ikinci section'ı kontrol et
            if first_key == 'meta':
                if len(data) < 2:
                    logger.warning(f"Sadece [meta] section var, veri section'ı eksik: {file_path}")
                    return False
                # İkinci section'ı al
                second_key = list(data.keys())[1]
                logger.info(f"İkinci section: {second_key}")
                check_key = second_key
            else:
                check_key = first_key
            
            # kelimeler.toml formatı: [s_...] ile başlar
            if check_key.startswith('s_'):
                if 'original_sentence' in data[check_key]:
                    logger.info(f"✅ kelimeler.toml formatı doğrulandı: {file_path}")
                    return True
                else:
                    logger.warning(f"original_sentence alanı bulunamadı: {file_path}")
            elif check_key.startswith('KELIME_'):
                logger.warning(f"AI açıklama formatı (ai_aciklamalari.toml) kelimeler.toml olarak kullanılamaz: {file_path}")
            else:
                logger.warning(f"Section başlığı 's_' ile başlamıyor: {check_key}")

            return False
        except (OSError, PermissionError, tomli.TOMLDecodeError, ValueError) as e:
            logger.error(f"Dosya format kontrol hatası ({file_path}): {e}")
            return False

    # Noktalama işaretleri ve Türkçe karşılıkları
    PUNCTUATION_MEANINGS = {
        '.': 'nokta (cümle sonu)',
        ',': 'virgül (ara ifade)',
        '!': 'ünlem işareti',
        '?': 'soru işareti',
        ';': 'noktalı virgül',
        ':': 'iki nokta üst üste',
        "'": 'kesme işareti / apostrof',
        '"': 'tırnak işareti',
        '-': 'tire / kısa çizgi',
        '_': 'alt tire / alt çizgi',
        '/': 'bölü işareti / slash',
        '\\': 'ters bölü / backslash',
        '(': 'sol parantez / açma',
        ')': 'sağ parantez / kapama',
        '[': 'sol köşeli parantez',
        ']': 'sağ köşeli parantez',
        '{': 'süslü parantez açma',
        '}': 'süslü parantez kapama',
        '<': 'küçüktür işareti',
        '>': 'büyüktür işareti',
        '@': 'et işareti / kuyruklu a',
        '#': 'diyez / kare işareti',
        '$': 'dolar işareti',
        '%': 'yüzde işareti',
        '&': 've işareti / ampersand',
        '*': 'yıldız işareti',
        '+': 'artı işareti',
        '=': 'eşittir işareti',
        '|': 'dikey çizgi / pipe',
        '~': 'tilde işareti',
        '`': 'ters kesme işareti',
        '^': 'düzeltme işareti / caret',
    }

    def _is_valid_word_entry(self, word_text: str) -> bool:
        """
        Kelime tablosuna eklenebilecek geçerli bir kelime mi?

        Reddedilenler:
        - Boş string
        - Sadece rakamdan oluşan stringler
        - 1 karakter (a, I ve noktalama işaretleri hariç)
        """
        if not word_text or not word_text.strip():
            return False

        w = word_text.strip()

        # Noktalama işaretleri ARTIK kabul ediliyor - tabloda gösterilecek
        import string
        if all(c in string.punctuation for c in w):
            if w in self.PUNCTUATION_MEANINGS:
                return True  # Noktalama işaretleri geçerli
            return False  # Bilinmeyen noktalama kombinasyonları reddedilir

        # Sadece rakam
        if w.isdigit():
            return False

        # Tek karakter — "a", "I" ve bilinen noktalama işaretleri geçerli
        if len(w) == 1:
            if w.lower() in {'a', 'i'}:
                return True
            if w in self.PUNCTUATION_MEANINGS:
                return True  # Tek karakter noktalama işaretleri geçerli
            return False

        return True

    def get_punctuation_meaning(self, punct: str) -> str:
        """Noktalama işaretinin Türkçe karşılığını döndür"""
        return self.PUNCTUATION_MEANINGS.get(punct.strip(), f"noktalama işareti ({punct})")

    def _is_turkish_word(self, word_text: str) -> bool:
        """
        Kelimenin Türkçe olup olmadığını belirler.

        İngilizce kelimeler Zeyrek'te analiz bulabilir ama
        Türkçe karakteri olmayan kelimeler Türkçe sayılmaz.

        Karar sırası:
        1. Türkçe karakter varsa → True (kesin)
        2. Türkçe karakter yoksa → False (İngilizce kabul et)
        Zeyrek analizi tek başına yeterli değil — İngilizce kelimeleri
        de analiz edebildiği için karakter kontrolü öncelikli.
        """
        if not word_text:
            return False

        # Türkçe'ye özgü karakterler — varsa kesinlikle Türkçe
        TR_CHARS = set('çğışöüÇĞİŞÖÜ')
        if any(c in TR_CHARS for c in word_text):
            return True

        # Türkçe karakter yoksa İngilizce kabul et
        # (Zeyrek İngilizce kelimeleri de analiz edebilir — güvenilmez)
        return False

    def _calculate_cefr(self, word_text: str) -> str:
        """
        Kelime için CEFR seviyesi hesaplar.
        Noktalama, rakam ve geçersiz kelimeler için '?' döner.
        """
        if not self._is_valid_word_entry(word_text):
            return "?"

        # Yalnızca alfabetik karakterler için Zipf hesapla
        clean = word_text.strip()
        if not clean.replace('-', '').replace("'", '').isalpha():
            return "?"

        if not WORDFREQ_AVAILABLE:
            return "?"

        try:
            score = zipf_frequency(clean.lower(), 'en')
            if score >= 5.5: return "A1"
            elif score >= 4.5: return "A2"
            elif score >= 3.5: return "B1"
            elif score >= 2.5: return "B2"
            elif score >= 1.5: return "C1"
            elif score > 0:    return "C2"
            else:              return "?"  # Zipf 0 → kelime bulunamadı
        except (ImportError, ValueError, TypeError) as e:
            logger.debug(f"CEFR Zipf hesaplama hatası: {e}")
            return "?"

    def _load_kelimeler_toml(self, filename="kelimeler.toml"):
        """kelimeler.toml içeriğini sözlük olarak yükler (hata varsa None)."""
        try:
            filepath = data_path(filename)
            if not os.path.exists(filepath):
                return None
            try:
                import tomllib
            except ImportError:
                import tomli as tomllib
            with open(filepath, "rb") as f:
                data = tomllib.load(f)
            return data if isinstance(data, dict) else None
        except Exception as e:
            logger.warning(f"Kayıtlı cümle analizi okunamadı: {e}")
            return None

    def _saved_section_to_dict(self, key, section):
        """TOML bölümünü geçmiş/görüntüleme için sözlüğe çevirir."""
        return {
            "key": key,
            "sentence": section.get("original_sentence", ""),
            "translation": section.get("translation", ""),
            "grammar": {
                "structure": section.get("grammar_structure", ""),
                "tense": section.get("grammar_tense", ""),
                "voice": section.get("grammar_voice", ""),
            },
            "words": section.get("words", []) if isinstance(section.get("words"), list) else [],
            "timestamp": section.get("timestamp", ""),
            "provider": section.get("ai_provider", ""),
        }

    def list_saved_sentence_analyses(self, filename="kelimeler.toml") -> list:
        """Kayıtlı cümle analizlerini en yeniden eskiye sıralı listeler."""
        data = self._load_kelimeler_toml(filename)
        if not data:
            return []
        analyses = []
        for key, value in data.items():
            if not (isinstance(key, str) and key.startswith("s_")):
                continue
            sections = value if isinstance(value, list) else [value]
            for section in sections:
                if not isinstance(section, dict):
                    continue
                item = self._saved_section_to_dict(key, section)
                item["word_count"] = len(item["words"])
                analyses.append(item)
        analyses.sort(key=lambda item: item.get("timestamp") or "", reverse=True)
        return analyses

    def get_saved_sentence_analysis_by_key(self, sentence_key, filename="kelimeler.toml"):
        """Anahtarı verilen kayıtlı cümle analizini döndürür (yoksa None)."""
        data = self._load_kelimeler_toml(filename)
        if not data:
            return None
        value = data.get(sentence_key)
        sections = value if isinstance(value, list) else [value]
        for section in sections:
            if isinstance(section, dict):
                return self._saved_section_to_dict(sentence_key, section)
        return None

    def get_saved_sentence_analysis(self, sentence, filename="kelimeler.toml"):
        """kelimeler.toml içinde bu cümleye ait kayıtlı analizi döndürür (yoksa None)."""
        data = self._load_kelimeler_toml(filename)
        if not data:
            return None
        target = " ".join(str(sentence).split()).lower()
        for key, value in data.items():
            if not (isinstance(key, str) and key.startswith("s_")):
                continue
            sections = value if isinstance(value, list) else [value]
            for section in sections:
                if not isinstance(section, dict):
                    continue
                original = section.get("original_sentence", "")
                if " ".join(str(original).split()).lower() == target:
                    return self._saved_section_to_dict(key, section)
        return None

    def format_saved_analysis(self, saved) -> str:
        """Kayıtlı cümle analizini okunabilir metne çevirir."""
        if not saved:
            return ""
        lines = [f"Cümle: {saved.get('sentence', '')}"]
        if saved.get("timestamp"):
            lines.append(f"Kayıt tarihi: {saved['timestamp']}")
        lines.append("")
        translation = saved.get("translation") or ""
        if translation:
            lines += ["Türkçe Çeviri:", translation, ""]
        grammar = saved.get("grammar") or {}
        grammar_lines = []
        for key, label in (("structure", "Yapı"), ("tense", "Zaman"), ("voice", "Çatı")):
            value = grammar.get(key)
            if value:
                grammar_lines.append(f"{label}: {value}")
        if grammar_lines:
            lines += ["Dilbilgisi:"] + grammar_lines + [""]
        words = saved.get("words") or []
        if words:
            lines.append("Kelimeler:")
            for word in words:
                if not isinstance(word, dict):
                    continue
                w = word.get("word", "")
                meaning = word.get("meaning", "")
                element = word.get("element", "")
                row = f"  • {w}: {meaning}"
                if element:
                    row += f" ({element})"
                lines.append(row)
        return "\n".join(lines).strip()

    def export_saved_analysis_to_html(self, saved, file_path) -> bool:
        """Kayıtlı cümle analizini tek dosyalık HTML olarak yazar."""
        try:
            content = build_analysis_html(
                saved.get("sentence", ""),
                saved.get("translation", ""),
                saved.get("grammar") or {},
                saved.get("words") or [],
            )
            with open(file_path, "w", encoding="utf-8") as f:
                f.write(content)
            logger.info(f"🌐 Cümle analizi HTML olarak dışa aktarıldı: {file_path}")
            return True
        except (OSError, PermissionError, AttributeError, TypeError) as e:
            logger.error(f"Cümle analizi HTML dışa aktarma hatası: {e}")
            return False

    def export_saved_analysis_to_anki_csv(self, saved, file_path) -> bool:
        """Kayıtlı cümle analizindeki kelimeleri Anki CSV olarak yazar."""
        try:
            sentence = saved.get("sentence", "")
            with open(file_path, "w", newline="", encoding="utf-8") as f:
                writer = csv.writer(f, delimiter=";")
                writer.writerow(["Front", "Back", "Example"])
                for item in saved.get("words") or []:
                    if not isinstance(item, dict):
                        continue
                    word = item.get("word", "")
                    if not word:
                        continue
                    writer.writerow([word, item.get("meaning", ""), sentence])
            logger.info(f"🃏 Cümle analizi Anki CSV olarak dışa aktarıldı: {file_path}")
            return True
        except (OSError, PermissionError, AttributeError, TypeError) as e:
            logger.error(f"Cümle analizi Anki dışa aktarma hatası: {e}")
            return False

    def save_sentence_analysis_to_toml(self, sentence, analysis_result, filename="kelimeler.toml", provider="unknown") -> bool:
        """Cümle analizini TOML dosyasına atomik olarak ekler — mevcut kayıtlara dokunmaz."""
        with _sentence_analysis_lock:  # Thread-safe: prevent duplicate writes from concurrent analyses
            try:
                timestamp = time.strftime("%Y-%m-%d %H:%M:%S")
                filepath = data_path(filename)

                sentence_key = _sentence_key(sentence)

                # TOML section başlığı olarak ara — içerik çakışmasını önler
                if os.path.exists(filepath):
                    with open(filepath, encoding='utf-8') as f:
                        existing_content = f.read()
                    section_pattern = re.compile(
                        r'^\[' + re.escape(sentence_key) + r'\]\s*$',
                        re.MULTILINE
                    )
                    if section_pattern.search(existing_content):
                        logger.info(f"ℹ️ Cümle zaten kayıtlı: {sentence_key}")
                        return False

                # Analiz sonucunu parse et
                parsed_data = self._parse_analysis_to_structured(analysis_result)
                words = parsed_data.get('words', [])
                cumle_ogeleri = parsed_data.get('cumle_ogeleri', [])
                chunk = parsed_data.get('chunk', [])
                grammar = parsed_data.get('grammar', {})
                translation = parsed_data.get('translation', '')

                # TOML bloğunu elle yaz — toml.dump() kullanma (format uyumsuzluğu yaratır)
                lines = []
                lines.append(f'[{sentence_key}]')
                lines.append(f'original_sentence = {_toml_str(sentence)}')
                lines.append(f'timestamp = "{timestamp}"')
                lines.append(f'type = "sentence_analysis"')
                lines.append(f'grammar_structure = {_toml_str(grammar.get("structure", ""))}')
                lines.append(f'grammar_tense = {_toml_str(grammar.get("tense", ""))}')
                lines.append(f'grammar_voice = {_toml_str(grammar.get("voice", ""))}')
                lines.append(f'translation = {_toml_str(translation)}')
                lines.append(f'ai_provider = "{provider}"')

                for w in words:
                    if not isinstance(w, dict):
                        continue
                    word_text = w.get("word", "")

                    # Geçersiz kelime filtresi
                    if not self._is_valid_word_entry(word_text):
                        logger.debug(f"Geçersiz kelime atlandı: '{word_text}'")
                        continue

                    # spaCy ile proper noun tespiti ve otomatik filtreleme
                    if _spacy_helper.available and sentence:
                        try:
                            doc = _spacy_helper._nlp(sentence)
                            for token in doc:
                                if token.text.lower() == word_text.lower() and token.pos_ == "PROPN":
                                    logger.info(f"🔤 spaCy proper noun tespit edildi: {word_text} → otomatik filtrelendi")
                                    self.add_filtered_word_to_toml(word_text)
                                    break
                        except (AttributeError, IndexError, TypeError) as e:
                            logger.debug(f"spaCy proper noun tespit hatası: {e}")

                    # CEFR seviyesi hesapla (yeni helper fonksiyon)
                    cefr_level = self._calculate_cefr(word_text)

                    # Zeyrek dil tespiti (karakter tabanlı kontrol)
                    zeyrek_result = "true" if self._is_turkish_word(word_text) else "false"

                    # spaCy POS etiketi
                    pos_tag = "?"
                    if _spacy_helper.available and sentence:
                        pos_tag = _spacy_helper.get_pos(word_text, sentence)

                    # spaCy lemma
                    lemma = _spacy_helper.get_lemma(word_text) if _spacy_helper.available else word_text

                    # Noktalama işaretleri için anlam kontrolü
                    word_meaning = w.get("meaning", "").strip()
                    if word_text.strip() in self.PUNCTUATION_MEANINGS:
                        # Noktalama işareti ise otomatik anlam kullan
                        word_meaning = self.get_punctuation_meaning(word_text.strip())
                    elif not word_meaning or word_meaning.lower() == word_text.lower():
                        # Anlam boş veya kelimenin kendisi ise otomatik anlam dene
                        if word_text.strip() in self.PUNCTUATION_MEANINGS:
                            word_meaning = self.get_punctuation_meaning(word_text.strip())

                    lines.append(f'[[{sentence_key}.words]]')
                    lines.append(f'word = {_toml_str(word_text)}')
                    lines.append(f'lemma = {_toml_str(lemma)}')
                    lines.append(f'pos = {_toml_str(pos_tag)}')
                    lines.append(f'meaning = {_toml_str(word_meaning)}')
                    lines.append(f'element = {_toml_str(w.get("element",""))}')
                    lines.append(f'seviye = "{cefr_level}"')
                    lines.append(f'zeyrek = "{zeyrek_result}"')
                    lines.append('')

                # cumle_ogeleri kaydet (dilbilgisi yapısı)
                for ch in cumle_ogeleri:
                    lines.append(f'[[{sentence_key}.cumle_ogeleri]]')
                    lines.append(f'text = {_toml_str(ch.get("text",""))}')
                    lines.append(f'type = {_toml_str(ch.get("type",""))}')
                    lines.append(f'function = {_toml_str(ch.get("function",""))}')
                    lines.append(f'translation = {_toml_str(ch.get("translation",""))}')
                    lines.append('')

                # chunk kaydet (yeni format: anlamlı kelime grupları)
                for ch in chunk:
                    lines.append(f'[[{sentence_key}.chunk]]')
                    lines.append(f'text = {_toml_str(ch.get("text",""))}')
                    lines.append(f'meaning = {_toml_str(ch.get("meaning",""))}')
                    lines.append('')

                block = '\n'.join(lines) + '\n'

                # DÜZELTME 3: Atomik yazma: tmp → fsync → os.replace
                tmp_path = filepath + '.tmp'
                try:
                    existing_text = ""
                    if os.path.exists(filepath):
                        with open(filepath, 'r', encoding='utf-8') as f:
                            existing_text = f.read()

                    with open(tmp_path, 'w', encoding='utf-8') as f:
                        f.write(existing_text)
                        f.write('\n' + block)
                        f.flush()
                        os.fsync(f.fileno())

                    os.replace(tmp_path, filepath)
                    logger.info(f"✅ Cümle analizi atomik olarak eklendi: {sentence_key} → {filepath}")
                    return True

                except (OSError, PermissionError, IOError) as write_err:
                    if os.path.exists(tmp_path):
                        try:
                            os.unlink(tmp_path)
                        except OSError:
                            pass
                    raise write_err
            except (OSError, PermissionError, tomli.TOMLDecodeError, ValueError) as e:
                logger.error(f"❌ Cümle analizi dosyaya eklenemedi: {e}")
                import traceback
                logger.error(traceback.format_exc())
                return False

    def delete_sentence_analysis(self, sentence_key: str, filename="kelimeler.toml") -> bool:
        """Cümle analizini TOML dosyasından siler (section ve tüm alt entry'leri)"""
        try:
            filepath = data_path(filename)
            if not os.path.exists(filepath):
                logger.error(f"❌ Dosya bulunamadı: {filepath}")
                return False

            with open(filepath, 'r', encoding='utf-8') as f:
                content = f.read()

            # Section başlığını ve tüm alt bölümlerini ([[key.words]] gibi) sil.
            # Satır satır ilerle: [key], [[key]] ve [[key.alt]] başlıkları bu anahtara
            # aittir; farklı anahtarlı ilk başlıkta silme durur.
            header_re = re.compile(r'^\[\[?\s*([^\]\s.]+)')
            removed_any = False
            skipping = False
            kept_lines = []
            for line in content.splitlines(keepends=True):
                match = header_re.match(line)
                if match:
                    skipping = match.group(1) == sentence_key
                    if skipping:
                        removed_any = True
                        continue
                if not skipping:
                    kept_lines.append(line)

            if not removed_any:
                logger.warning(f"⚠️ Section bulunamadı: {sentence_key}")
                return False

            new_content = re.sub(r'\n{3,}', '\n\n', ''.join(kept_lines)).strip()

            # Atomik yazma
            tmp_path = filepath + '.tmp'
            with open(tmp_path, 'w', encoding='utf-8') as f:
                f.write(new_content)
                f.flush()
                os.fsync(f.fileno())

            os.replace(tmp_path, filepath)
            logger.info(f"✅ Cümle analizi silindi: {sentence_key}")
            return True

        except (OSError, PermissionError, tomli.TOMLDecodeError, ValueError) as e:
            logger.error(f"❌ Cümle analizi silinemedi: {e}")
            import traceback
            logger.error(traceback.format_exc())
            return False

    def add_filtered_word_to_toml(self, word: str, filename="global_filtered.toml") -> bool:
        """Filtrelenen kelimeyi global_filtered.toml dosyasına [filtered_words] section'ına ekler"""
        try:
            filepath = data_path(filename)
            timestamp = time.strftime("%Y-%m-%d %H:%M:%S")

            # Dosya yoksa oluştur
            if not os.path.exists(filepath):
                with open(filepath, 'w', encoding='utf-8') as f:
                    f.write('[filtered_words]\nfiltered_words = []\n')

            with open(filepath, 'r', encoding='utf-8') as f:
                content = f.read()

            # Kelime zaten kayıtlı mı kontrol et
            word_lower = word.lower().strip()
            filtered_pattern = re.compile(
                r'filtered_words\s*=\s*(\[.*?\])',
                re.MULTILINE | re.DOTALL
            )
            match = filtered_pattern.search(content)

            if match:
                # Mevcut listeyi al
                existing_list_str = match.group(1)
                try:
                    # TOML formatını regex ile parse et
                    word_pattern = re.compile(r'word\s*=\s*"([^"]+)"')
                    timestamp_pattern = re.compile(r'timestamp\s*=\s*"([^"]+)"')
                    
                    existing_list = []
                    word_matches = list(word_pattern.finditer(existing_list_str))
                    timestamp_matches = list(timestamp_pattern.finditer(existing_list_str))
                    
                    for i, word_match in enumerate(word_matches):
                        try:
                            word_val = word_match.group(1)
                            timestamp_val = timestamp_matches[i].group(1) if i < len(timestamp_matches) else time.strftime("%Y-%m-%d %H:%M:%S")
                            existing_list.append({'word': word_val, 'timestamp': timestamp_val})
                        except (IndexError, AttributeError) as e:
                            logger.debug(f"Filtered list parsing hatası: {e}")
                            existing_list = []

                    # Kelime zaten var mı kontrol et
                    for item in existing_list:
                        if isinstance(item, dict) and item.get('word', '').lower() == word_lower:
                            logger.info(f"ℹ️ Kelime zaten filtrelenmiş: {word}")
                            return True
                        logger.info(f"ℹ️ Kelime zaten filtrelenmiş: {word}")
                        return True
                except Exception as e:
                    logger.debug(f"Filtered list processing hatası: {e}")

                # Yeni kelimeyi ekle (sadece kelime ve timestamp, cümle kaydı yok)
                new_entry = {
                    'word': word,
                    'timestamp': timestamp
                }
                existing_list.append(new_entry)

                # Listeyi alt alta yazılacak TOML formatına çevir
                list_lines = ['filtered_words = [']
                for item in existing_list:
                    list_lines.append(f'  {{word = "{item["word"]}", timestamp = "{item["timestamp"]}"}},')
                list_lines.append(']')
                list_str = '\n'.join(list_lines)
                new_content = filtered_pattern.sub(list_str, content)
            else:
                # filtered_words array yoksa oluştur
                new_entry = {
                    'word': word,
                    'timestamp': timestamp
                }
                list_lines = ['filtered_words = [']
                list_lines.append(f'  {{word = "{new_entry["word"]}", timestamp = "{new_entry["timestamp"]}"}},')
                list_lines.append(']')
                list_str = '\n'.join(list_lines)
                new_content = content.replace('[filtered_words]', f'[filtered_words]\n{list_str}')

            # Atomik yazma
            tmp_path = filepath + '.tmp'
            with open(tmp_path, 'w', encoding='utf-8') as f:
                f.write(new_content)
                f.flush()
                os.fsync(f.fileno())

            os.replace(tmp_path, filepath)
            logger.info(f"✅ Filtrelenen kelime global_filtered.toml'a eklendi: {word}")
            return True

        except (OSError, PermissionError, tomli.TOMLDecodeError, ValueError) as e:
            logger.error(f"❌ Filtrelenen kelime global_filtered.toml'a eklenemedi: {e}")
            import traceback
            logger.error(traceback.format_exc())
            return False

    def load_filtered_words(self, filename="global_filtered.toml") -> list:
        """global_filtered.toml dosyasından filtrelenen kelimeleri okur"""
        try:
            filepath = data_path(filename)
            if not os.path.exists(filepath):
                logger.info(f"ℹ️ global_filtered.toml bulunamadı, boş filtre listesi")
                return set()

            with open(filepath, 'r', encoding='utf-8') as f:
                content = f.read()

            filtered_words = set()

            # [filtered_words] section'ını bul
            section_match = re.search(
                r'\[filtered_words\]([\s\S]*?)(?=\n\[|\Z)',
                content,
                re.DOTALL
            )

            if section_match:
                section_content = section_match.group(1)
                # filtered_words array'ini bul
                array_match = re.search(
                    r'filtered_words\s*=\s*(\[[\s\S]*?\])',
                    section_content,
                    re.DOTALL
                )
                if array_match:
                    try:
                        # TOML formatını regex ile parse et
                        toml_list_str = array_match.group(1)
                        word_pattern = re.compile(r'word\s*=\s*"([^"]+)"')
                        for match in word_pattern.finditer(toml_list_str):
                            word = match.group(1).lower().strip()
                            if word:
                                filtered_words.add(word)
                    except ValueError as e:
                        logger.error(f"❌ Filtrelenen kelimeler parse edilemedi (ValueError): {e}")
                    except TypeError as e:
                        logger.error(f"❌ Filtrelenen kelimeler parse edilemedi (TypeError): {e}")
                    except AttributeError as e:
                        logger.error(f"❌ Filtrelenen kelimeler parse edilemedi (AttributeError): {e}")

            logger.info(f"📋 {len(filtered_words)} filtrelenen kelime yüklendi (global)")
            return filtered_words

        except OSError as e:
            logger.error(f"❌ Filtrelenen kelimeler yüklenemedi (OSError): {e}")
            return set()
        except PermissionError as e:
            logger.error(f"❌ Filtrelenen kelimeler yüklenemedi (PermissionError): {e}")
            return set()
        except FileNotFoundError as e:
            logger.error(f"❌ Filtrelenen kelimeler yüklenemedi (FileNotFoundError): {e}")
            return set()

    def _parse_analysis_to_structured(self, analysis_result: str) -> dict:
        """Analiz sonucunu yapılandırılmış veriye dönüştür - modül fonksiyonlarını kullanır"""
        logger.info(f"🔍 AI yanıt uzunluğu: {len(analysis_result)} karakter")
        logger.info(f"🔍 AI yanıt (ilk 500 char):\n{analysis_result[:500]}")

        parsed = {
            'words': [],
            'cumle_ogeleri': [],
            'chunk': [],
            'grammar': {},
            'translation': '',
            'meaning': {}
        }

        try:
            # Modül fonksiyonlarını kullanarak chunk ve cümle öğelerini çıkar
            chunks = extract_chunks_from_analysis(analysis_result)
            for ch in chunks:
                parsed['chunk'].append({
                    'text': ch.get('text', ch.get('chunk', '')),
                    'meaning': ch.get('meaning', ch.get('translation', ''))
                })
            
            cumle_ogeleri = extract_sentence_elements_from_analysis(analysis_result)
            for elem in cumle_ogeleri:
                parsed['cumle_ogeleri'].append({
                    'text': elem.get('text', ''),
                    'type': elem.get('type', ''),
                    'function': elem.get('function', ''),
                    'translation': elem.get('translation', '')
                })

            # Words - TOML array formatından parse et
            # DÜZELTME 1: AI bazen alan sıralarını değiştirir — her alanı ayrı ara
            words_match = re.search(r'words\s*=\s*\[(.*?)\]', analysis_result, re.DOTALL)
            if words_match:
                words_content = words_match.group(1)
                # Her { ... } bloğunu ayrı ayrı yakala, alan sırası bağımsız
                obj_blocks = re.findall(r'\{([^}]+)\}', words_content, re.DOTALL)
                for block in obj_blocks:
                    w_m = re.search(r'word\s*=\s*"([^"]*)"', block)
                    m_m = re.search(r'meaning\s*=\s*"([^"]*)"', block)
                    e_m = re.search(r'element\s*=\s*"([^"]*)"', block)
                    if w_m and m_m and e_m:
                        parsed['words'].append({
                            'word': w_m.group(1),
                            'meaning': m_m.group(1),
                            'element': e_m.group(1)
                        })

            # Grammar
            # DÜZELTME 2: (?=\[|$) Türkçe başlıklarla ([cümle_öğeleri] gibi) çalışmıyor
            # re.DOTALL ile birlikte $ satır sonu değil dosya sonu anlamına gelir; \Z kullan
            grammar_section = re.search(r'\[grammar\](.*?)(?=\[|\Z)', analysis_result, re.DOTALL)
            if grammar_section:
                section = grammar_section.group(1)
                s = re.search(r'structure\s*=\s*"([^"]+)"', section)
                if s: parsed['grammar']['structure'] = s.group(1)
                t = re.search(r'tense\s*=\s*"([^"]+)"', section)
                if t: parsed['grammar']['tense'] = t.group(1)
                v = re.search(r'voice\s*=\s*"([^"]+)"', section)
                if v: parsed['grammar']['voice'] = v.group(1)

            # Translation
            # DÜZELTME 2 (devam): aynı \Z düzeltmesi + triple-quote desteği
            translation_section = re.search(r'\[translation\](.*?)(?=\[|\Z)', analysis_result, re.DOTALL)
            if translation_section:
                # Türkçe çeviri bazen çift tırnak yerine üçlü tırnak veya tek satır olmayabilir
                tr_text = translation_section.group(1)
                tr = re.search(r'turkish\s*=\s*"([^"]+)"', tr_text)
                if not tr:
                    # Multiline değer desteği: turkish = """..."""
                    tr = re.search(r'turkish\s*=\s*"""(.*?)"""', tr_text, re.DOTALL)
                if tr:
                    parsed['translation'] = tr.group(1).strip()

            logger.info(f"✅ Parse sonucu: {len(parsed['words'])} words, {len(parsed['chunk'])} chunks, {len(parsed['cumle_ogeleri'])} cumle_ogeleri")

        except (ValueError, TypeError, AttributeError) as e:
            logger.error(f"Parse hatası: {e}")
            import traceback
            logger.error(traceback.format_exc())

        return parsed


    def save_ai_content_auto(self, word, content, content_type="general") -> None:
        """AI içeriğini sessizce otomatik kaydet - TOML formatında (düzyazı, markdown yok)"""
        try:
            # İçerik türüne göre dosya adı belirle - tümü .toml formatında
            if content_type == "core_meaning":
                filename = data_path("zaman_gezgini_analizleri.toml")
            elif content_type == "explanation":
                filename = data_path("ai_aciklamalar.toml")
            elif content_type == "quiz":
                filename = data_path("ai_quiz_icerikleri.toml")
            elif content_type == "story":
                filename = data_path("ai_hikaye_icerikleri.toml")
            elif content_type == "plan":
                filename = data_path("ai_ogrenme_planlari.toml")
            elif content_type == "sentence_analysis":
                filename = data_path("kelimeler.toml")
            else:
                filename = data_path("ai_uretilen_icerikler.toml")
            timestamp = time.strftime("%Y-%m-%d %H:%M:%S")
            # DOSYAYI EKLEME MODUNDA AÇ - GÜVENLİ
            # Dosya boyutunu kontrol et (ilk defa mı yazılıyor) - os.path.getsize kullan
            file_size = os.path.getsize(filename) if os.path.exists(filename) else 0
            with open(filename, 'a', encoding='utf-8') as f:
                if file_size == 0:
                    # Dosya boşsa başlık ekle
                    title_map = {
                        "core_meaning": "Zaman Gezgini Analizleri",
                        "explanation": "AI Kelime Açıklamaları", 
                        "quiz": "AI Quiz İçerikleri",
                        "story": "AI Hikaye İçerikleri",
                        "plan": "AI Öğrenme Planları",
                        "sentence_analysis": "AI Cümle Analizleri"
                    }
                    title = title_map.get(content_type, "AI Üretilmiş İçerikler")
                    f.write(f"# {title}\n")
                    f.write(f"# Format: TOML (duzyazi, markdown yok)\n")
                    f.write(f"#\n")
                # TOML formatında düz metin olarak ekle
                safe_word = re.sub(r'[^A-Za-z0-9_]', '_', word.upper())
                section_key = f"{safe_word}_{int(time.time())}"
                f.write(f'[{section_key}]\n')
                f.write(f'timestamp = "{timestamp}"\n')
                # HATA-O14: str() kaldır - json.dumps zaten string'i doğru işler
                safe_content = json.dumps(content, ensure_ascii=False)
                f.write(f'content = {safe_content}\n\n')
            logger.info(f"✅ AI içeriği otomatik kaydedildi: {filename} - Tür: {content_type}")
            return True
        except (OSError, PermissionError, TypeError) as e:
            logger.error(f"AI içeriği kaydedilemedi: {e}")
            return False


    def _is_header_or_separator_row(self, english: str, turkish: str, sentence: str) -> bool:
        """Header ve separator satırlarını tespit eder"""
        
        # Boş alan kontrolü
        if not english or not turkish:
            return True
        
        english_lower = english.lower().strip()
        
        # Skip exact header matches (single words)
        if english_lower in ['word', 'turkish', 'example', 'english', 'translation']:
            return True
        
        # Skip phrase header matches (multi-word)
        if any(header in english_lower for header in ['turkish translation', 'example sentence', 'word turkish']):
            return True
        
        # Skip markdown headers
        if english_lower.startswith('#'):
            return True
        
        # Skip separator rows (lines with multiple dashes)
        if english_lower.count('-') >= 3 and english_lower.replace('-', '').replace(' ', '') == '':
            return True
        
        # Skip very short words (likely headers)
        if len(english.strip()) == 1:
            return True
        
        # Geçerli veri
        return False

    def parse_kelimeler_toml_native(self, filepath: str) -> List[WordEntry]:
        """kelimeler.toml için native TOML okuyucu - toml.dump() formatı (array of tables)"""
        entries = []
        try:
            try:
                import tomllib
            except ImportError:
                import tomli as tomllib
            logger.info(f"📂 TOML okunuyor: {filepath}")
            with open(filepath, 'rb') as f:
                data = tomllib.load(f)
            logger.info(f"📊 TOML anahtar sayısı: {len(data)}")

            # Filtrelenen kelimeleri yükle (global_filtered.toml'dan)
            filtered_words = self.load_filtered_words()
            logger.info(f"🚫 {len(filtered_words)} filtrelenen kelime: {filtered_words}")

            # Format: Hash key ile cümle analizleri
            for key, value in data.items():
                logger.debug(f"  İşleniyor: {key} (tip: {type(value)})")
                if not isinstance(value, dict):
                    logger.debug(f"    Atlandı: dict değil")
                    continue

                is_analysis = value.get('type') == 'sentence_analysis' or 'original_sentence' in value
                logger.debug(f"    Analiz kaydı mı: {is_analysis}")

                if is_analysis:
                    sentence = value.get('original_sentence', '')
                    words = value.get('words', [])
                    logger.info(f"  📝 [{key}]: {len(words)} words, sentence={sentence[:50]}...")

                    # Cümle Türkçe çevirisini al
                    turkish_sentence = value.get('translation', '')

                    if isinstance(words, list) and words:
                        for w in words:
                            if isinstance(w, dict):
                                word_text = w.get('word', '').strip()
                                meaning = w.get('meaning', '').strip()
                                seviye = w.get('seviye', '')

                                # Filtrelenen kelime kontrolü
                                if word_text.lower() in filtered_words:
                                    logger.debug(f"[{key}] Filtrelenen kelime atlandı: '{word_text}'")
                                    continue

                                if not self._is_valid_word_entry(word_text):
                                    logger.debug(f"[{key}] Geçersiz kelime atlandı: '{word_text}'")
                                    continue

                                # Anlam kontrolü - noktalama işaretleri için otomatik anlam kullan
                                meaning_stripped = meaning.strip()
                                if not meaning_stripped:
                                    # Anlam boşsa, noktalama için otomatik anlam dene
                                    if word_text in self.PUNCTUATION_MEANINGS:
                                        meaning = self.get_punctuation_meaning(word_text)
                                    else:
                                        logger.debug(f"[{key}] '{word_text}' boş anlam atlandı: '{meaning}'")
                                        meaning = ""
                                elif meaning_stripped.isdigit():
                                    # Sadece rakam anlam
                                    logger.debug(f"[{key}] '{word_text}' rakam-only anlam atlandı: '{meaning}'")
                                    meaning = ""

                                valid_levels = {'A1', 'A2', 'B1', 'B2', 'C1', 'C2'}
                                cefr = seviye.strip().upper() if seviye.strip().upper() in valid_levels else None

                                # zeyrek alanı artık güvenilir değil (tümü true geldi)
                                # Karakter tabanlı yeniden hesapla
                                TR_CHARS = set('çğışöüÇĞİŞÖÜ')
                                zeyrek_bool = any(c in TR_CHARS for c in word_text)

                                entry = WordEntry(
                                    english=word_text,
                                    turkish=meaning,
                                    sentence=sentence,
                                    english_raw=word_text,
                                    turkish_sentence=turkish_sentence,
                                    cefr_level=cefr,
                                    zeyrek_is_turkish=zeyrek_bool
                                )
                                entry.toml_data = value
                                entries.append(entry)
                                logger.debug(f"    Kelime eklendi: {word_text} (seviye={cefr}, zeyrek={zeyrek_bool})")

            logger.info(f"✅ TOML'dan {len(entries)} kelime yüklendi")
        except (OSError, PermissionError, tomli.TOMLDecodeError, ValueError) as e:
            logger.error(f"❌ TOML okuma hatası: {e}")
            import traceback
            logger.error(traceback.format_exc())
        return entries

    def parse_kelimeler_toml_table(self, content: str) -> List[WordEntry]:
        """kelimeler.toml tablo formatını parse eder"""
        entries = []
        # HATA-G: TOML inline table - 3 grup yakala
        toml_pat = r'word\s*=\s*"([^"]+)"\s*,\s*meaning\s*=\s*"([^"]+)"\s*,\s*element\s*=\s*"([^"]+)"'
        for w,m,e in re.findall(toml_pat, content, re.M):
            entries.append(WordEntry(english=w,turkish=m,sentence="",english_raw=w))
        if entries: return entries
        try:
            # GÜNCELLENMİŞ PATTERN'LER - 123 kelime buluyor
            table_patterns = [
                # ETKİL PATTERN: Working parser'dan gelen
                r'\|\s*[*]*([^*|\n]+?)[*]*\s*\|\s*([^|]+?)\s*\|\s*([^|]+)\s*\|',
                # İKİNCİ ETKİL PATTERN
                r'\|?\s*([^*|\n]+?)\s*\|\s*([^|]+?)\s*\|\s*([^|]+)\s*\|',
                # ÜÇÜNCÜ ETKİL PATTERN
                r'([A-Za-z][A-Za-z\s\-]*?)\s*\|\s*([^|]+?)\s*\|\s*([^|\n]+)',
                # Fallback patterns
                r'\|\s*([^|]+)\s*\|\s*([^|]+)\s*\|\s*([^|]+)\s*',
                r'\|([^|]+)\|([^|]+)\|([^|]+)'
            ]
            
            for pattern in table_patterns:
                matches = re.findall(pattern, content, re.MULTILINE | re.IGNORECASE)
                logger.info(f"Pattern {pattern[:50]}... → {len(matches)} eşleşme")
                
                for match in matches:
                    try:
                        english_word = match[0].strip()
                        turkish_meaning = match[1].strip()
                        sentence_element = match[2].strip()
                        
                        # Validation - empty or header rows
                        if not english_word or not turkish_meaning or not sentence_element:
                            continue
                        
                        # Header ve separator filtreleme
                        if self._is_header_or_separator_row(english_word, turkish_meaning, sentence_element):
                            continue
                        
                        # HTML temizleme
                        english_word = re.sub(r'<[^>]+>', '', english_word)
                        turkish_meaning = re.sub(r'<[^>]+>', '', turkish_meaning)
                        sentence_element = re.sub(r'<[^>]+>', '', sentence_element)

                        if not self._is_valid_word_entry(english_word):
                            continue
                        
                        entry = WordEntry(
                            english=english_word,
                            turkish=turkish_meaning,
                            sentence=sentence_element,
                            english_raw=english_word
                        )
                        entries.append(entry)
                        
                    except (ValueError, TypeError, AttributeError) as e:
                        logger.error(f"Parse hatası: {e}")
                        continue

                if entries:
                    break
            
            logger.info(f"🎯 TOPLAM: {len(entries)} kelime parse edildi (kelimeler.toml)")
            return entries

        except (OSError, PermissionError, tomli.TOMLDecodeError, ValueError) as e:
            logger.error(f"Kelimeler.toml parse hatası: {e}", exc_info=True)
            return []


    def _load_toml_safe(self, filepath: str) -> Optional[dict]:
        """TOML dosyasını yükler — tomllib (stdlib) → toml (3. parti) sırası.

        Neden ayrı metot:
          tomllib  → 'rb' modu, Python 3.11+ stdlib
          toml     → 'r'  modu, pip install toml
        İkisi aynı kod dalında karıştırılırsa TypeError yakalamak gerekir;
        bu metot her iki durumu temiz şekilde ayırır.
        """
        # 1. Python 3.11+ stdlib tomllib
        try:
            import tomllib
            with open(filepath, 'rb') as f:
                return tomllib.load(f)
        except ModuleNotFoundError:
            pass          # Python < 3.11, bir sonraki yönteme geç
        except tomllib.TOMLDecodeError as e:
            logger.error(f"tomllib parse hatası ({filepath}): {e}")
            self._repair_toml_file(filepath)
            return None
        except OSError as e:
            logger.error(f"tomllib dosya okuma hatası ({filepath}): {e}")
            return None
        except (tomli.TOMLDecodeError, ValueError) as e:
            logger.error(f"tomllib parse hatası ({filepath}): {e}", exc_info=True)
            self._repair_toml_file(filepath)
            return None

        # 2. Üçüncü parti toml paketi (pip install toml)
        try:
            import toml
            with open(filepath, 'r', encoding='utf-8') as f:
                return toml.load(f)
        except ImportError:
            logger.error(
                "❌ TOML kütüphanesi bulunamadı.\n"
                "   Python 3.11+: tomllib otomatik gelir.\n"
                "   Eski Python : pip install toml"
            )
        except OSError as e:
            logger.error(f"toml dosya okuma hatası ({filepath}): {e}")
            return None
        except (tomli.TOMLDecodeError, ValueError) as e:
            logger.error(f"toml parse hatası ({filepath}): {e}")
            self._repair_toml_file(filepath)

        return None

    def _reconstruct_analysis_text(self, entry: dict) -> str:
        """Kaydedilmiş TOML entry sözlüğünden AI formatına benzer düz metin oluşturur.

        Bu metin EnhancedTableViewer tarafından parse edilir;
        mevcut parser'larla uyumlu TOML çıktısı üretir.
        """
        lines: list[str] = []

        # HATA-O10: Tek tanım ve \ kaçışı
        def _q(s: object) -> str:
            return str(s).replace('\\', '\\\\').replace('"', '\\"').replace('\n', '\\n')

        sentence = entry.get('original_sentence', '')
        if sentence:
            lines.append(f'original_sentence = "{sentence}"')
            lines.append('')

        # [words] bölümü
        lines.append('[words]')
        for w in entry.get('words', []):
            if not isinstance(w, dict):
                continue
            word    = w.get('word',    '').replace('"', '\\"')
            meaning = w.get('meaning', '').replace('"', '\\"')
            element = w.get('element', '').replace('"', '\\"')
            lines.append(
                f'  {{ word = "{word}", meaning = "{meaning}",'
                f' element = "{element}" }}'
            )
        lines.append('')

        # [grammar] bölümü
        lines.append('[grammar]')
        lines.append(f'structure = "{entry.get("grammar_structure", "")}"')
        lines.append(f'tense     = "{entry.get("grammar_tense",     "")}"')
        lines.append(f'voice     = "{entry.get("grammar_voice",     "")}"')
        lines.append('')

        # [translation] bölümü
        # entry.get('translation') bir string veya dict olabilir
        tr = entry.get('translation', '')
        if isinstance(tr, dict):
            tr = tr.get('turkish', '')
        lines.append('[translation]')
        lines.append(f'turkish = "{_q(tr)}"')
        lines.append('')

        # [cümle_öğeleri] bölümü
        lines.append('[cümle_öğeleri]')
        lines.append('cümle_öğeleri = [')
        for co in entry.get('cumle_ogeleri', []):
            # DÜZELTME 3: lines.append() tek argüman alır; çok satırlı string birleştir
            lines.append(
                f'  {{ text = "{_q(co.get("text",""))}",'
                f' type = "{_q(co.get("type",""))}",'
                f' function = "{_q(co.get("function",""))}",'
                f' translation = "{_q(co.get("translation",""))}" }},'
            )
        lines.append(']')
        lines.append('')

        # [chunks] bölümü
        lines.append('[chunks]')
        for ch in entry.get('chunk', []):
            lines.append(
                f'  {{ text = "{_q(ch.get("text", ch.get("chunk", "")))}", meaning = "{_q(ch.get("meaning",""))}" }},'
            )

        return '\n'.join(lines)

    def _repair_toml_file(self, filepath: str):
        """Bozuk TOML dosyasını yedekle ve yenisini oluştur"""
        try:
            import shutil
            timestamp = time.strftime("%Y%m%d_%H%M%S")
            backup_path = filepath + f".bozuk_{timestamp}"
            shutil.copy2(filepath, backup_path)
            logger.info(f"Bozuk dosya yedeklendi: {backup_path}")
            
            # Boş geçerli TOML oluştur
            with open(filepath, 'w', encoding='utf-8') as f:
                f.write("# Kelime Öğrenme - Cümle Analizleri\n")
                f.write("# Format: TOML\n")
                f.write(f"# Yeniden oluşturuldu: {timestamp}\n")
            
            logger.info(f"✅ kelimeler.toml sıfırlandı")

        except (OSError, PermissionError) as e:
            logger.error(f"TOML onarım hatası: {e}")

    def load_file_automatically(self) -> bool:
        """Kelime dosyasını otomatik yükler"""
        common_files = ["kelimeler.toml"]
        for filename in common_files:
            filepath = data_path(filename)
            if os.path.exists(filepath):
                logger.info(f"📁 Otomatik dosya yükleme: {filepath}")
                self.entries = self.parse_kelimeler_toml_native(filepath)
                if not self.entries:
                    with open(filepath, 'r', encoding='utf-8') as f:
                        content = f.read()
                    self.entries = self.parse_toml_content_universal(content)
                logger.info(f"✅ {len(self.entries)} kelime yüklendi")
                # Recent files listesine ekle
                self.save_recent_file(filepath)
                return len(self.entries) > 0
        return False
