"""Kelime Öğren - AI sağlayıcısı çalışmadığında yerel çevrimdışı yedek çıktılar.

Yerel sözlük (kelime listesi / sozluk.toml), çevrimdışı OPUS-MT çevirici ve
yerel spaCy analizi kullanılır.
"""

import os
import random
import re
import threading

import tomllib

from .analysis import _spacy_helper
from .common import data_path, logger
from .offline_translator import OfflineTranslator

OFFLINE_MODE_NOTICE = (
    "📦 Çevrimdışı mod: AI sağlayıcısı kullanılamadı, yerel araçlar kullanıldı."
)

_ERROR_MARKERS = (
    "client aktif değil",
    "api aktif değil",
    "api anahtarı",
    "api key girin",
    "kredi veya kota",
    "bağlantı hatası",
    "zaman aşımı",
    "yanıt alınamadı",
    "yanıt vermedi",
    "sağlayıcısı desteklenmiyor",
    "oluşturulamadı",
    "mevcut değil",
    "eksik geldi",
    "başarısız oldu",
    "ai isteği",
    "yedeklenebilecek",
    "hiçbir ai sağlayıcısı",
    "alınamadı",
)

_WORD_RE = re.compile(r"[A-Za-z][A-Za-z'-]*")
_TRANSLATOR_LOCK = threading.Lock()
_TRANSLATOR_LOADED = False
_TRANSLATOR = None


def is_ai_error_response(text) -> bool:
    """AI yanıtı hata metni mi? Boş veya hata içeren yanıtları yakalar."""
    if text is None:
        return True
    if not isinstance(text, str):
        return False
    stripped = text.strip()
    if not stripped:
        return True
    if stripped.startswith("❌"):
        return True
    lowered = stripped.casefold()
    return any(marker in lowered for marker in _ERROR_MARKERS)


def get_offline_translator():
    """Çevrimdışı çeviriciyi bir kez yükler. Model yoksa None döndürür."""
    global _TRANSLATOR_LOADED, _TRANSLATOR
    if _TRANSLATOR_LOADED:
        return _TRANSLATOR
    with _TRANSLATOR_LOCK:
        if not _TRANSLATOR_LOADED:
            try:
                _TRANSLATOR = OfflineTranslator()
            except Exception as e:
                logger.info(f"Çevrimdışı çeviri modeli kullanılamıyor: {e}")
                _TRANSLATOR = None
            _TRANSLATOR_LOADED = True
    return _TRANSLATOR


def reset_offline_translator_cache() -> None:
    """Testler için çevirici önbelleğini sıfırlar."""
    global _TRANSLATOR_LOADED, _TRANSLATOR
    with _TRANSLATOR_LOCK:
        _TRANSLATOR_LOADED = False
        _TRANSLATOR = None


def translate_text(text, translator=None) -> str:
    """Metni çevrimdışı çeviriciyle Türkçeye çevirir. Başarısızsa boş döndürür."""
    if not text or not str(text).strip():
        return ""
    if translator is None:
        translator = get_offline_translator()
    if translator is None:
        return ""
    try:
        return (translator.translate(str(text)) or "").strip()
    except Exception as e:
        logger.warning(f"Çevrimdışı çeviri hatası: {e}")
        return ""


def _normalize_word(word) -> str:
    cleaned = re.sub(r"[^a-z'-]", "", str(word or "").strip().lower())
    return cleaned or str(word or "").strip().lower()


def load_local_dictionary(data_loader=None) -> dict:
    """Yerel sözlüğü (sozluk.toml + yüklü kelime listesi) kelime -> anlam olarak yükler."""
    words = {}

    def add(english, turkish, sentence="", hint=""):
        key = _normalize_word(english)
        meaning = str(turkish or "").strip()
        if not key or not meaning:
            return
        entry = words.get(key)
        if entry is None:
            words[key] = {
                "english": str(english).strip(),
                "turkish": meaning,
                "sentence": str(sentence or "").strip(),
                "hint": str(hint or "").strip(),
            }
        elif not entry["sentence"] and sentence:
            entry["sentence"] = str(sentence).strip()

    sozluk_path = data_path("sozluk.toml")
    if os.path.exists(sozluk_path):
        try:
            with open(sozluk_path, "rb") as f:
                data = tomllib.load(f)
            for pair in data.get("word_pairs", []) or []:
                if isinstance(pair, dict):
                    add(
                        pair.get("english", ""),
                        pair.get("turkish", ""),
                        pair.get("sentence", ""),
                        pair.get("hint", ""),
                    )
        except (OSError, tomllib.TOMLDecodeError) as e:
            logger.warning(f"sozluk.toml çevrimdışı sözlük için okunamadı: {e}")

    entries = getattr(data_loader, "entries", None) if data_loader is not None else None
    for entry in entries or []:
        if isinstance(entry, dict):
            english = entry.get("english", "")
            turkish = entry.get("turkish", "")
            sentence = entry.get("sentence", "")
            hint = entry.get("hint", "")
        else:
            english = getattr(entry, "english", "")
            turkish = getattr(entry, "turkish", "")
            sentence = getattr(entry, "sentence", "")
            hint = getattr(entry, "hint", "")
        add(english, turkish, sentence, hint)

    return words


def lookup_meaning(word, dictionary) -> str:
    """Kelimenin Türkçe anlamını yerel sözlükte arar; gerekirse lemma dener."""
    if not dictionary:
        return ""
    key = _normalize_word(word)
    if not key:
        return ""
    entry = dictionary.get(key)
    if entry:
        return entry.get("turkish", "")
    try:
        if _spacy_helper.available:
            lemma = _spacy_helper.get_lemma(key)
            entry = dictionary.get(lemma)
            if entry:
                return entry.get("turkish", "")
    except Exception as e:
        logger.debug(f"Yerel lemma araması başarısız ({word}): {e}")
    return ""


def build_offline_quiz(words, dictionary=None, max_questions=5) -> str:
    """Yerel sözlükten çoktan seçmeli quiz üretir."""
    if dictionary is None:
        dictionary = load_local_dictionary()
    candidates = []
    seen = set()
    for word in words or []:
        key = _normalize_word(word)
        if key in seen:
            continue
        meaning = lookup_meaning(word, dictionary)
        if meaning:
            seen.add(key)
            candidates.append((str(word).strip(), meaning))
    if not candidates:
        candidates = [
            (entry["english"], entry["turkish"])
            for entry in list(dictionary.values())[:max_questions]
        ]
    if not candidates:
        return "Çevrimdışı quiz için yerel sözlükte yeterli kelime yok."

    all_meanings = list({entry["turkish"] for entry in dictionary.values()})
    if len(all_meanings) < 2:
        return "Çevrimdışı quiz için yerel sözlükte en az 2 kelime gerekir."

    random.shuffle(candidates)
    candidates = candidates[:max_questions]
    blocks = []
    for index, (word, meaning) in enumerate(candidates, 1):
        others = [item for item in all_meanings if item != meaning]
        distractors = random.sample(others, min(3, len(others)))
        options = [meaning] + distractors
        random.shuffle(options)
        letters = "ABCDEFGH"[: len(options)]
        correct_index = options.index(meaning)
        lines = [f"{index}. '{word}' kelimesinin Türkçe karşılığı nedir?"]
        for letter, option in zip(letters, options):
            lines.append(f"{letter}- {option}")
        lines.append(f"Cevap: {letters[correct_index]}")
        lines.append(f"Kısa açıklama: '{word}' = {meaning}")
        blocks.append("[soru]\n" + "\n".join(lines))
    return "\n\n".join(blocks)


def build_offline_story(words, dictionary=None, translator=None, max_words=8) -> str:
    """Yerel sözlükten kelime çalışma metni üretir; örnek cümleleri çevirir."""
    if dictionary is None:
        dictionary = load_local_dictionary()
    selected = []
    seen = set()
    for word in words or []:
        key = _normalize_word(word)
        if key in seen:
            continue
        if key in dictionary:
            seen.add(key)
            selected.append((str(word).strip(), dictionary[key]))
        if len(selected) >= max_words:
            break
    if not selected:
        selected = [
            (entry["english"], entry)
            for entry in list(dictionary.values())[:max_words]
        ]
    if not selected:
        return "Çevrimdışı kelime metni için kelime bulunamadı."

    lines = ["📖 Çevrimdışı Kelime Metni", ""]
    sentences = []
    for word, entry in selected:
        meaning = entry.get("turkish", "")
        sentence = entry.get("sentence", "")
        row = f"**{word}** ({meaning})"
        if sentence:
            row += f" — {sentence}"
            sentences.append(sentence)
        lines.append(row)
    translation = translate_text(" ".join(sentences), translator) if sentences else ""
    if translation:
        lines += ["", "Türkçe çeviri:", translation]
    lines += ["", f"Özet: Bu metin {len(selected)} kelimeyi yerel sözlükten çalışmak için hazırlandı."]
    return "\n".join(lines)


def build_offline_plan(level, words, dictionary=None) -> str:
    """Kelime listesinden 7 günlük yerel çalışma planı üretir."""
    if dictionary is None:
        dictionary = load_local_dictionary()
    level_text = (level or "intermediate").strip() or "intermediate"
    study_words = []
    seen = set()
    for word in words or []:
        key = _normalize_word(word)
        if key in seen:
            continue
        meaning = lookup_meaning(word, dictionary)
        if meaning:
            seen.add(key)
            study_words.append((str(word).strip(), meaning))
    if not study_words:
        study_words = [
            (entry["english"], entry["turkish"])
            for entry in list(dictionary.values())[:28]
        ]

    lines = [
        f"Haftalık Kelime Öğrenme Planı (Çevrimdışı) - Seviye: {level_text}",
        "=" * 48,
        "",
    ]
    per_day = 5
    for day in range(1, 7):
        start = (day - 1) * per_day
        chunk = study_words[start:start + per_day]
        lines.append(f"Gün {day} - Yerel Kelime Çalışması")
        lines.append(f"- Hedef: {len(chunk) if chunk else per_day} kelime")
        lines.append("- Aktivite: Kelimeleri oku, Türkçe anlamını kapatıp hatırlamaya çalış.")
        lines.append("- Tekrar: Yanlış bildiğin kelimeleri not al ve ertesi gün tekrar et.")
        for word, meaning in chunk:
            lines.append(f"  • {word} = {meaning}")
        lines.append("")
    lines.append("Gün 7 - Dinlenme ve Genel Tekrar")
    lines.append("- Aktivite: Haftanın zor kelimelerini quiz çalışma modunda tekrar çöz.")
    lines.append("")
    lines.append("Genel Tavsiyeler:")
    lines.append("- Günde 30-45 dakika düzenli çalış.")
    lines.append("- Yeni kelimeleri cümle içinde kullan.")
    lines.append("- Zor kelimeleri tekrar listesine ekle.")
    return "\n".join(lines)


def build_offline_paragraph(paragraph, dictionary=None, translator=None) -> str:
    """Paragraftaki kelimelere yerel sözlük anlamlarını ekler ve çeviri dener."""
    if not paragraph or not str(paragraph).strip():
        return "Analiz edilecek paragraf boş."
    if dictionary is None:
        dictionary = load_local_dictionary()

    found_any = {"value": False}

    def annotate(match):
        token = match.group(0)
        meaning = lookup_meaning(token, dictionary)
        if not meaning:
            return token
        found_any["value"] = True
        return f"{token} ({meaning})"

    annotated = _WORD_RE.sub(annotate, paragraph)
    translation = translate_text(paragraph, translator)
    if not found_any["value"] and not translation:
        return "Yerel sözlükte bu paragraftaki kelimeler için anlam bulunamadı."
    lines = [annotated]
    if translation:
        lines += ["", "Türkçe çeviri:", translation]
    return "\n".join(lines)


def build_offline_sentence_analysis(sentence, dictionary=None, translator=None) -> dict:
    """Yerel spaCy analizi, sözlük anlamları ve çevrimdışı çeviriyle cümle analizi."""
    sentence = str(sentence or "").strip()
    if dictionary is None:
        dictionary = load_local_dictionary()
    translation = translate_text(sentence, translator)
    tokens = []
    try:
        tokens = _spacy_helper.get_content_words(sentence)
    except Exception as e:
        logger.warning(f"Yerel cümle analizi başarısız: {e}")
        tokens = [
            {"original": match.group(0), "lemma": match.group(0).lower(), "pos": "?"}
            for match in _WORD_RE.finditer(sentence)
        ]
    words = []
    seen = set()
    for token in tokens:
        original = token.get("original", "")
        lemma = token.get("lemma", original.lower())
        if not original or original.lower() in seen:
            continue
        seen.add(original.lower())
        meaning = lookup_meaning(original, dictionary) or lookup_meaning(lemma, dictionary)
        words.append({
            "word": original,
            "lemma": lemma,
            "pos": token.get("pos", "?"),
            "meaning": meaning or "-",
            "element": token.get("pos", "?"),
        })
    return {
        "sentence": sentence,
        "translation": translation,
        "grammar": {},
        "words": words,
    }


def format_local_word_content(word, data_loader=None, translator=None) -> str:
    """Bir kelime için yerel sözlük ve çevrimdışı çeviriyle açıklama üretir."""
    dictionary = load_local_dictionary(data_loader)
    key = _normalize_word(word)
    entry = dictionary.get(key)
    meaning = entry.get("turkish", "") if entry else lookup_meaning(word, dictionary)
    if not meaning:
        return ""
    lines = [OFFLINE_MODE_NOTICE, "", f"Yerel sözlük: {word} = {meaning}"]
    sentence = entry.get("sentence", "") if entry else ""
    if sentence:
        lines.append(f"Örnek cümle: {sentence}")
        translation = translate_text(sentence, translator)
        if translation:
            lines.append(f"Çeviri: {translation}")
    return "\n".join(lines)


def with_offline_notice(content: str) -> str:
    """Çevrimdışı çıktının başına kısa Türkçe mod mesajını ekler."""
    if not content:
        return OFFLINE_MODE_NOTICE
    if content.startswith(OFFLINE_MODE_NOTICE):
        return content
    return f"{OFFLINE_MODE_NOTICE}\n\n{content}"
