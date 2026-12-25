"""Kelime Öğren - veri klasörü yolları ve TOML yardımcıları."""

import hashlib
import json
import os
import sys
import threading

# Thread-safe lock for sentence analysis TOML writes
_sentence_analysis_lock = threading.Lock()

# --- DATA KLASÖRÜ YAPILANDIRMASI ---
# AppImage'den çalışırken KELIMEOGREN_DATA_DIR kullan, yoksa script dizini
if os.environ.get("KELIMEOGREN_DATA_DIR"):
    DATA_DIR = os.environ.get("KELIMEOGREN_DATA_DIR")
    USER_DIR = DATA_DIR  # AppImage'de user data doğrudan burada
else:
    # Normal çalıştırma - script dizininde data klasörü.
    # Kod src/ altından çalıştırılıyorsa proje kökündeki data klasörünü kullan.
    SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
    PROJECT_DIR = os.path.dirname(SCRIPT_DIR) if os.path.basename(SCRIPT_DIR) == "src" else SCRIPT_DIR
    DATA_DIR = os.path.join(PROJECT_DIR, "data")
    USER_DIR = os.path.join(DATA_DIR, "user")


def _ensure_dir(path: str, label: str) -> None:
    """Klasörü oluştur; izin ya da disk hatasında anlaşılır mesaj verip çık."""
    if os.path.exists(path):
        return
    try:
        os.makedirs(path)
    except OSError as e:
        # NOT: logger bu noktada henüz kurulmadığı için print kullanılıyor
        print(f"[HATA] {label} klasörü oluşturulamadı: {path}\n{e}", file=sys.stderr)
        sys.exit(1)
    print(f"📁 {label} klasörü oluşturuldu: {path}")


# Data, User ve alt klasörleri (logs, backups) güvenli şekilde oluştur
_ensure_dir(DATA_DIR, "Data")
_ensure_dir(USER_DIR, "User")
for _subdir in ["logs", "backups"]:
    _ensure_dir(os.path.join(USER_DIR, _subdir), _subdir.capitalize())


def _toml_str(value) -> str:
    """String değeri TOML için güvenli şekilde tırnak içine al.

    json.dumps kullanarak TOML basic string spec ile tam uyumlu kaçış üretir.
    Triple-quote, ters eğik çizgi ve kontrol karakterlerini güvenli şekilde kaçışlar.
    """
    if value is None:
        return '""'  # HATA-K3: None için boş string döndür
    return json.dumps(str(value), ensure_ascii=False)


def data_path(filename) -> str:
    """User dizinindeki bir dosyanın tam yolunu döndürür"""
    user_dir_real = os.path.realpath(USER_DIR)
    # HATA-K4: Mutlak yol güvenlik kontrolü
    if os.path.isabs(filename):
        full = os.path.realpath(filename)
        if not full.startswith(user_dir_real + os.sep) and full != user_dir_real:
            raise ValueError(f"Güvenli olmayan mutlak yol: {filename}")
        return full
    full = os.path.realpath(os.path.join(USER_DIR, filename))
    if not full.startswith(user_dir_real + os.sep) and full != user_dir_real:
        raise ValueError(f"Güvenli olmayan dosya yolu: {filename}")
    return full


def _sentence_key(sentence: str) -> str:
    """Cümle analizi için TOML bölüm anahtarı üretir (kaydetme ve silmede aynı)."""
    return "s_" + hashlib.blake2b(
        sentence.strip().encode("utf-8"), digest_size=6
    ).hexdigest()
