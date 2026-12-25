"""Kelime Öğren - Zeyrek morfolojik analiz ve dil doğrulama yardımcıları."""

import threading
from typing import Any, Tuple

from .app_logging import logger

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


if ZEYREK_AVAILABLE:
    logger.info("✅ Zeyrek kütüphanesi yüklendi")
