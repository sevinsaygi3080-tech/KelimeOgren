"""Kelime Öğren - quiz metni ayrıştırma ve yanlış cevap kaydı."""

import os
import re
import time

import tomllib
import tomli_w

from .common import atomic_write_text, data_path, logger

WRONG_ANSWERS_FILE = "quiz_yanlislari.toml"

_SECTION_RE = re.compile(r"^\[soru\]$", re.IGNORECASE)
_OPTION_RE = re.compile(r"^([A-Ea-e])\s*[\)\-\.:]\s*(.+)$")
_ANSWER_RE = re.compile(r"^(?:doğru\s+)?cevap\s*:\s*([A-Ea-e])\b", re.IGNORECASE)
_EXPLANATION_RE = re.compile(r"^(?:kısa\s+)?açıklama\s*:\s*(.*)$", re.IGNORECASE)
_QUESTION_START_RE = re.compile(r"^\d+[\.\)]\s+\S")
_SAVED_OPTION_RE = re.compile(r"^([A-Ea-e])\)\s*(.*)$")


def _clean_line(line):
    return line.replace("**", "").strip()


_QUOTED_WORD_RE = re.compile(r"['\"‘’]([A-Za-z][A-Za-z'-]{1,})['\"‘’]")


def _clean_quiz_lookup(value):
    return re.sub(r"[^a-z'-]", "", str(value or "").strip().lower())


def infer_quiz_word(question, correct_text="", current_words=None) -> str:
    """Quiz sorusunun hedef İngilizce kelimesini soru ve doğru cevaptan çıkarır."""
    text = _clean_line(str(question or ""))
    word_map = {}
    for word in current_words or []:
        key = _clean_quiz_lookup(word)
        if len(key) >= 2:
            word_map[key] = str(word).strip()
    quoted = [
        _clean_quiz_lookup(match.group(1))
        for match in _QUOTED_WORD_RE.finditer(text)
    ]
    for token in quoted:
        if token in word_map:
            return word_map[token]
    correct_key = _clean_quiz_lookup(correct_text)
    if correct_key in word_map:
        return word_map[correct_key]
    lower_text = text.lower()
    best = None
    for key, original in word_map.items():
        if re.search(r"(?<![a-z'-])" + re.escape(key) + r"(?![a-z'-])", lower_text):
            if best is None or len(key) > len(best[0]):
                best = (key, original)
    if best:
        return best[1]
    for token in quoted:
        if len(token) >= 2:
            return token
    return ""


def _parse_block(block):
    question_lines = []
    options = {}
    answer = None
    explanation_lines = []
    in_explanation = False

    for raw in block:
        line = _clean_line(raw)
        if not line or _SECTION_RE.match(line):
            continue
        if in_explanation:
            explanation_lines.append(line)
            continue
        answer_match = _ANSWER_RE.match(line)
        if answer_match:
            answer = answer_match.group(1).upper()
            continue
        explanation_match = _EXPLANATION_RE.match(line)
        if explanation_match:
            in_explanation = True
            explanation_lines.append(explanation_match.group(1).strip())
            continue
        option_match = _OPTION_RE.match(line)
        if option_match and question_lines:
            options[option_match.group(1).upper()] = option_match.group(2).strip()
            continue
        if not options:
            text = re.sub(r"^\d+[\.\)]\s*", "", line)
            if text:
                question_lines.append(text)

    if not question_lines or len(options) < 2 or answer not in options:
        return None
    return {
        "question": " ".join(question_lines).strip(),
        "options": options,
        "answer": answer,
        "explanation": " ".join(part for part in explanation_lines if part).strip(),
    }


def parse_quiz_questions(text):
    """Quiz metnini soru listesine ayırır. Geçersiz blokları atlar."""
    if not text:
        return []
    blocks = []
    current = []
    for raw in text.splitlines():
        line = _clean_line(raw)
        if _SECTION_RE.match(line):
            if current:
                blocks.append(current)
            current = []
            continue
        if (
            _QUESTION_START_RE.match(line)
            and current
            and any(_OPTION_RE.match(_clean_line(item)) for item in current)
        ):
            blocks.append(current)
            current = []
        current.append(raw)
    if current:
        blocks.append(current)

    questions = []
    for block in blocks:
        parsed = _parse_block(block)
        if parsed is not None:
            questions.append(parsed)
    return questions


def save_quiz_wrong_answers(entries):
    """Yanlış cevapları TOML dosyasına ekler. Kaydedilen kayıt sayısını döndürür."""
    if not entries:
        return 0
    filename = data_path(WRONG_ANSWERS_FILE)
    data = {}
    if os.path.exists(filename):
        try:
            with open(filename, "rb") as f:
                data = tomllib.load(f)
        except (OSError, tomllib.TOMLDecodeError) as e:
            logger.error(f"Quiz yanlış kayıtları okunamadı: {e}")
            data = {}
    base = time.time_ns()
    timestamp = time.strftime("%Y-%m-%d %H:%M:%S")
    sequence = 0
    for entry in entries:
        while True:
            key = f"WRONG_{base}_{sequence}"
            sequence += 1
            if key not in data:
                break
        data[key] = {
            "timestamp": timestamp,
            "word": entry.get("word", ""),
            "question": entry.get("question", ""),
            "options": list(entry.get("options", [])),
            "correct_answer": entry.get("correct_answer", ""),
            "correct_text": entry.get("correct_text", ""),
            "user_answer": entry.get("user_answer", ""),
            "user_text": entry.get("user_text", ""),
            "explanation": entry.get("explanation", ""),
        }
    try:
        atomic_write_text(filename, tomli_w.dumps(data))
    except OSError as e:
        logger.error(f"Quiz yanlış kayıtları kaydedilemedi: {e}")
        return 0
    return len(entries)


def remove_quiz_wrong_question(question_text):
    """Tekrar doğru cevaplanan soruyu yanlış listesinden çıkarır. Kalan kayıt sayısını döndürür."""
    filename = data_path(WRONG_ANSWERS_FILE)
    if not os.path.exists(filename):
        return 0
    try:
        with open(filename, "rb") as f:
            data = tomllib.load(f)
    except (OSError, tomllib.TOMLDecodeError) as e:
        logger.error(f"Quiz yanlış kayıtları okunamadı: {e}")
        return 0
    kept = {
        key: value for key, value in data.items()
        if not (isinstance(value, dict) and value.get("question") == question_text)
    }
    if len(kept) == len(data):
        return len(kept)
    try:
        atomic_write_text(filename, tomli_w.dumps(kept))
    except OSError as e:
        logger.error(f"Quiz yanlış kayıtları güncellenemedi: {e}")
        return len(data)
    return len(kept)


def load_quiz_wrong_questions():
    """Kayıtlı yanlış cevapları çalışma moduna uygun sorulara çevirir."""
    questions = []
    seen = set()
    for entry in load_quiz_wrong_answers():
        question_text = entry.get("question", "")
        if not question_text or question_text in seen:
            continue
        options = {}
        for text in entry.get("options", []) or []:
            match = _SAVED_OPTION_RE.match(str(text))
            if match:
                options[match.group(1).upper()] = match.group(2).strip()
        answer = str(entry.get("correct_answer", "")).upper()
        if len(options) < 2 or answer not in options:
            continue
        seen.add(question_text)
        questions.append({
            "question": question_text,
            "options": options,
            "answer": answer,
            "explanation": entry.get("explanation", ""),
            "word": entry.get("word", ""),
        })
    return questions


def load_quiz_wrong_answers():
    """Kaydedilmiş yanlış cevapları okur. En yeni kayıt başta gelir."""
    filename = data_path(WRONG_ANSWERS_FILE)
    if not os.path.exists(filename):
        return []
    try:
        with open(filename, "rb") as f:
            data = tomllib.load(f)
    except (OSError, tomllib.TOMLDecodeError) as e:
        logger.error(f"Quiz yanlış kayıtları okunamadı: {e}")
        return []
    entries = []
    for key, value in data.items():
        if isinstance(value, dict) and value.get("question"):
            entries.append((str(value.get("timestamp") or ""), key, value))
    entries.sort(key=lambda item: (item[0], item[1]), reverse=True)
    return [item[2] for item in entries]
