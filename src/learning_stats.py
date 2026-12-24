"""Kelime Öğren - öğrenme istatistikleri."""

import datetime
import hashlib
import os
import time
from typing import Optional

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

from .common import data_path, logger

_STATS_RESERVED_KEYS = frozenset({'_streak', '_last_study_date', 'session_words'})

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

