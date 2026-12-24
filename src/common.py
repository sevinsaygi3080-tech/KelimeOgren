"""Kelime Öğren - ortak sabitler ve yardımcı fonksiyonlar."""

import hashlib
import html
import json
import logging
import os
import sys
import threading
import tkinter as tk
from typing import Any, Tuple

# Thread-safe lock for sentence analysis TOML writes
_sentence_analysis_lock = threading.Lock()

# ZEYREK entegrasyonu (Zemberek Python portu) - Morfolojik analiz için (opsiyonel)
try:
    import zeyrek
    ZEYREK_AVAILABLE = True
except ImportError:
    ZEYREK_AVAILABLE = False

# Zeyrek singleton (YN-01: merkezi tek örnek)
__zeyrek_analyzer = None
_zeyrek_lock = threading.Lock()

def _get_zeyrek_analyzer() -> Any:
    """Global Zeyrek analyzer singleton (lazy init, thread-safe)."""
    global __zeyrek_analyzer
    if __zeyrek_analyzer is None and ZEYREK_AVAILABLE:
        with _zeyrek_lock:
            if __zeyrek_analyzer is None and ZEYREK_AVAILABLE:
                try:
                    __zeyrek_analyzer = zeyrek.MorphAnalyzer()
                    logger.info("✅ Zeyrek analyzer singleton başlatıldı")
                except (ImportError, AttributeError, RuntimeError) as e:
                    logger.warning(f"⚠️ Zeyrek başlatılamadı: {e}")
    return __zeyrek_analyzer

def _zeyrek_analyze_word(word: str) -> list:
    """Kelimeyi Zeyrek ile analiz et. Sonuç yoksa boş liste döner."""
    analyzer = _get_zeyrek_analyzer()
    if not analyzer:
        return []
    try:
        return analyzer.analyze(word) or []
    except (AttributeError, TypeError, RuntimeError) as e:
        logger.debug(f"Zeyrek analiz hatası ({word}): {e}")
        return []

# --- DATA KLASÖRÜ YAPILANDIRMASI ---
# AppImage'den çalışırken KELIMEOGREN_DATA_DIR kullan, yoksa script dizini
if os.environ.get("KELIMEOGREN_DATA_DIR"):
    DATA_DIR = os.environ.get("KELIMEOGREN_DATA_DIR")
    USER_DIR = DATA_DIR  # AppImage'de user data doğrudan burada
elif "pytest" in sys.modules or "unittest" in sys.modules:
    # Test çalıştırmasında proje verisini değiştirmemek için geçici dizin kullan.
    import tempfile

    DATA_DIR = tempfile.mkdtemp(prefix="kelimeogren-test-data-")
    USER_DIR = DATA_DIR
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

def build_analysis_html(sentence, translation="", grammar=None, words=None) -> str:
    """Cümle analizini tek dosyalık, tarayıcıda açılabilir HTML'e çevirir."""
    escape = html.escape

    grammar_labels = {
        "structure": "Yapı", "yapı": "Yapı", "yapi": "Yapı",
        "tense": "Zaman", "zaman": "Zaman",
        "voice": "Çatı", "çatı": "Çatı", "cati": "Çatı",
    }
    grammar_rows = ""
    if isinstance(grammar, dict):
        for key, value in grammar.items():
            if not value:
                continue
            label = grammar_labels.get(str(key).lower(), str(key))
            grammar_rows += (
                f"<tr><th scope=\"row\">{escape(label)}</th><td>{escape(str(value))}</td></tr>\n"
            )

    word_rows = ""
    for item in words or []:
        if isinstance(item, dict):
            word = item.get("word", "")
            meaning = item.get("meaning", "")
            element = item.get("element", "")
        elif isinstance(item, (list, tuple)) and len(item) >= 2:
            word, meaning = item[0], item[1]
            element = item[2] if len(item) > 2 else ""
        else:
            continue
        if not word:
            continue
        word_rows += (
            "<tr>"
            f"<td>{escape(str(word))}</td>"
            f"<td>{escape(str(meaning))}</td>"
            f"<td>{escape(str(element))}</td>"
            "</tr>\n"
        )

    sentence_html = escape(str(sentence or ""))
    translation_html = escape(str(translation or ""))
    parts = [
        "<!DOCTYPE html>",
        '<html lang="tr">',
        "<head>",
        '<meta charset="utf-8">',
        f"<title>Cümle Analizi: {sentence_html[:60]}</title>",
        "<style>",
        "body{font-family:Arial,Helvetica,sans-serif;background:#f5f7fa;color:#2c3e50;margin:0;padding:24px;}",
        ".card{max-width:900px;margin:0 auto 16px auto;background:#fff;border-radius:8px;padding:20px 24px;box-shadow:0 1px 4px rgba(0,0,0,.08);}",
        "h1{font-size:20px;margin:0 0 12px 0;}h2{font-size:16px;margin:0 0 10px 0;color:#34495e;}",
        ".sentence{font-size:17px;font-weight:bold;margin:0;}",
        ".translation{font-size:15px;color:#1e8449;margin:0;}",
        "table{border-collapse:collapse;width:100%;}th,td{border:1px solid #dfe6e9;padding:8px 10px;text-align:left;vertical-align:top;}",
        "th{background:#f4f6f7;}",
        ".footer{max-width:900px;margin:0 auto;color:#95a5a6;font-size:12px;text-align:center;}",
        "</style>",
        "</head>",
        "<body>",
        '<div class="card">',
        "<h1>📖 Cümle Analizi</h1>",
        f'<p class="sentence">{sentence_html}</p>',
        "</div>",
    ]
    if translation_html:
        parts += [
            '<div class="card">',
            "<h2>Türkçe Çeviri</h2>",
            f'<p class="translation">{translation_html}</p>',
            "</div>",
        ]
    if grammar_rows:
        parts += [
            '<div class="card">',
            "<h2>Dilbilgisi</h2>",
            "<table>",
            grammar_rows,
            "</table>",
            "</div>",
        ]
    if word_rows:
        parts += [
            '<div class="card">',
            "<h2>Kelimeler</h2>",
            "<table>",
            "<thead><tr><th>Kelime</th><th>Bağlamdaki Anlamı</th><th>Cümle Öğesi</th></tr></thead>",
            "<tbody>",
            word_rows,
            "</tbody>",
            "</table>",
            "</div>",
        ]
    parts += ['<p class="footer">Kelime Öğren ile oluşturuldu.</p>', "</body>", "</html>", ""]
    return "\n".join(parts)


def _sentence_key(sentence: str) -> str:
    """Cümle analizi için TOML bölüm anahtarı üretir (kaydetme ve silmede aynı)."""
    return "s_" + hashlib.blake2b(
        sentence.strip().encode("utf-8"), digest_size=6
    ).hexdigest()


# --- GÜNLÜKLEME YAPILANDIRMASI ---
def setup_logger(name: str = "KelimeOgren", log_file: str = None, level=logging.INFO) -> logging.Logger:
    """Uygulama için merkezi logger'ı ayarlar."""
    log_file = log_file or data_path("logs/app.log")
    formatter = logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s')
    log_dir = os.path.dirname(log_file)
    if not os.path.exists(log_dir):
        os.makedirs(log_dir)
    
    logger = logging.getLogger(name)
    logger.setLevel(level)
    
    # Handler birikimini önle - zaten varsa temizle ve yeniden ekle
    if logger.handlers:
        logger.handlers.clear()
    
    file_handler = logging.FileHandler(log_file, encoding='utf-8')
    file_handler.setFormatter(formatter)
    console_handler = logging.StreamHandler()
    console_handler.setFormatter(formatter)
    
    logger.addHandler(file_handler)
    logger.addHandler(console_handler)
    
    # Log dosyasının yazılabilir olduğunu test et
    try:
        logger.info("Logger başlatıldı - log dosyası test")
    except (OSError, PermissionError, IOError) as e:
        logger.warning(f"⚠️ Log dosyası yazılamıyor: {e}")

    return logger

# Global logger oluştur - setup_logger'dan sonra tanımlanmalı!
logger = setup_logger()

# ═══════════════════════════════════════════════════════════════════════════
# MODÜL SEVİYESİ — Tüm sınıflardan önce tanımlanmalı
# ═══════════════════════════════════════════════════════════════════════════

def _zeyrek_get_lemma(word: str, analyzer) -> str:
    """
    Zeyrek versiyonundan bağımsız güvenli lemma erişimi.

    Zeyrek Parse namedtuple:
        Parse = namedtuple('Parse', ['word', 'lemma', 'pos', 'morphemes', 'formatted'])

    Güvenlik katmanları:
    1. analyze() boş liste döndürürse (tanınmayan kelime) → ""
    2. results[0] IndexError → ""
    3. lemma boş string → ""
    4. Beklenmedik exception → ""

    Returns:
        Lemma string (boş olabilir) veya ""
    """
    if not analyzer or not word:
        return ""
    try:
        results = analyzer.analyze(word)
        if not results:
            return ""
        parse_list = results[0]
        if not parse_list:
            return ""
        parse = parse_list[0]
        lemma = getattr(parse, 'lemma', None)
        if not lemma or not str(lemma).strip():
            return ""
        return str(lemma).strip()
    except IndexError:
        logger.debug(f"_zeyrek_get_lemma IndexError: '{word}'")
        return ""
    except (AttributeError, TypeError) as e:
        logger.debug(f"_zeyrek_get_lemma hatası '{word}': {e}")
        return ""


def _has_tr_suffix(word: str, zeyrek_analyzer=None) -> bool:
    """
    Zeyrek'in gerçek List[List[Result]] yapısına göre
    kelimenin Türkçe ek aldığını kontrol eder.

    Args:
        word: Kontrol edilecek kelime
        zeyrek_analyzer: (opsiyonel) eski uyumluluk için, artık kullanılmıyor
                          Merkezi singleton (_get_zeyrek_analyzer) kullanılır

    Returns:
        True  → Türkçe ek/kök tespit edildi
        False → tespit edilemedi
    """
    analyzer = _get_zeyrek_analyzer()
    if not analyzer:
        return False

    TR_CHARS = frozenset('çğıöşüÇĞİÖŞÜ')

    # 0. Kelimenin kendisi Türkçe karakter içermiyorsa → İngilizce kabul et
    if not any(c in TR_CHARS for c in word):
        return False

    # 1. Lemma Türkçe karakter içeriyorsa → Türkçe kök (merkezi helper kullan)
    lemma = _zeyrek_get_lemma(word, analyzer)
    if lemma and any(c in TR_CHARS for c in lemma):
        return True

    # 2. morphemes listesindeki Türkçe gramer etiketleri
    try:
        results = analyzer.analyze(word)
        if not results:
            return False

        first_list = results[0]
        if not first_list:
            return False
        first = first_list[0]
        TR_TAGS = frozenset({
            'Verb', 'Noun', 'Adj', 'Adv', 'Pron', 'Conj', 'Det', 'Postp',
            'Prog1', 'Prog2', 'Aor', 'Past', 'Narr', 'Cond', 'Imp',
            'P1sg', 'P2sg', 'P3sg', 'Dat', 'Loc', 'Abl', 'Gen', 'Ins',
        })
        if hasattr(first, 'morphemes') and first.morphemes:
            if set(first.morphemes) & TR_TAGS:
                return True
    except (AttributeError, TypeError, IndexError) as e:
        logger.debug(f"_has_tr_suffix hatası ({word}): {e}")

    return False


def _looks_like_english(
    text: str,
    zeyrek_analyzer=None,
    original_sentence: str = "",
) -> bool:
    """
    Metnin İngilizce olup olmadığını dört katmanlı kontrol ile belirler.
    TableViewer.looks_like_english mantığının bağımsız, merkezi versiyonu.

    Katman 1 — Türkçe özel karakter (kesin)
    Katman 2 — Zeyrek morfoloji (List[List[Result]] yapısına göre)
    Katman 3 — Orijinal cümle kelime örtüşmesi
    Katman 4 — Türkçe işlevsel kelime listesi (fallback)

    Returns:
        True  → İngilizce  (chunk.text için beklenen)
        False → Türkçe     (chunk.meaning için beklenen)
    """
    if not text or not text.strip():
        return False

    TR_CHARS = frozenset('çğıöşüÇĞİÖŞÜ')

    # ── Katman 1: Türkçe özel karakter (kesin karar) ─────────────────────
    if any(c in TR_CHARS for c in text):
        return False  # Türkçe karakter → kesinlikle Türkçe

    # ── Katman 2: Zeyrek morfolojik analiz ───────────────────────────────
    if ZEYREK_AVAILABLE:
        try:
            alpha_words = [
                w.strip('.,!?;:\'"()[]{}')
                for w in text.split()
                if w.strip('.,!?;:\'"()[]{}').isalpha()
                and len(w.strip('.,!?;:\'"()[]{}')) >= 3
            ]
            if alpha_words:
                turkish_count = 0
                checked = 0
                for word in alpha_words[:6]:  # İlk 6 kelime yeterli
                    if _has_tr_suffix(word):  # YN-01: merkezi singleton kullanır
                        turkish_count += 1
                    checked += 1
                # Tek kelime de Türkçe ise yeterli
                if checked > 0 and turkish_count >= 1:
                    return False  # Türkçe
        except (TypeError, AttributeError) as e:
            logger.debug(f"_looks_like_english Zeyrek hatası: {e}")

    # ── Katman 3: Orijinal cümle kelime örtüşmesi ────────────────────────
    if original_sentence:
        orig_words = frozenset(
            w.strip('.,!?;:\'"()[]{}').lower()
            for w in original_sentence.split()
            if len(w.strip('.,!?;:\'"()[]{}')) >= 2
        )
        text_words = frozenset(
            w.strip('.,!?;:\'"()[]{}').lower()
            for w in text.split()
            if len(w.strip('.,!?;:\'"()[]{}')) >= 2
        )
        if text_words:
            overlap = orig_words & text_words
            # Metnin yarısından fazlası orijinal cümle kelimelerinden
            if len(overlap) >= max(1, len(text_words) // 2):
                return True  # İngilizce

    # ── Katman 4: Türkçe işlevsel kelime listesi (fallback) ──────────────
    TR_FUNCTION_WORDS = frozenset({
        # Bağlaçlar
        've', 'veya', 'ya', 'yahut', 'ama', 'fakat', 'lakin',
        'ancak', 'hem', 'ne', 'ki', 'ile', 'da', 'de',
        # Zamirler
        'ben', 'sen', 'o', 'biz', 'siz', 'onlar', 'bu', 'su',
        'biri', 'her', 'hep', 'hic', 'bazi', 'tum', 'butun',
        # Edatlar / zarflar
        'icin', 'ile', 'gore', 'kadar', 'sonra', 'once', 'gibi',
        'bile', 'diye', 'karsi', 'uzer', 'alt', 'ust', 'yan',
        'olarak', 'zaten', 'artik', 'belki', 'ise', 'tam', 'sadece',
        # Fiil kökleri (Türkçe karaktersiz)
        'var', 'yok', 'olan', 'olup', 'edilir', 'denir',
        'eder', 'yapar', 'olmak', 'olmaz', 'olabilir',
        'gerekir', 'lazim', 'demek', 'yani',
        # Dilbilgisi terimleri
        'ozne', 'nesne', 'yuklem', 'eylem', 'sifat', 'zarf',
        'anlam', 'anlami', 'sonuc', 'sebep', 'iddia', 'hipotez', 'hipotezi',
        # Soru kelimeleri
        'nasil', 'neden', 'nerede', 'hangi', 'kim', 'ne',
        # Yabancı kökenli ama Türkçe'ye yerleşmiş kelimeler
        'mali', 'sosyal', 'finansal', 'ekonomik', 'politik',
        'teknik', 'pratik', 'teorik', 'fizik', 'kimya',
        # Yaygın Türkçe içerik kelimeleri
        'destek', 'yardim', 'basari', 'calisma', 'egitim',
        'okul', 'sistem', 'sistemde', 'durum', 'sonuc', 'neden', 'etki',
        'alan', 'grup', 'sure', 'sayı', 'oran', 'fark',
        'ana', 'sorun', 'mesela', 'mesele', 'konu', 'anahtar',
        # Fiil kökleri / çekimli haller
        'yapar', 'yapma', 'yapmak', 'yapmaya', 'yaparak',
        'olmak', 'olma', 'olmaya', 'olarak', 'edilmek',
        'etmek', 'etme', 'etmeye', 'ederek', 'edilir',
    })
    clean_words = [
        w.strip('.,!?;:\'"()[]{}')
        for w in text.lower().split()
    ]
    clean_words = [w for w in clean_words if w]
    if clean_words:
        tr_count = sum(1 for w in clean_words if w in TR_FUNCTION_WORDS)
        if tr_count >= max(1, len(clean_words) // 2):
            return False  # Türkçe işlevsel kelimeler çoğunlukta

        TR_SUFFIXES = (
            'de', 'da', 'den', 'dan', 'te', 'ta',
            'nin', 'nın', 'nun', 'nün',
            'in', 'ın', 'un', 'ün',
            'ler', 'lar', 'leri', 'ları',
        )
        if any(
            (len(w) >= 5 and w.endswith(TR_SUFFIXES) and w.isalpha())
            for w in clean_words
        ):
            return False

    return True  # Hiçbir Türkçe belirteci yok → İngilizce


def _validate_chunks_language_impl(
    chunks: list,
    original_sentence: str = "",
) -> Tuple[bool, list]:
    """
    Merkezi chunk dil validasyonu — 3 sınıfın ortak kullandığı implementasyon.

    chunk.text    → İngilizce olmalı (orijinal cümleden alınan grup)
    chunk.meaning → Türkçe olmalı (Türkçe açıklama)

    Returns:
        (is_valid: bool, errors: list[str])
    """
    if not chunks:
        return True, []

    TR_CHARS = frozenset('çğıöşüÇĞİÖŞÜ')
    EN_FUNCTION_WORDS = frozenset({
        'the', 'a', 'an', 'and', 'or', 'but', 'so', 'because',
        'to', 'of', 'in', 'on', 'at', 'by', 'with', 'for', 'from',
        'is', 'are', 'was', 'were', 'be', 'been', 'being',
        'this', 'that', 'these', 'those',
        'as', 'than', 'then', 'into', 'over', 'under', 'between',
    })
    errors: list[str] = []

    for i, chunk in enumerate(chunks, 1):
        text    = chunk.get('text', chunk.get('chunk', '')).strip()
        meaning = chunk.get('meaning', '').strip()

        # Tamamen boş chunk'ları atla
        if not text and not meaning:
            continue

        # ── text kontrolü: İngilizce olmalı ──────────────────────────
        if text:
            if any(c in TR_CHARS for c in text):
                # Kesin hata: Türkçe karakter
                errors.append(
                    f"Chunk {i} text Türkçe karakter içeriyor "
                    f"(İngilizce olmalı): '{text[:60]}'"
                )
            elif not _looks_like_english(
                text, original_sentence=original_sentence
            ):
                # Olası hata: Türkçe görünüyor
                errors.append(
                    f"Chunk {i} text Türkçe görünüyor "
                    f"(İngilizce olmalı): '{text[:60]}'"
                )

        # ── meaning kontrolü: Türkçe olmalı ──────────────────────────
        if meaning:
            meaning_words = [
                w.strip('.,!?;:\'"()[]{}').lower()
                for w in meaning.split()
            ]
            meaning_words = [w for w in meaning_words if w]
            has_en_function_word = any(w in EN_FUNCTION_WORDS for w in meaning_words)
            if has_en_function_word and _looks_like_english(meaning):
                errors.append(
                    f"Chunk {i} meaning İngilizce görünüyor "
                    f"(Türkçe olmalı): '{meaning[:60]}'"
                )

    is_valid = len(errors) == 0
    if not is_valid:
        logger.warning(
            f"_validate_chunks_language_impl: {len(errors)} hata\n"
            + "\n".join(f"  • {e}" for e in errors)
        )
    return is_valid, errors


_SCOPED_SCROLL_ACTIVE_COUNT = 0
_scoped_scroll_lock = threading.Lock()


def _make_scoped_scroll(canvas: tk.Canvas) -> tuple:
    """
    Canvas için scoped mousewheel binding oluşturur.
    Pointer canvas üzerindeyken aktif, dışında pasif.
    Birden fazla açık pencerede birikme olmaz.

    Returns:
        (bind_fn, unbind_fn) — manuel çağrı için
    """
    def _scroll(event) -> None:
        try:
            if event.num == 5 or getattr(event, 'delta', 0) < 0:
                canvas.yview_scroll(1, "units")
            elif event.num == 4 or getattr(event, 'delta', 0) > 0:
                canvas.yview_scroll(-1, "units")
        except tk.TclError:
            pass  # Canvas yok edildi, sessizce yoksay

    def _bind(event=None) -> None:
        try:
            with _scoped_scroll_lock:
                global _SCOPED_SCROLL_ACTIVE_COUNT
                if _SCOPED_SCROLL_ACTIVE_COUNT == 0:
                    canvas.bind_all("<MouseWheel>", _scroll)
                    canvas.bind_all("<Button-4>", _scroll)
                    canvas.bind_all("<Button-5>", _scroll)
                _SCOPED_SCROLL_ACTIVE_COUNT += 1
        except tk.TclError:
            pass

    def _unbind(event=None) -> None:
        try:
            with _scoped_scroll_lock:
                global _SCOPED_SCROLL_ACTIVE_COUNT
                _SCOPED_SCROLL_ACTIVE_COUNT = max(0, _SCOPED_SCROLL_ACTIVE_COUNT - 1)
                if _SCOPED_SCROLL_ACTIVE_COUNT == 0:
                    canvas.unbind_all("<MouseWheel>")
                    canvas.unbind_all("<Button-4>")
                    canvas.unbind_all("<Button-5>")
        except tk.TclError:
            pass

    canvas.bind("<Enter>", _bind)
    canvas.bind("<Leave>", _unbind)

    return _bind, _unbind


if ZEYREK_AVAILABLE:
    logger.info("✅ Zeyrek kütüphanesi yüklendi")
