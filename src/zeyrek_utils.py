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

TR_CHARS = frozenset('çğıöşüÇĞİÖŞÜ')
_STRIP_CHARS = '.,!?;:\'"()[]{}'
TR_TAGS = frozenset({
    'Verb', 'Noun', 'Adj', 'Adv', 'Pron', 'Conj', 'Det', 'Postp',
    'Prog1', 'Prog2', 'Aor', 'Past', 'Narr', 'Cond', 'Imp',
    'P1sg', 'P2sg', 'P3sg', 'Dat', 'Loc', 'Abl', 'Gen', 'Ins',
})
TR_FUNCTION_WORDS = frozenset({
    # Bağlaçlar
    've', 'veya', 'ya', 'yahut', 'ama', 'fakat', 'lakin',
    'ancak', 'hem', 'ne', 'ki', 'ile', 'da', 'de',
    # Zamirler
    'ben', 'sen', 'o', 'biz', 'siz', 'onlar', 'bu', 'su',
    'biri', 'her', 'hep', 'hic', 'bazi', 'tum', 'butun',
    # Edatlar / zarflar
    'icin', 'gore', 'kadar', 'sonra', 'once', 'gibi',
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
    'nasil', 'neden', 'nerede', 'hangi', 'kim',
    # Yabancı kökenli ama Türkçe'ye yerleşmiş kelimeler
    'mali', 'sosyal', 'finansal', 'ekonomik', 'politik',
    'teknik', 'pratik', 'teorik', 'fizik', 'kimya',
    # Yaygın Türkçe içerik kelimeleri
    'destek', 'yardim', 'basari', 'calisma', 'egitim',
    'okul', 'sistem', 'sistemde', 'durum', 'etki',
    'alan', 'grup', 'sure', 'sayı', 'oran', 'fark',
    'ana', 'sorun', 'mesela', 'mesele', 'konu', 'anahtar',
    # Fiil kökleri / çekimli haller
    'yapma', 'yapmak', 'yapmaya', 'yaparak',
    'olma', 'olmaya', 'edilmek',
    'etmek', 'etme', 'etmeye', 'ederek',
})
TR_SUFFIXES = (
    'de', 'da', 'den', 'dan', 'te', 'ta',
    'nin', 'nın', 'nun', 'nün',
    'in', 'ın', 'un', 'ün',
    'ler', 'lar', 'leri', 'ları',
)
EN_FUNCTION_WORDS = frozenset({
    'the', 'a', 'an', 'and', 'or', 'but', 'so', 'because',
    'to', 'of', 'in', 'on', 'at', 'by', 'with', 'for', 'from',
    'is', 'are', 'was', 'were', 'be', 'been', 'being',
    'this', 'that', 'these', 'those',
    'as', 'than', 'then', 'into', 'over', 'under', 'between',
})

# Zeyrek singleton (YN-01: merkezi tek örnek)
__zeyrek_analyzer = None
_zeyrek_lock = threading.Lock()


def _clean_word(word: str) -> str:
    return word.strip(_STRIP_CHARS)


def _get_zeyrek_analyzer() -> Any:
    """Global Zeyrek analyzer singleton (lazy init, thread-safe)."""
    global __zeyrek_analyzer
    if __zeyrek_analyzer is None and ZEYREK_AVAILABLE:
        with _zeyrek_lock:
            if __zeyrek_analyzer is None:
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
    """Zeyrek sonucundan güvenli lemma okur; boş veya geçersizse "" döner."""
    if not analyzer or not word:
        return ""
    try:
        parse = analyzer.analyze(word)[0][0]
    except (IndexError, AttributeError, TypeError) as e:
        logger.debug(f"_zeyrek_get_lemma hatası '{word}': {e}")
        return ""
    lemma = getattr(parse, 'lemma', None)
    return str(lemma).strip() if lemma else ""


def _has_tr_suffix(word: str) -> bool:
    """
    Zeyrek'in List[List[Result]] yapısına göre kelimenin Türkçe ek aldığını kontrol eder.
    Merkezi singleton (_get_zeyrek_analyzer) kullanılır.
    """
    analyzer = _get_zeyrek_analyzer()
    if not analyzer:
        return False

    # 0. Kelimenin kendisi Türkçe karakter içermiyorsa → İngilizce kabul et
    if not any(c in TR_CHARS for c in word):
        return False

    try:
        parse = analyzer.analyze(word)[0][0]
    except (AttributeError, TypeError, IndexError) as e:
        logger.debug(f"_has_tr_suffix hatası ({word}): {e}")
        return False

    # 1. Lemma Türkçe karakter içeriyorsa → Türkçe kök
    lemma = getattr(parse, 'lemma', None)
    if lemma and any(c in TR_CHARS for c in str(lemma)):
        return True

    # 2. morphemes listesindeki Türkçe gramer etiketleri
    morphemes = getattr(parse, 'morphemes', None)
    return bool(morphemes and TR_TAGS.intersection(morphemes))


def _looks_like_english(
    text: str,
    original_sentence: str = "",
) -> bool:
    """
    Metnin İngilizce olup olmadığını dört katmanlı kontrol ile belirler.

    Katman 1 — Türkçe özel karakter (kesin)
    Katman 2 — Zeyrek morfoloji
    Katman 3 — Orijinal cümle kelime örtüşmesi
    Katman 4 — Türkçe işlevsel kelime listesi (fallback)

    Returns:
        True  → İngilizce  (chunk.text için beklenen)
        False → Türkçe     (chunk.meaning için beklenen)
    """
    if not text or not text.strip():
        return False

    # ── Katman 1: Türkçe özel karakter (kesin karar) ─────────────────────
    if any(c in TR_CHARS for c in text):
        return False

    # ── Katman 2: Zeyrek morfolojik analiz ───────────────────────────────
    if ZEYREK_AVAILABLE:
        try:
            alpha_words = [
                word for word in (_clean_word(w) for w in text.split())
                if word.isalpha() and len(word) >= 3
            ]
            if any(_has_tr_suffix(word) for word in alpha_words[:6]):
                return False
        except (TypeError, AttributeError) as e:
            logger.debug(f"_looks_like_english Zeyrek hatası: {e}")

    # ── Katman 3: Orijinal cümle kelime örtüşmesi ────────────────────────
    if original_sentence:
        orig_words = frozenset(
            word for word in (_clean_word(w).lower() for w in original_sentence.split())
            if len(word) >= 2
        )
        text_words = frozenset(
            word for word in (_clean_word(w).lower() for w in text.split())
            if len(word) >= 2
        )
        if text_words and len(orig_words & text_words) >= max(1, len(text_words) // 2):
            return True

    # ── Katman 4: Türkçe işlevsel kelime listesi (fallback) ──────────────
    clean_words = [
        word for word in (_clean_word(w) for w in text.lower().split())
        if word
    ]
    if clean_words:
        tr_count = sum(1 for word in clean_words if word in TR_FUNCTION_WORDS)
        if tr_count >= max(1, len(clean_words) // 2):
            return False
        if any(len(word) >= 5 and word.endswith(TR_SUFFIXES) and word.isalpha() for word in clean_words):
            return False

    return True


def _validate_chunks_language_impl(
    chunks: list,
    original_sentence: str = "",
) -> Tuple[bool, list]:
    """
    Merkezi chunk dil validasyonu.

    chunk.text    → İngilizce olmalı (orijinal cümleden alınan grup)
    chunk.meaning → Türkçe olmalı (Türkçe açıklama)

    Returns:
        (is_valid: bool, errors: list[str])
    """
    if not chunks:
        return True, []

    errors: list[str] = []

    for i, chunk in enumerate(chunks, 1):
        text = chunk.get('text', chunk.get('chunk', '')).strip()
        meaning = chunk.get('meaning', '').strip()

        # Tamamen boş chunk'ları atla
        if not text and not meaning:
            continue

        # ── text kontrolü: İngilizce olmalı ──────────────────────────
        if text:
            if any(c in TR_CHARS for c in text):
                errors.append(
                    f"Chunk {i} text Türkçe karakter içeriyor "
                    f"(İngilizce olmalı): '{text[:60]}'"
                )
            elif not _looks_like_english(text, original_sentence=original_sentence):
                errors.append(
                    f"Chunk {i} text Türkçe görünüyor "
                    f"(İngilizce olmalı): '{text[:60]}'"
                )

        # ── meaning kontrolü: Türkçe olmalı ──────────────────────────
        if meaning:
            meaning_words = [
                word for word in (_clean_word(w).lower() for w in meaning.split())
                if word
            ]
            if any(word in EN_FUNCTION_WORDS for word in meaning_words) and _looks_like_english(meaning):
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
