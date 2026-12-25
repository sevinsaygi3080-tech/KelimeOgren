"""Kelime Öğren - yedekleme ve geri yükleme yöneticisi."""

import json
import os
import re
import time

from .common import USER_DIR, logger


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

    def get_backup_info(self, backup: str) -> dict:
        """Yedek hakkında kısa bilgi döndürür (ad, tarih, dosya sayısı, boyut)."""
        import zipfile

        name = os.path.basename(backup)
        path = backup if os.path.exists(backup) else os.path.join(self.backup_dir, name)
        info = {
            "name": name,
            "path": path,
            "size_bytes": 0,
            "file_count": None,
            "backup_time": "",
            "last_file": "",
            "is_legacy": name.lower().endswith(".toml"),
        }
        try:
            info["size_bytes"] = os.path.getsize(path)
        except OSError:
            return info

        if info["is_legacy"]:
            return info

        try:
            with zipfile.ZipFile(path, "r") as zf:
                try:
                    meta = json.loads(zf.read(self.META_NAME))
                except (KeyError, ValueError, TypeError):
                    meta = {}
                info["file_count"] = meta.get("file_count")
                info["backup_time"] = str(meta.get("backup_time", ""))
                info["last_file"] = str(meta.get("last_file", ""))
                if info["file_count"] is None:
                    info["file_count"] = sum(1 for i in zf.infolist() if not i.is_dir() and i.filename != self.META_NAME)
        except (OSError, zipfile.BadZipFile):
            pass
        return info

    def _safe_rel(self, name: str):
        """Zip içi yolu güvenli biçimde doğrular; geçersizse None döner."""
        norm = name.replace('\\', '/')
        if not norm or norm.startswith('/') or ':' in norm.split('/')[0]:
            return None
        parts = [p for p in norm.split('/') if p]
        if not parts or any(p in ('..', '.') for p in parts):
            return None
        return '/'.join(parts)

    def verify_backup(self, backup: str) -> bool:
        """Yedek zip dosyasının bozuk olmadığını kontrol eder."""
        import zipfile

        name = os.path.basename(backup)
        path = backup if os.path.exists(backup) else os.path.join(self.backup_dir, name)
        if not os.path.isfile(path):
            raise FileNotFoundError(f"Yedek bulunamadı: {name}")
        if not path.lower().endswith('.zip'):
            raise ValueError("Eski özet yedekleri (.toml) kelime verisi içermez; geri yüklenemez.")
        try:
            with zipfile.ZipFile(path, 'r') as zf:
                return zf.testzip() is None
        except (OSError, zipfile.BadZipFile, EOFError):
            return False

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
        if not self.verify_backup(backup):
            raise ValueError(f"Yedek bozuk veya okunamıyor: {name}")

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
