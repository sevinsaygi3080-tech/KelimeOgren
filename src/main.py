# kelime_ogren-v99.py - COHERE + OLLAMA CLOUD VERSİYON (v99)
# Sadece Cohere ve Ollama Cloud API kullanımı
# Native ollama Python kütüphanesi ile Cloud API desteği
#
# KURULUM GEREKSİNİMLERİ:
#   pip install zeyrek tenacity requests ollama  # zeyrek: Türkçe morfolojik analiz (zorunlu)
#
# v99 DEĞİŞİKLİKLERİ (2026-04-27):
# + PROMPT-OPT: prompts_v99.py'den SYSTEM_PROMPT ve build_* fonksiyonları import edildi
# + PROMPT-OPT: Tüm AI çağrılarında SYSTEM_PROMPT kullanılmaya başlandı
# + PROMPT-OPT: Promptlar basitleştirildi ve kısaltıldı
# + GRAMMER-CHECK: 'from' ve 'into' kelimeleri GRAMMER_WORDS_CHECK'e eklendi
# + VALIDATION: Boş meaning alanı kontrolü eklendi
# + MAKE-REQUEST: system parametresi eklendi (opsiyonel system prompt desteği)
# + MAKE-REQUEST: Timeout, ConnectionError, HTTPError için spesifik exception handling
# + MAKE-REQUEST: exc_info=True ile detaylı error logging
# + AI-METHODS: _make_cohere_request, _make_groq_request, _make_ollama_request system parametresi
# + TOKENS-OPT: max_tokens optimizasyonu (2048 → 300-1024 aralığı, maliyet tasarrufu)
# + PROMPT-SIMPLE: Uzun İngilizce promptlar Türkçe'ye çevrildi ve kısaltıldı
# + CODE-QUALITY: Type hints, thread UI, encoding, API keys kontrol metodları eklendi
# + MANAGEMENT: _delete_sections_from_toml ve _reanalyze_section metodları eklendi
# + LOGGING: Detaylı exception logging ve spesifik error mesajları
#
# v97 DEĞİŞİKLİKLERİ (2026-04-25):
# + STATS-ORG: Stats dosyaları stats/ klasörüne taşındı (learning_stats.toml dahil)
# + CHUNK-PROMPT: AI prompt'ta chunk ve cümle_ogeleri ayrımı netleştirildi
# + CHUNK-TYPE: Chunk parser'a 'type' alanı desteği eklendi
# + CHUNK-EXAMPLES: Prompt'ta öğrenmeye değer kalıp türleri detaylandırıldı
# + APP-V97: Build script v97 için güncellendi
#
# v96 DEĞİŞİKLİKLERİ (2026-04-24):
# + Cohere default model: c4ai-aya-expanse-32b → command-a-03-2025
# + K1-K10: Thread-safety, atomic write, API leak düzeltmeleri
# + Y1-Y9: CacheManager, retry decorator, memory leak düzeltmeleri
# + Build script v96 için güncellendi
#
# v93 DEĞİŞİKLİKLERİ:
# + AI prompt'ları düzeltildi - structured format kullanmaması zorunlu kılındı
# + _clean_ai_response fonksiyonu kaldırıldı - AI prompt'ları ile çözüldü
# + clean_explanation_text güncellendi - TOML formatını doğal metne çeviriyor
# + check_multiple_choice boşluk normalizasyonu düzeltildi (check_guess ile tutarlı)
# + _STATS_RESERVED_KEYS temizlendi ('' ve None kaldırıldı)
# + parse_kelimeler_toml_native tomllib fallback eklendi (Python <3.11 için)
# + _update_daily_streak save_stats çağrısı eklendi (streak kaybolması düzeltildi)
# + WordDataLoader.save_ai_content_auto unique section key kullanıyor (duplicate önleme)
#
# v93 KRİTİK DÜZELTMELER (2026-04-20):
# + DÜZELTME 1: kelimeler.toml dosya seçme sorunu çözüldü (_is_valid_kelime_toml_format detaylı log eklendi)
# + DÜZELTME 2: MainApp._load_toml_safe hatası çözüldü (self.data_loader._load_toml_safe çağrısı düzeltildi)
# + DÜZELTME 3: Zeyrek denetimi tek merkezi yapıya dönüştürüldü (_detect_english_words_in_turkish_translation)
# + DÜZELTME 4: spaCy modeli sanal ortamda yüklendi (en_core_web_sm)
# + DÜZELTME 5: Stopwords listesi kaldırıldı - AI bağlama göre tüm kelimeleri çevirebilir
# + DÜZELTME 6: Zeyrek sonuçları string formatında - hasattr kontrolü düzeltildi (len(zeyrek_results) > 0)
#
# v94 BUG DÜZELTMELERİ (2026-04-20 - Kod Analizi Oturumu):
# + H-16: auto_backup - triple-quote yerine json.dumps kullanıldı (\n, \, " güvenle kaçışlanır)
# + H-02/H-03/YN-01/EK-01: Zeyrek API - _zeyrek_get_lemma helper eklendi (güvenli lemma erişimi)
# + H-02/H-03/YN-01/EK-01: _has_tr_suffix - merkezi singleton kullanımı güncellendi
# + H-02/H-03/YN-01/EK-01: _get_zeyrek_roots - _zeyrek_get_lemma kullanımı güncellendi
# + H-18: save_current_session - JSON'dan TOML'a migration (json.dumps ile güvenli yazma)
# + H-13: _select_words_by_session - O(n²) list membership yerine O(1) set lookup
# + H-17: switch_ai_provider - asimetrik davranış giderildi (her iki yönde diskten okuma)
# + H-10: parse_explanations - catastrophic backtracking regex yerine KNOWN_HEADERS split
# + YN-05: words list - None guard eklendi (isinstance(w, dict) kontrolü)
# + H-15: start_flashcard - DRY ihlali giderildi (yerel _is_valid_word_entry kopyası kaldırıldı)
# + AnalysisValidator._validate_chunks_language - self._analyzer hatası düzeltildi (merkezi singleton kullanımı)
#
# v92 DEĞİŞİKLİKLERİ:
# + ZEYREK dil tespiti mantığı düzeltildi (Türkçe karakter kontrolü eklendi)
# + AI prompt kelime formatı düzeltildi (tek kelimeler için net örnekler)
# + Chunk gösterimi sorunu çözüldü (isinstance kontrolü eklendi, tüm chunk'lar gösteriliyor)
# + TOML yüklenme sorunu çözüldü (should_reload_file kontrolü kaldırıldı)
# + Parser bug'ı düzeltildi (chunks yerine chunk aranıyor)
# + Cümle öğeleri ve chunks için text/translation alanları düzeltildi (AI prompt örnekleri)
# + UI scrollability iyileştirmeleri (show_explanation_window, TableViewer, flashcard navigation)
# + Gereksiz "Tüm Kelimeler İçin AI Açıklamaları Kaydet" butonu kaldırıldı
#
# v92 BUILD SCRIPT GÜNCELLEMELERİ:
# + requirements.txt: groq, toml ve spacy eklendi
# + build_appimage_platform_independent.sh paket doğrulamasına toml ve spacy eklendi
# + build script'e spacy model (en_core_web_sm) download komutu eklendi
#
# v92 KRİTİK DÜZELTMELER (v93'ten port edildi):
# + DÜZELTME 1: words regex - blok bazlı parse (AI alan sırası değiştiğinde de çalışır)
# + DÜZELTME 2: grammar/translation regex - $→\Z ve triple-quote desteği
# + DÜZELTME 3: _reconstruct_analysis_text - çok argümanlı append() TypeError crash düzeltmesi
# + DÜZELTME 5: extract_sentence_elements - unicode esnek regex (cumle_ogeleri/cümle_öğeleri)
# + DÜZELTME 6: chunk TOML parser - alan sırası bağımsız blok bazlı parse
# + DÜZELTME 7: chunks eski parser - alan sırası bağımsız blok bazlı parse
# + DÜZELTME 8-11: winfo_exists() checks added to prevent crashes (loading.after, destroy, center_window, winfo_children)
#
# v93 BUG FIXES (2026-04-19):
# + Hata 1: zeyrek import optional instead of sys.exit(1)
# + Hata 2: partial API key logging removed for security
# + Hata 3: UI blocking in show_ai_content_popup fixed with threading
# + Hata 4: TOML writing in auto_backup uses tomli_w with fallback
# + Hata 5: tomli_w ImportError message improved with install instructions
# + Hata 6: switch_ai_provider loads fresh model from disk
# + Hata 7: hardcoded kelimeler.toml in show_inline_toml_info fixed
# + Hata 8: empty entries check added in FlashcardMode.__init__
# + Hata 9: tomllib fallback for Python <3.11
# + Hata 10: Ollama response type handling fixed in get_ollama_core_meaning
# + Hata 11: session_words feature removed (Option A)
# + Hata 12: _load_toml_safe used in _is_valid_kelime_toml_format
# + Hata 13: whitespace normalization fixed in check_multiple_choice
# + Hata 14: thread safety fixed in show_inline_toml_info
# + Hata 15: all winfo_exists() calls wrapped with try/except
# + Hata 16: finally block added to close loading in open_sentence_analysis
# + Hata 18: filter improved in generate_multiple_choice_options
# + Hata 19: JSON removed from backup cleanup pattern
#
# v94 KRİTİK DÜZELTMELER (v94'ten port edildi):
# + DÜZELTME 1: CacheManager._load_from_disk - cache dönüş değeri self.cache'e atanıyor
# + DÜZELTME 2: FlashcardMode._safe_auto_next - timer after(3000) ID kaydedildi, stop_timer iptal eder
# + DÜZELTME 3: save_sentence_analysis_to_toml - atomik yazma (tmp→fsync→os.replace)
# + DÜZELTME 4: parse_toml_content_universal - [chunks] koşullu kesim, [words] korunuyor
# + DÜZELTME 5: LearningStats._STATS_RESERVED_KEYS - update_word_progress boş/rezerve kelime guard
# + DÜZELTME 6: auto_backup - eski yedekler temizleniyor (son 10 saklanır)
# + DÜZELTME 7: sentence_key - UTF-8 encoding + regex section başlığı kontrolü
# + DÜZELTME 8: API key mask - re.fullmatch ile güvenli tespit
#
# v92 BUG DÜZELTMELERİ (CEFR filtreleme ve kelime validasyonu):
# + BUG 1: Nokta işareti "." C2 seviyesi olarak kaydediliyor → _is_valid_word_entry() ile filtreleniyor
# + BUG 2: Zeyrek İngilizce kelimeleri de Türkçe olarak analiz ediyor → _is_turkish_word() karakter tabanlı kontrol
# + BUG 3: CEFR hesaplama geçersiz kelimeler için C2 dönüyor → _calculate_cefr() "?" döndürüyor
# + BUG 4: save_sentence_analysis_to_toml geçersiz kelimeleri TOML'a yazıyor → filtre eklendi
# + BUG 5: parse_kelimeler_toml_native nokta işaretini yüklüyor → yükleme sırasında filtre eklendi
# + BUG 6: _filter_by_cefr_level boş sonuç için fallback yok → fallback mekanizması eklendi
# + BUG 7: start_flashcard yetersiz kelime kontrolü yok → ön kontrol + uyarı eklendi
#
# v95 KRİTİK DÜZELTMELER (Bug Fixing Session - 18 Ocak 2026):
# + K1: generate_enhanced_sentence_analysis - last_response döngü başında tanımlandı (NameError fix)
# + K2: _select_words_by_session - sentence_groups boş kontrolü eklendi (IndexError fix)
# + K3: _toml_str - None kontrolü eklendi ("None" yerine "" yazma fix)
# + K4: data_path - mutlak yol güvenlik kontrolü eklendi (path traversal fix)
# + K5: show_inline_toml_info - thread kullanarak UI blocking kaldırıldı
# + K6: _make_ollama_request - response erişimi güvenli hale getirildi (KeyError fix)
# + O1: setup_logger - handler birikimi önlendi (duplicate log fix)
# + O6: extract_table_from_ai_result - blok bazlı parse eklendi (alan sırası bağımsız)
# + O7: display_table_data - TOML format desteği eklendi
# + O10: _reconstruct_analysis_text - _q çift tanım düzeltildi, \ kaçışı eklendi
# + O12: create_new_chunks_view - yanlış Destroy bind düzeltildi
# + O13: create_chunks_view - manuel scroll yerine _make_scoped_scroll kullanıldı
# + O14: save_ai_content_auto - str() + json.dumps çift encode düzeltildi
# + O15: on_advanced_search - text_widget guard eklendi
# + O16: show_explanation_window - late binding closure düzeltildi (early binding)
# + O17: SpacyHelper._ensure_loaded - thread-safe double-checked locking eklendi
# + O18: show_card - winfo_children race condition guard eklendi
# + O19: create_new_chunks_view - list.index() O(n²) → enumerate() O(n) optimize edildi
# + O26: parse_kelimeler_toml_native - anlam validasyonu düzeltildi (tek karakter 'o' gibi anlamlar artık geçerli, ama boşluk/noktalama/rakam-only reddediliyor)
# + O27: generate_multiple_choice_options - case-insensitive unique ("o"/"O" aynı sayılır) ve İngilizce kelime filtreleme eklendi
# + O27: check_multiple_choice - case-insensitive karşılaştırma ("O" == "o" artık doğru)
# + STATS-1: save_stats - atomik yazma (tmp→fsync→rename) ile veri kaybı önleme
# + STATS-2: update_word_progress - cevap süresi takibi (avg_time_ms) eklendi
# + STATS-3: _update_daily_streak - günlük çalışma zinciri (streak) takibi eklendi
# + STATS-3 FIX: _streak ve _last_study_date reserved keys'e eklendi (TypeError düzeltmesi)
# + STATS-3 FIX: get_mastery_level/get_weak_words - dict tip kontrolü eklendi (defensive coding)
# + STATS-4: get_stats_summary - streak ve ortalama cevap süresi gösterimi eklendi
# + PROMPT-1: generate_enhanced_sentence_analysis - Türkçe çeviri yapısı talimatı eklendi (sıfatların isimden önce gelmesi, doğal cümle düzeni)
# + PROMPT-2: generate_enhanced_sentence_analysis - çeviri sonrası self-review adımı eklendi (AI kendi çevirisini kontrol edip düzeltiyor)
# + BACKUP-1: Zamanlayıcı tabanlı yedekleme kaldırıldı - sadece oturum sonu/manuel yedekleme
# + MODEL-1: switch_ai_provider - api_keys.json'dan model okuma eklendi (cogito-2.1:671b-cloud korunacak)
# + MODEL-2: Koddaki gpt-oss:120b default değerleri kaldırıldı - default model artık TOML'da (cogito-2.1:671b-cloud)
# + JSON-TOML: api_keys.json → api_keys.toml migration (load_api_keys/save_api_keys TOML desteği)
# + JSON-TOML: learning_stats.json → learning_stats.toml migration (LearningStats TOML desteği)
# + JSON-TOML: ai_explanations_cache.json → ai_explanations_cache.toml migration
# + JSON-TOML: JSON dosyaları silindi (api_keys.json, learning_stats.json, ai_explanations_cache.json)
# + JSON-TOML: JSON fallback mekanizmaları tamamen kaldırıldı (load_api_keys, save_api_keys, LearningStats)
# + JSON-TOML: learning_stats.toml parse hatası düzeltildi (session_words kaldırıldı)
# + JSON-TOML: backup sistemi TOML formatına çevrildi (auto_backup, _cleanup_old_backups)
# + JSON-TOML: eski JSON backup dosyaları silindi
# + STATS-5: session_words TOML'dan kaldırıldı (kodda saklanmalı, contraction tokenlar temizlendi)
# + BACKUP-1: setup_auto_backup/start_auto_backup - zamanlayıcı mantığı kaldırıldı
# + BACKUP-1: FlashcardMode.show_final_results - oturum sonunda otomatik yedekleme eklendi
#
# v91 DEĞİŞİKLİKLERİ:
# + Groq tamamen kaldırıldı - sadece Cohere ve Ollama Cloud
# + Ollama Cloud: native 'ollama' Python kütüphanesi kullanılıyor (Client sınıfı)
# + Ollama Cloud modelleri: gpt-oss:120b (native lib), gpt-oss:120b-cloud (HTTP)
# + Cohere modelleri: c4ai-aya-expanse-32b, c4ai-aya-expanse-8b
# + Varsayılan sağlayıcı: Ollama Cloud (https://ollama.com)
# + kelimeler.toml'den veri yükleme iyileştirildi
# + Kelime kartları: cümle, chunk analizi ve kelime tablosu birlikte gösterilir
# + TOML format desteği tamamlandı (tüm parser'lar TOML uyumlu)
# + zeyrek opsiyonel: kuruluysa kullanır, yoksa fallback

import tkinter as tk
from tkinter import messagebox, filedialog, ttk, scrolledtext
import random
import re
import json
import csv
import html
import tempfile
import os
import datetime
import difflib
import queue
import threading
import time
from tenacity import retry, stop_after_attempt, wait_exponential, retry_if_exception_type
import requests
import logging
import hashlib

# Import optimized prompts from v99
try:
    from prompts_v99 import (
        SYSTEM_PROMPT,
        build_analysis_prompt,
        build_retry_prompt,
        build_core_meaning_prompt,
        build_batch_prompt,
        build_visual_hint_prompt,
        build_paragraph_context_prompt,
    )
    PROMPTS_V99_AVAILABLE = True
except ImportError as e:
    import sys
    logger.warning(
        "\n[HATA] prompts_v99.py bulunamadı veya yüklenemedi.\n"
        "kelime_ogren-v98.py ile aynı dizinde olduğundan emin olun.\n"
        f"Detay: {e}\n"
    )
    sys.exit(1)

# Offline OPUS-MT translator
from offline_translator import OfflineTranslator

# Thread-safe lock for sentence analysis TOML writes
_sentence_analysis_lock = threading.Lock()

from typing import Optional, Any, List, Tuple

# AI Format Motoru entegrasyonu
try:
    from ai_format_engine import AIFormatEngine
    AI_FORMAT_ENGINE_AVAILABLE = True
except ImportError:
    AI_FORMAT_ENGINE_AVAILABLE = False
    class AIFormatEngine:
        """Fallback stub class"""
        def __init__(self):
            pass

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

# wordfreq kütüphanesi - CEFR seviyesi belirleme için Zipf skoru
try:
    from wordfreq import zipf_frequency
    WORDFREQ_AVAILABLE = True
except ImportError:
    WORDFREQ_AVAILABLE = False
    # logger bu noktada henüz tanımlı değil, bu yüzden print kullanılıyor
    print("⚠️ wordfreq kütüphanesi bulunamadı. CEFR seviyesi belirleme devre dışı.")

# spaCy kütüphanesi - Lemma ve POS için (opsiyonel)
try:
    import spacy
    SPACY_AVAILABLE = True
except ImportError:
    SPACY_AVAILABLE = False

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


# --- GEREKLİ EK KÜTÜPHANELER ---
# Groq library check
try:
    from groq import Groq as GroqClient
    GROQ_AVAILABLE = True
    logger.info("✅ Groq kütüphanesi yüklendi")
except ImportError:
    GroqClient = None
    GROQ_AVAILABLE = False
    logger.warning("⚠️ Groq kütüphanesi yüklenemedi. 'pip install groq' ile yükleyin.")

# OpenAI/NVIDIA NIM client
try:
    from openai import OpenAI as NimClient
    NIM_AVAILABLE = True
    logger.info("✅ OpenAI (NVIDIA NIM) kütüphanesi yüklendi")
except ImportError:
    NimClient = None
    NIM_AVAILABLE = False
    logger.warning("⚠️ OpenAI kütüphanesi bulunamadı. 'pip install openai' ile yükleyin.")

try:
    import cohere
    COHERE_AVAILABLE = True
    logger.info("✅ Cohere kütüphanesi yüklendi")
except ImportError:
    cohere = None
    COHERE_AVAILABLE = False
    logger.warning("⚠️ Cohere kütüphanesi yüklenemedi. 'pip install cohere' ile yükleyin.")

# Native Ollama Python kütüphanesi - Cloud API için
try:
    from ollama import Client as OllamaClient
    OLLAMA_LIB_AVAILABLE = True
    logger.info("✅ Ollama Python kütüphanesi yüklendi")
except ImportError:
    OllamaClient = None
    OLLAMA_LIB_AVAILABLE = False
    logger.warning("⚠️ Ollama Python kütüphanesi bulunamadı. 'pip install ollama' ile yükleyin.")

if ZEYREK_AVAILABLE:
    logger.info("✅ Zeyrek kütüphanesi yüklendi")

if SPACY_AVAILABLE:
    logger.info("✅ spaCy kütüphanesi yüklendi")

# tomli/tomllib library check - her iki durumda da tomllib alias'ı oluştur
try:
    import tomllib
    # Eski kod yolları hâlâ "tomli" adını kullanıyor (tomli.load / tomli.TOMLDecodeError).
    # Python 3.11+ tomllib ile aynı API'ye sahip olduğundan alias yeterli.
    tomli = tomllib
    TOMLI_AVAILABLE = True
    logger.info("✅ tomllib kütüphanesi yüklendi (Python 3.11+)")
except ImportError:
    try:
        import tomli
        TOMLI_AVAILABLE = True
        tomllib = tomli  # alias oluştur
        logger.info("✅ tomli kütüphanesi yüklendi")
    except ImportError:
        tomli = None
        tomllib = None
        TOMLI_AVAILABLE = False
        logger.warning("⚠️ tomli kütüphanesi yüklenemedi. 'pip install tomli' ile yükleyin.")

# tomli_w library check
try:
    import tomli_w
    TOMLI_W_AVAILABLE = True
    logger.info("✅ tomli_w kütüphanesi yüklendi")
except ImportError:
    tomli_w = None
    TOMLI_W_AVAILABLE = False
    logger.warning("⚠️ tomli_w kütüphanesi yüklenemedi. 'pip install tomli_w' ile yükleyin.")

# --- VERİ MODELİ (models.py entegre) ---
from dataclasses import dataclass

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
    # HATA 32 DÜZELTMESİ: Cache alanları kaldırıldı - CacheManager kullanılıyor

# Modül seviyesi sabit — LearningStats içinde ve dışında kullanılır
# STATS-3 FIX: _streak ve _last_study_date eklendi (integer değerler, dict değil)
# STATS-5: session_words kaldırıldı (TOML'dan kaldırıldı, kodda saklanmalı)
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


class TTSManager:
    """Sistem TTS komutunu kullanır (espeak Linux, say macOS). Bulunamazsa sessizce döner."""

    def speak(self, text: str) -> bool:
        if not text or not text.strip():
            return False
        import shutil
        import subprocess

        candidates = (
            ["espeak", "-v", "tr", "-s", "150"],
            ["say", "-v", "tr-TR"],
        )
        for command in candidates:
            if shutil.which(command[0]):
                try:
                    subprocess.run(command + [text], check=False, capture_output=True, timeout=30)
                    return True
                except Exception:
                    continue
        return False


# --- GERÇEK YEDEKLEME VE GERİ YÜKLEME ---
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


# --- ÖĞRENME İSTATİSTİKLERİ ---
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

# --- ÖNBELLEK YÖNETİCİSİ (cache_manager.py entegre) ---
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

    def _backup_corrupt_cache(self) -> None:
        """Bozuk cache dosyasını yedekle."""
        try:
            backup = self.cache_file + f".corrupt_{int(time.time())}"
            import shutil
            shutil.copy2(self.cache_file, backup)
            logger.info(f"Bozuk cache yedeklendi: {backup}")
        except OSError:
            pass

    def load_cache(self) -> dict:
        """Geriye dönük uyumluluk alias'ı. Yeni kod _load_from_disk kullanmalı."""
        return self.cache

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

    def get_key(self, key: str) -> Optional[Any]:
        """get() için alias - API tutarsızlığı için"""
        return self.get(key)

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

def extract_sentence_elements_from_analysis(analysis_text) -> dict:
    """
    Cümle öğelerini (eski chunk analizi) analiz metninden çıkarır.
    Dilbilgisi yapısı (özne, nesne, yüklem, tür, zaman) için kullanılır.
    TOML'da "cumle_ogeleri" olarak kaydedilir.

    Args:
        analysis_text: AI analiz metni (TOML formatında)

    Returns:
        List[Dict]: Cümle öğeleri bilgilerini içeren sözlük listesi
    """
    elements = []
    if not analysis_text:
        logger.warning("⚠️ extract_sentence_elements_from_analysis: analysis_text boş!")
        return elements

    import re

    # --- CÜMLE ÖĞELERİ TOML PARSER ---
    # DÜZELTME 5: AI bazen "cumle_ogeleri" bazen "cümle_öğeleri" yazar — her ikisini dene
    toml_array_match = re.search(
        r'(?:c[uü]mle_[oö][gğ]eleri)\s*=\s*\[(.*?)\]',
        analysis_text, re.DOTALL | re.IGNORECASE
    )
    if toml_array_match:
        array_content = toml_array_match.group(1)

        # Her { ... } bloğunu ayrı yakala — alan sırası bağımsız
        obj_blocks = re.findall(r'\{([^}]+)\}', array_content, re.DOTALL)
        for block in obj_blocks:
            t_m  = re.search(r'text\s*=\s*"([^"]*)"', block)
            ty_m = re.search(r'type\s*=\s*"([^"]*)"', block)
            f_m  = re.search(r'function\s*=\s*"([^"]*)"', block)
            tr_m = re.search(r'translation\s*=\s*"([^"]*)"', block)
            if t_m and ty_m and f_m:
                elements.append({
                    'text':        t_m.group(1).strip(),
                    'type':        ty_m.group(1).strip(),
                    'function':    f_m.group(1).strip(),
                    'translation': tr_m.group(1).strip() if tr_m else ''
                })

        if elements:
            logger.info(f"✅ TOML formatından {len(elements)} cümle öğesi ayrıştırıldı.")
            return elements
    
    # AI Format Motoru - [CUMLE_OGELERI_START]...[CUMLE_OGELERI_END]
    new_format_match = re.search(
        r'\[CUMLE_OGELERI_START\](.+?)\[CUMLE_OGELERI_END\]',
        analysis_text, re.DOTALL | re.IGNORECASE
    )
    if new_format_match:
        section = new_format_match.group(1)
        logger.info(f"✅ Yeni CÜMLE ÖĞELERİ formatı bulundu")
        lines = section.split('\n')
        for line in lines:
            line = line.strip()
            if not line.startswith('|'):
                continue
            cols = [c.strip() for c in line.split('|') if c.strip()]
            if len(cols) >= 3 and not any(skip in cols[0].lower() for skip in ['chunk', 'kelime grubu', '---']):
                elements.append({
                    'text': cols[0],
                    'type': cols[1],
                    'function': cols[2] if len(cols) > 2 else "",
                    'translation': cols[3] if len(cols) >= 4 else ""
                })
        if elements:
            logger.info(f"🧩 Yeni formattan {len(elements)} cümle öğesi bulundu")
            return elements
    
    return elements


def extract_chunks_from_analysis(analysis_text) -> list:
    """
    Chunk analizi (yeni format) analiz metninden çıkarır.
    Anlamlı kelime grupları ve Türkçe açıklamalar için kullanılır.
    TOML'da "chunk" olarak kaydedilir.
    Format: Chunk N – metin\nAnlamı: "açıklama"
    
    Args:
        analysis_text: AI analiz metni (TOML formatında)
        
    Returns:
        List[Dict]: Chunk bilgilerini içeren sözlük listesi
    """
    chunks = []
    if not analysis_text:
        logger.warning("⚠️ extract_chunks_from_analysis: analysis_text boş!")
        return chunks
        
    import re
    
    # --- YENİ CHUNK FORMAT PARSER ---
    # Format: Chunk N – metin\nAnlamı: "açıklama"
    new_format_pattern = r'Chunk\s*(\d+)\s*–\s*([^\n]+)\s*\n\s*Anlam[ıi]s[ıi]:\s*"([^"]+)"'
    new_matches = re.findall(new_format_pattern, analysis_text, re.IGNORECASE)
    if new_matches:
        for num, chunk_text, meaning in new_matches:
            chunks.append({
                'chunk': chunk_text.strip(),
                'meaning': meaning.strip(),
                'number': int(num)
            })
        if chunks:
            logger.info(f"✅ Yeni chunk formatından {len(chunks)} chunk ayrıştırıldı.")
            return chunks
    
    # --- CHUNK TOML PARSER ---
    # chunk = [ { text="...", meaning="..." }, ... ]
    toml_array_match = re.search(r'chunk\s*=\s*\[(.*?)\]', analysis_text, re.DOTALL)
    if toml_array_match:
        array_content = toml_array_match.group(1)

        # DÜZELTME 6: Alan sırası bağımsız — her bloğu ayrı parse et
        obj_blocks = re.findall(r'\{([^}]+)\}', array_content, re.DOTALL)
        for block in obj_blocks:
            t_m = re.search(r'text\s*=\s*"([^"]*)"', block)
            m_m = re.search(r'meaning\s*=\s*"([^"]*)"', block)
            if t_m and m_m:
                chunks.append({
                    'chunk': t_m.group(1).strip(),
                    'meaning': m_m.group(1).strip()
                })

        if chunks:
            logger.info(f"✅ TOML formatından {len(chunks)} chunk ayrıştırıldı.")
            return chunks
    
    # AI Format Motoru - [CHUNK_START]...[CHUNK_END] (geriye dönük uyumluluk)
    new_format_match = re.search(
        r'\[CHUNK_START\](.+?)\[CHUNK_END\]',
        analysis_text, re.DOTALL | re.IGNORECASE
    )
    if new_format_match:
        section = new_format_match.group(1)
        logger.info(f"✅ Yeni CHUNK formatı bulundu")
        lines = section.split('\n')
        for line in lines:
            line = line.strip()
            if not line.startswith('|'):
                continue
            cols = [c.strip() for c in line.split('|') if c.strip()]
            if len(cols) >= 3 and not any(skip in cols[0].lower() for skip in ['chunk', 'kelime grubu', '---']):
                chunks.append({
                    'chunk': cols[0],
                    'type': cols[1],
                    'function': cols[2] if len(cols) > 2 else "",
                    'translation': cols[3] if len(cols) >= 4 else ""
                })
        if chunks:
            logger.info(f"🧩 Yeni formattan {len(chunks)} chunk bulundu")
            return chunks
    
    # --- GÜNCELLENMİŞ TOML PARSER ---
    # TOML formatını kontrol et: chunks = [ { number=1, text="...", meaning="..." }, ... ]
    toml_array_match = re.search(r'chunks\s*=\s*\[(.*?)\]', analysis_text, re.DOTALL)
    if toml_array_match:
        array_content = toml_array_match.group(1)

        # DÜZELTME 7: Alan sırası bağımsız — her bloğu ayrı parse et
        obj_blocks = re.findall(r'\{([^}]+)\}', array_content, re.DOTALL)
        for block in obj_blocks:
            n_m = re.search(r'number\s*=\s*(\d+)', block)
            t_m = re.search(r'text\s*=\s*"([^"]*)"', block)
            m_m = re.search(r'meaning\s*=\s*"([^"]*)"', block)
            type_m = re.search(r'type\s*=\s*"([^"]*)"', block)  # YENİ: type alanı
            if t_m and m_m:
                chunk_data = {
                    'chunk':   t_m.group(1).strip(),
                    'meaning': m_m.group(1).strip(),
                    'number':  int(n_m.group(1)) if n_m else len(chunks) + 1
                }
                if type_m:
                    chunk_data['type'] = type_m.group(1).strip()  # YENİ: type ekle
                chunks.append(chunk_data)

        if chunks:
            logger.info(f"✅ TOML formatından {len(chunks)} chunk ayrıştırıldı (type dahil).")
            return chunks
        
    # Eski format desteği (backward compatibility)
    chunk_section_match = re.search(
        r'\[chunks\].*?(?=\[|\Z)',
        analysis_text, re.DOTALL | re.IGNORECASE
    )
    if chunk_section_match:
        section = chunk_section_match.group(0)
        logger.info(f"✅ Chunk section bulundu, uzunluk: {len(section)}")
        lines = section.split('\n')
        for line in lines:
            line = line.strip()
            if not line.startswith('|'):
                continue
                
            # Başlık ve separator satırlarını esnek şekilde atla
            # CHUNK-SORUN-2 DÜZELTMESİ: Sadece tam başlık ifadelerini kontrol et, kısa kelimeleri değil
            line_lower = line.lower()
            if any(skip in line_lower for skip in ['chunk (grup)', 'kelime grubu']):
                continue
                
            cols = [c.strip() for c in line.split('|') if c.strip()]
            if len(cols) < 3:  # En az 3 sütun şartı
                continue
                
            # Separator kontrolü
            if cols[0].replace('-', '').replace(':', '').strip() == '' or cols[0].count('-') >= 3:
                continue
                
            # 3 veya 4 sütunlu yapıları destekle
            translation = cols[3] if len(cols) >= 4 else "Belirtilmemiş"
            chunks.append({
                'chunk': cols[0],
                'type': cols[1],
                'function': cols[2],
                'translation': translation
            })
        logger.info(f"🧩 Toplam {len(chunks)} chunk bulundu")
    else:
        logger.warning("⚠️ '[chunks]' section bulunamadı!")
    
    return chunks


class AnalysisValidator:
    """AI yanıtını doğrulayan validator sınıfı"""
    
    def __init__(
        self,
        original_sentence: str,
        expected_words: list = None,
        root_map: dict = None,
    ):
        self.sentence = original_sentence
        self.sentence_lower = original_sentence.lower()
        self.expected_words = [w.lower() for w in (expected_words or [])]
        self.root_map = root_map or {}
        
        # root_map'in tersini oluştur: {orijinal: kökler}
        self.word_to_roots = {}
        for root, originals in self.root_map.items():
            for orig in originals:
                self.word_to_roots.setdefault(orig, set()).add(root)
    
    def validate(self, response: str) -> object:
        """Yanıtı doğrula ve sonuç döndür"""
        errors = []

        # ZORUNLU: [translation] bölümü kontrolü
        if '[translation]' not in response:
            errors.append("[translation] bölümü eksik")
        else:
            translation_match = re.search(r'\[translation\](.*?)(?=\[|\Z)', response, re.DOTALL)
            if translation_match:
                tr_text = translation_match.group(1)
                turkish_match = re.search(r'(turkish|tr)\s*=\s*"([^"]+)"', tr_text)
                if not turkish_match:
                    errors.append("[translation] bölümünde turkish alanı eksik")
                else:
                    turkish_value = turkish_match.group(2)
                    # İçerik kalite kontrolü - fallback/hata mesajlarını reddet
                    if turkish_value in ("Analiz başarısız", "Analysis failed", "", "Unknown"):
                        errors.append(f"[translation] turkish değeri geçersiz: '{turkish_value}'")

        # ZORUNLU: [grammar] bölümü kontrolü
        if '[grammar]' not in response:
            errors.append("[grammar] bölümü eksik")
        else:
            grammar_match = re.search(r'\[grammar\](.*?)(?=\[|\Z)', response, re.DOTALL)
            if grammar_match:
                gr_text = grammar_match.group(1)
                structure_match = re.search(r'structure\s*=\s*"([^"]+)"', gr_text)
                if not structure_match:
                    errors.append("[grammar] bölümünde structure alanı eksik")
                else:
                    structure_value = structure_match.group(1)
                    if structure_value in ("Unknown", "", "Bilinmiyor"):
                        errors.append(f"[grammar] structure değeri geçersiz: '{structure_value}'")
                
                tense_match = re.search(r'tense\s*=\s*"([^"]+)"', gr_text)
                if not tense_match:
                    errors.append("[grammar] bölümünde tense alanı eksik")
                else:
                    tense_value = tense_match.group(1)
                    if tense_value in ("Unknown", "", "Bilinmiyor"):
                        errors.append(f"[grammar] tense değeri geçersiz: '{tense_value}'")
                
                voice_match = re.search(r'voice\s*=\s*"([^"]+)"', gr_text)
                if not voice_match:
                    errors.append("[grammar] bölümünde voice alanı eksik")
                else:
                    voice_value = voice_match.group(1)
                    if voice_value in ("Unknown", "", "Bilinmiyor"):
                        errors.append(f"[grammar] voice değeri geçersiz: '{voice_value}'")

        # Words doğrulama
        words_errors, missing_words = self._validate_words_complete(response)
        errors.extend(words_errors)

        # Chunk dil doğrulama
        chunks = extract_chunks_from_analysis(response)
        if chunks:
            is_valid, chunk_errors = self._validate_chunks_language(chunks, self.sentence)
            if not is_valid:
                errors.extend(chunk_errors)
        
        # Türkçe kelime denetimi (Zeyrek ile word ve meaning alanları kontrolü - Tek Merkezi Yaklaşım)
        detection_results = self._detect_english_words_in_turkish_translation(response)
        
        # word alanlarında Türkçe kelime tespit edildi (HATA: İngilizce olmalı)
        if detection_results['turkish_in_words']:
            unique_words = list(set(w[0] for w in detection_results['turkish_in_words']))
            errors.append(
                f"word alanlarında Türkçe kelimeler tespit edildi: {', '.join(unique_words)}"
            )
            logger.warning(f"⚠️ word alanlarında Türkçe kelimeler: {unique_words}")
        
        # word meaning alanlarında İngilizce kelime tespit edildi (HATA: Türkçe olmalı)
        if detection_results['english_in_word_meanings']:
            unique_words = list(set(w[0] for w in detection_results['english_in_word_meanings']))
            errors.append(
                f"word meaning alanlarında İngilizce kelimeler tespit edildi: {', '.join(unique_words)}"
            )
            logger.warning(f"⚠️ word meaning alanlarında İngilizce kelimeler: {unique_words}")
        
        # chunk meaning alanlarında İngilizce kelime tespit edildi (HATA: Türkçe olmalı)
        if detection_results['english_in_chunk_meanings']:
            unique_words = list(set(w[0] for w in detection_results['english_in_chunk_meanings']))
            errors.append(
                f"chunk meaning alanlarında İngilizce kelimeler tespit edildi: {', '.join(unique_words)}"
            )
            logger.warning(f"⚠️ chunk meaning alanlarında İngilizce kelimeler: {unique_words}")
        
        from collections import namedtuple
        ValidationResult = namedtuple('ValidationResult', ['is_valid', 'errors', 'missing_words'])
        
        return ValidationResult(
            is_valid=len(errors) == 0,
            errors=errors,
            missing_words=missing_words
        )
    
    def _validate_words_complete(self, response: str) -> tuple:
        """Words dizisinin tam olup olmadığını kontrol et"""
        errors = []
        missing = []
        
        found_words = set(
            m.lower()
            for m in re.findall(r'word\s*=\s*"([^"]+)"', response, re.IGNORECASE)
        )
        
        if not found_words:
            errors.append("words[] listesi tamamen boş")
            return errors, self.expected_words
        
        for expected in self.expected_words:
            if self._is_word_covered(expected, found_words):
                continue
            missing.append(expected)
        
        if missing:
            errors.append(
                f"words[] eksik kelimeler ({len(missing)}): "
                + ", ".join(f'"{w}"' for w in missing[:6])
                + (" ..." if len(missing) > 6 else "")
            )
        
        # Dil kontrolü
        for word in found_words:
            if any(c in 'çğışöüÇĞİŞÖÜ' for c in word):
                errors.append(f"words[].word Türkçe: '{word}'")
        
        # GRAMMER KELIMELERI anlam kontrolü - word ve meaning aynıysa HATA
        GRAMMER_WORDS_CHECK = {'the', 'of', 'as', 'a', 'an', 'in', 'on', 'at', 'to', 'for', 'with', 'and', 'but', 'or', 'from', 'into'}
        # word = "...", meaning = "..." çiftlerini bul
        word_meaning_pairs = re.findall(
            r'\{\s*word\s*=\s*"([^"]+)"[^}]*meaning\s*=\s*"([^"]+)"[^}]*\}',
            response, re.IGNORECASE | re.DOTALL
        )
        for word_val, meaning_val in word_meaning_pairs:
            word_lower = word_val.lower().strip()
            meaning_lower = meaning_val.lower().strip()
            
            # Boş meaning kontrolü
            if not meaning_val or meaning_val.strip() == "":
                errors.append(
                    f"BOŞ meaning hatası: word='{word_val}' meaning='' (Anlam alanı boş bırakılmış!)"
                )
            # Gramer kelimesi kontrolü
            elif word_lower in GRAMMER_WORDS_CHECK and word_lower == meaning_lower:
                errors.append(
                    f"GRAMMER KELIMESI hatasi: word='{word_val}' meaning='{meaning_val}' (BAGLAMDAKI anlami yaz, kelimenin kendisi degil!)"
                )
        
        return errors, missing
    
    def _is_word_covered(self, expected: str, found_words: set) -> bool:
        """Beklenen kelimenin yanıtta karşılığı var mı?"""
        # 1. Tam eşleşme
        if expected in found_words:
            return True

        # 1.5. Bileşik kelime kontrolü (örn: "endowed" → "well-endowed")
        for found in found_words:
            if f"well-{expected}" in found or f"better-{expected}" in found:
                logger.debug(f"  Bileşik kelime eşleşti: '{expected}' ↔ '{found}'")
                return True
            if expected in found and "-" in found:
                logger.debug(f"  Bileşik kelime parçası eşleşti: '{expected}' ↔ '{found}'")
                return True

        # 2. Kök eşleşmesi
        expected_roots = self.word_to_roots.get(expected, {expected})
        for found in found_words:
            found_roots = self.word_to_roots.get(found, {found})
            if expected_roots & found_roots:
                return True

        # 3. Prefix eşleşmesi
        for found in found_words:
            if self._words_match(expected, found):
                return True

        return False
    
    def _words_match(self, expected: str, found: str) -> bool:
        """
        İki kelimenin aynı kökten gelip gelmediğini kontrol eder.
        Kontrol sırası (en güvenilirden en az güvenilire):
        1. Tam eşleşme
        2. spaCy lemma eşleşmesi
        3. root_map üzerinden lemma eşleşmesi
        4. Prefix eşleşmesi (son çare)
        """
        if expected == found:
            return True

        # spaCy lemma karşılaştırması
        if _spacy_helper.available:
            if _spacy_helper.lemmas_match(expected, found):
                logger.debug(
                    f"  spaCy lemma eşleşti: '{expected}' ↔ '{found}' "
                    f"(lemma: '{_spacy_helper.get_lemma(expected)}')"
                )
                return True

        # root_map lemma eşleşmesi
        exp_roots   = self.word_to_roots.get(expected, {expected})
        found_roots = self.word_to_roots.get(found, {found})
        if exp_roots & found_roots:
            return True

        # Prefix eşleşmesi (son çare)
        if len(expected) < 5 or len(found) < 5:
            return False

        prefix_len = 0
        for a, b in zip(expected, found):
            if a == b:
                prefix_len += 1
            else:
                break

        if prefix_len < 5:
            return False

        return (prefix_len / len(expected) >= 0.7 or
                prefix_len / len(found)    >= 0.7)
    
    def _validate_chunks_language(self, chunks, original_sentence):
        """Modül seviyesi merkezi implementasyona delege et."""
        return _validate_chunks_language_impl(
            chunks,
            original_sentence=original_sentence,
        )
    
    def _detect_english_words_in_turkish_translation(self, response: str) -> dict:
        """
        Tüm Türkçe alanları tek bir metodla kontrol et (Tek Merkezi Yaklaşım).
        
        Returns:
            {
                'turkish_in_words': [(word, field)],  # word alanında Türkçe kelime (HATA: İngilizce olmalı)
                'english_in_word_meanings': [(word, field)],  # word meaning alanında İngilizce kelime (HATA: Türkçe olmalı)
                'english_in_chunk_meanings': [(word, field)]  # chunk meaning alanında İngilizce kelime (HATA: Türkçe olmalı)
            }
        """
        results = {
            'turkish_in_words': [],
            'english_in_word_meanings': [],
            'english_in_chunk_meanings': []
        }
        
        # word alanlarında Türkçe kelime tespiti (HATA: İngilizce olmalı)
        word_fields = re.findall(r'word\s*=\s*"([^"]+)"', response, re.IGNORECASE)
        for word in word_fields:
            word_lower = word.lower()
            
            # Zeyrek ile kontrol et (YN-01: merkezi singleton)
            try:
                zeyrek_results = _zeyrek_analyze_word(word)
                if zeyrek_results and zeyrek_results[0] and hasattr(zeyrek_results[0][0], 'lemma'):
                    lemma = zeyrek_results[0][0].lemma
                    # Lemma Türkçe karakter içeriyorsa Türkçe kabul et
                    if lemma and any(c in 'çğışöüÇĞİŞÖÜ' for c in lemma):
                        results['turkish_in_words'].append((word, 'word'))
            except (AttributeError, TypeError, IndexError) as e:
                logger.debug(f"Zeyrek turkish_in_words hatası ({word}): {e}")

        # Tüm meaning alanlarını bul
        all_meanings = re.findall(r'meaning\s*=\s*"([^"]+)"', response, re.IGNORECASE)
        
        # words dizisindeki meaning sayısını bul
        word_meaning_count = len(re.findall(r'word\s*=\s*"[^"]+"\s+meaning\s*=\s*"', response, re.IGNORECASE))
        
        # İlk word_meaning_count tanesi word meaning, geri kalanı chunk meaning
        word_meanings = all_meanings[:word_meaning_count]
        chunk_meanings = all_meanings[word_meaning_count:]

        # chunk meaning alanlarında İngilizce kelime tespiti
        for meaning_text in chunk_meanings:
            words = re.findall(r'\b[a-zA-Z]+\b', meaning_text)
            for word in words:
                word_lower = word.lower()
                
                # Türkçe karakter varsa, kesinlikle Türkçe
                if any(c in 'çğışöüÇĞİŞÖÜ' for c in word):
                    continue
                
                # Zeyrek ile kontrol et (YN-01: merkezi singleton)
                try:
                    zeyrek_results = _zeyrek_analyze_word(word)
                    if zeyrek_results:
                        continue  # Türkçe, geç
                    else:
                        results['english_in_chunk_meanings'].append((word, 'chunk_meaning'))
                except (AttributeError, TypeError) as e:
                    logger.debug(f"Zeyrek chunk_meaning hatası ({word}): {e}")

        return results
    
    def _apply_post_processing(self, response: str) -> str:
        """
        Post-processing rules uygula:
        - Cümle başındaki kelimelerin büyük harfi korunmalı (AI karışmasın diye)
        """
        # Lowercase zorlaması kaldırıldı - AI'nın verdiği orijinal hali korunacak
        return response


class SpacyHelper:
    """
    spaCy işlemlerini merkezi yönetir.
    Lazy loading: ilk kullanımda model yüklenir.
    Model yoksa tüm metodlar güvenli fallback döndürür.
    """

    _instance = None  # Singleton — model bir kez yüklenir
    _lock = threading.Lock()  # Class-level lock for thread-safe singleton

    def __new__(cls):
        if cls._instance is None:
            with cls._lock:
                if cls._instance is None:
                    cls._instance = super().__new__(cls)
                    cls._instance._nlp = None
                    cls._instance._load_attempted = False
        return cls._instance

    def _ensure_loaded(self) -> bool:
        """Model yüklü değilse yükle. Başarı durumunu döndür."""
        if self._nlp is not None:
            return True
        # HATA-O17: Thread-safe double-checked locking
        with self._lock:
            if self._nlp is not None:
                return True
            if self._load_attempted:
                return False

            self._load_attempted = True

            if not SPACY_AVAILABLE:
                return False

            # Model öncelik sırası: küçükten büyüğe
            models = [
                'en_core_web_sm',
                'en_core_web_md',
                'en_core_web_lg',
            ]
            for model_name in models:
                try:
                    self._nlp = spacy.load(model_name)
                    logger.info(f"✅ spaCy model yüklendi: {model_name}")
                    return True
                except OSError:
                    continue

            logger.warning(
                "⚠️ spaCy modeli bulunamadı.\n"
                "  Yüklemek için: "
                "python -m spacy download en_core_web_sm"
            )
            return False

    @property
    def available(self) -> bool:
        return self._ensure_loaded()

    def get_lemma(self, word: str) -> str:
        """
        Kelimenin lemma (sözlük) formunu döndürür.
        Örnekler: "running" → "run", "achieved" → "achieve"
        """
        if not self._ensure_loaded() or not word:
            return word.lower().strip()

        try:
            doc = self._nlp(word.lower().strip())
            if doc and len(doc) > 0:
                lemma = doc[0].lemma_
                if lemma and lemma != '-PRON-':
                    return lemma
        except (AttributeError, IndexError, TypeError) as e:
            logger.debug(f"spaCy lemma hatası '{word}': {e}")

        return word.lower().strip()

    def get_pos(self, word: str, context: str = "") -> str:
        """
        Kelimenin sözcük türünü (POS) döndürür.
        context verilirse cümle içinde daha doğru sonuç alınır.
        """
        if not self._ensure_loaded():
            return "UNKNOWN"

        try:
            text = context if context else word
            doc = self._nlp(text)

            if context:
                for token in doc:
                    if token.text.lower() == word.lower():
                        pos = token.pos_
                        # POS etiketini temizle (sadece standart POS tag'leri)
                        # spaCy: VERB, NOUN, ADJ, ADV, PROPN, DET, etc.
                        return pos
            else:
                if len(doc) > 0:
                    return doc[0].pos_
        except (AttributeError, IndexError, TypeError) as e:
            logger.debug(f"spaCy POS hatası '{word}': {e}")

        return "UNKNOWN"

    def get_content_words(self, sentence: str) -> list:
        """
        Cümleden anlamlı kelimeleri çıkarır.
        Dahil edilenler: NOUN, VERB, ADJ, ADV
        Hariç tutulanlar: stopword, noktalama, zamir, edat, bağlaç
        """
        if not self._ensure_loaded():
            return self._fallback_content_words(sentence)

        try:
            doc = self._nlp(sentence)
            content_pos = {'NOUN', 'VERB', 'ADJ', 'ADV'}
            results = []

            for token in doc:
                if token.is_punct:
                    continue
                if token.is_stop:
                    continue
                if not token.is_alpha:
                    continue
                if token.pos_ not in content_pos:
                    continue
                if len(token.text) < 2:
                    continue

                results.append({
                    'original': token.text,
                    'lemma': token.lemma_,
                    'pos': token.pos_,
                })

            return results

        except (AttributeError, IndexError, TypeError) as e:
            logger.error(f"spaCy content words hatası: {e}")
            return self._fallback_content_words(sentence)

    def get_entities(self, sentence: str) -> list:
        """
        Cümledeki isimli varlıkları (NER) döndürür.
        Özel isim tespiti için kullanılır.
        """
        if not self._ensure_loaded():
            return []

        try:
            doc = self._nlp(sentence)
            return [
                {'text': ent.text, 'label': ent.label_}
                for ent in doc.ents
            ]
        except (AttributeError, IndexError, TypeError) as e:
            logger.debug(f"spaCy NER hatası: {e}")
            return []

    def lemmas_match(self, word1: str, word2: str) -> bool:
        """
        İki kelimenin aynı lemma'ya sahip olup olmadığını kontrol eder.
        Örnek: "raising", "raise" → True
        """
        lemma1 = self.get_lemma(word1)
        lemma2 = self.get_lemma(word2)
        return lemma1 == lemma2 and bool(lemma1)

    def _fallback_content_words(self, sentence: str) -> list:
        """spaCy yoksa basit stopword filtresi."""
        STOP = frozenset({
            'the','a','an','of','in','on','at','for','and','but','or',
            'to','as','if','by','with','from','that','this','is','are',
            'was','were','be','been','have','has','had','not','its',
            'his','her','their','our','your','my','will','would',
            'could','should','may','might','must','just','also',
        })
        results = []
        for word in sentence.split():
            clean = word.strip('.,!?;:"\'()[]{}').lower()
            if clean and clean not in STOP and len(clean) >= 2 and clean.isalpha():
                results.append({
                    'original': word.strip('.,!?;:"\'()[]{}'),
                    'lemma': clean,
                    'pos': 'UNKNOWN',
                })
        return results


# Global singleton
_spacy_helper = SpacyHelper()


class AIAssistant:
    """AI asistanı Groq, Cohere ve Ollama Cloud API ile kelime analizleri yapar"""
    def __init__(self, api_key=None):
        self.groq_client = None
        self.cohere_client = None
        self.ollama_client = None
        self.nim_client = None
        self.api_key = api_key
        self.last_request_time = 0
        self.request_delay = 2  # Ollama rate limiting için artırıldı
        self.format_engine = AIFormatEngine()  # AI Format Motoru

        # ✅ Varsayılan: Ollama Cloud (TOML'dan okunur)
        self.client_preference = "ollama"
        self.provider = self.client_preference  # "ollama", "cohere" veya "groq"

        self.active_client_for_last_request = None

        # ✅ Harici dosyadan API key'leri ve ayarları yükle
        self.api_keys = self.load_api_keys()

        # ✅ API key'leri temizle (data/user/api_keys.toml'dan okunur)
        self.groq_api_key = self.api_keys.get("groq", "").strip()
        self.cohere_api_key = self.api_keys.get("cohere", "").strip()
        self.ollama_api_key = self.api_keys.get("ollama_key", "").strip()
        self.nim_api_key = self.api_keys.get("nim", "").strip()

        # ✅ Model ve parametre ayarları — dosyadan oku, yoksa default
        self.groq_model = self.api_keys.get("groq_model", "").strip() or "llama-3.1-8b-instant"
        self.cohere_model = self.api_keys.get("cohere_model", "command-a-03-2025").strip()
        self.ollama_model = self.api_keys.get("ollama_model", "").strip()
        self.nim_model = self.api_keys.get("nim_model", "").strip() or "meta/llama-3.1-8b-instruct"
        self.max_tokens   = int(self.api_keys.get("max_tokens", 2048))
        self.temperature  = float(self.api_keys.get("temperature", 0.3))

        logger.info(f"🔑 Groq key: {'✅ tanımlı' if self.groq_api_key else '❌ BOŞ'}")
        logger.info(f"🔑 Ollama key: {'✅ tanımlı' if self.ollama_api_key else '❌ BOŞ'}")
        logger.info(f"🔑 Cohere key: {'✅ tanımlı' if self.cohere_api_key else '❌ BOŞ'}")
        logger.info(f"🔑 NIM key: {'✅ tanımlı' if self.nim_api_key else '❌ BOŞ'}")
        logger.info(f"📋 Groq model: {self.groq_model}  |  Ollama model: {self.ollama_model}  |  Cohere model: {self.cohere_model}  |  NIM model: {self.nim_model}")
        logger.info(f"⚙️  max_tokens={self.max_tokens}  temperature={self.temperature}")
        self._init_groq_client()
        self._init_cohere_client()
        self._init_ollama_client()
        self._init_nim_client()
        
        # ✅ Sağlayıcı-model uyumluluğu kontrolü (client başlatma SONRA)
        self._validate_provider_model_compatibility()
        
        # ✅ Sağlayıcı kontrolü
        available_clients = []
        if self.groq_client:
            available_clients.append("Groq")
        if self.cohere_client:
            available_clients.append("Cohere")
        if self.ollama_client:
            available_clients.append("Ollama")
        if self.nim_client:
            available_clients.append("NVIDIA NIM")

        if available_clients:
            logger.info(f"✅ Hazır AI sağlayıcılar: {', '.join(available_clients)}")

            # Otomatik geçiş
            if self.client_preference == "ollama" and not self.ollama_client:
                if self.groq_client:
                    self.client_preference = "groq"
                    self.provider = "groq"  # senkronize et
                    logger.info("🔄 Ollama hazır değil, Groq'a otomatik geçildi")
                elif self.cohere_client:
                    self.client_preference = "cohere"
                    self.provider = "cohere"  # senkronize et
                    logger.info("🔄 Ollama hazır değil, Cohere'ye otomatik geçildi")
                elif self.nim_client:
                    self.client_preference = "nim"
                    self.provider = "nim"  # senkronize et
                    logger.info("🔄 Ollama hazır değil, NVIDIA NIM'e otomatik geçildi")
            elif self.client_preference == "cohere" and not self.cohere_client:
                if self.groq_client:
                    self.client_preference = "groq"
                    self.provider = "groq"  # senkronize et
                    logger.info("🔄 Cohere hazır değil, Groq'a otomatik geçildi")
                elif self.ollama_client:
                    self.client_preference = "ollama"
                    self.provider = "ollama"  # senkronize et
                    logger.info("🔄 Cohere hazır değil, Ollama'ya otomatik geçildi")
            elif self.client_preference == "groq" and not self.groq_client:
                if self.cohere_client:
                    self.client_preference = "cohere"
                    self.provider = "cohere"  # senkronize et
                    logger.info("🔄 Groq hazır değil, Cohere'ye otomatik geçildi")
                elif self.ollama_client:
                    self.client_preference = "ollama"
                    self.provider = "ollama"  # senkronize et
                    logger.info("🔄 Groq hazır değil, Ollama'ya otomatik geçildi")
                elif self.nim_client:
                    self.client_preference = "nim"
                    self.provider = "nim"  # senkronize et
                    logger.info("🔄 Groq hazır değil, NVIDIA NIM'e otomatik geçildi")

            logger.info(f"📝 Aktif sağlayıcı: {self.client_preference.upper()}")

            if self.client_preference == "groq":
                logger.info(f"🔧 Groq Model: {self.groq_model}")
            elif self.client_preference == "cohere":
                logger.info(f"🔧 Cohere Model: {self.cohere_model}")
            elif self.client_preference == "ollama":
                logger.info(f"🔧 Ollama Model: {self.ollama_model}")
            elif self.client_preference == "nim":
                logger.info(f"🔧 NIM Model: {self.nim_model}")
        else:
            logger.error("❌ Hiçbir AI sağlayıcı başlatılamadı!")

    def has_available_provider(self) -> bool:
        """En az bir AI sağlayıcısı hazır mı? (Çevrimdışı mod kontrolü için)"""
        return bool(
            getattr(self, "groq_client", None)
            or getattr(self, "cohere_client", None)
            or getattr(self, "ollama_client", None)
            or getattr(self, "nim_client", None)
        )

    def _validate_provider_model_compatibility(self) -> bool:
        """Sağlayıcı ve model uyumluluğunu kontrol et - sabit modeller"""
        if self.client_preference == "ollama" and not self.ollama_client:
            if self.cohere_client:
                self.client_preference = "cohere"
                self.provider = "cohere"  # senkronize et
                logger.info("🔄 Ollama hazır değil, Cohere'ye otomatik geçildi")
                return True
        elif self.client_preference == "cohere" and not self.cohere_client:
            if self.ollama_client:
                self.client_preference = "ollama"
                self.provider = "ollama"  # senkronize et
                logger.info("🔄 Cohere hazır değil, Ollama'ya otomatik geçildi")
                return True
        elif self.client_preference == "groq" and not self.groq_client:
            if self.ollama_client:
                self.client_preference = "ollama"
                self.provider = "ollama"
                logger.info("🔄 Groq hazır değil, Ollama'ya otomatik geçildi")
                return True
            if self.cohere_client:
                self.client_preference = "cohere"
                self.provider = "cohere"
                logger.info("🔄 Groq hazır değil, Cohere'ye otomatik geçildi")
                return True
            if self.nim_client:
                self.client_preference = "nim"
                self.provider = "nim"
                logger.info("🔄 Groq hazır değil, NVIDIA NIM'e otomatik geçildi")
                return True
        elif self.client_preference == "nim" and not self.nim_client:
            if self.ollama_client:
                self.client_preference = "ollama"
                self.provider = "ollama"
                logger.info("🔄 NIM hazır değil, Ollama'ya otomatik geçildi")
                return True
            if self.groq_client:
                self.client_preference = "groq"
                self.provider = "groq"
                logger.info("🔄 NIM hazır değil, Groq'a otomatik geçildi")
                return True
            if self.cohere_client:
                self.client_preference = "cohere"
                self.provider = "cohere"
                logger.info("🔄 NIM hazır değil, Cohere'ye otomatik geçildi")
                return True

        # Model sabitlendiği için ek kontrol gerekmiyor
        # Ollama: TOML'dan okunur (api_keys.toml)
        # Cohere: command-a-03-2025
        return True

    def validate_chunks_language(self, chunks, original_sentence):
        """Modül seviyesi merkezi implementasyona delege et."""
        return _validate_chunks_language_impl(
            chunks,
            original_sentence=original_sentence,
        )

    def _validate_chunks_language(self, chunks, original_sentence):
        """_build_retry_prompt uyumluluğu için alias."""
        return self.validate_chunks_language(chunks, original_sentence)

    def load_api_keys(self) -> dict:
        """data/user/api_keys.toml dosyasından API key ve model ayarlarını yükle.
        
        JSON-TOML: Sadece TOML formatı kullanılır, JSON desteği kaldırıldı.
        
        TOML formatı:
        [groq]
        api_key = "..."
        model = "..."

        [cohere]
        api_key = "..."
        model = "..."

        [ollama]
        api_key = "..."
        model = "..."

        [nim]
        api_key = "..."
        model = "meta/llama-3.1-8b-instruct"

        [settings]
        max_tokens = 4096
        temperature = 0.2
        """
        # JSON-TOML: Sadece TOML kullanılır
        toml_path = data_path("api_keys.toml")
        
        try:
            if os.path.exists(toml_path):
                try:
                    import tomllib
                except ImportError:
                    try:
                        import tomli as tomllib
                    except ImportError:
                        logger.error(
                            "TOML okuyucu bulunamadı. "
                            "Python 3.11+ kullanın veya: pip install tomli"
                        )
                        return {}
                with open(toml_path, "rb") as f:
                    toml_data = tomllib.load(f)
                
                # TOML'dan API keys formatına çevir
                api_keys = {
                    "groq": toml_data.get("groq", {}).get("api_key", ""),
                    "groq_model": toml_data.get("groq", {}).get("model", ""),
                    "cohere": toml_data.get("cohere", {}).get("api_key", ""),
                    "ollama_key": toml_data.get("ollama", {}).get("api_key", ""),
                    "cohere_model": toml_data.get("cohere", {}).get("model", "command-a-03-2025"),
                    "ollama_model": toml_data.get("ollama", {}).get("model", "").strip(),
                    "nim": toml_data.get("nim", {}).get("api_key", ""),
                    "nim_model": toml_data.get("nim", {}).get("model", ""),
                    "max_tokens": toml_data.get("settings", {}).get("max_tokens", 2048),
                    "temperature": toml_data.get("settings", {}).get("temperature", 0.3)
                }
                logger.info(f"✅ API key dosyası yüklendi (TOML): {toml_path}")
                return api_keys
            else:
                # Dosya yoksa TOML şablon oluştur
                template = """# API Keys ve AI Ayarları
# TOML formatı

[groq]
api_key = ""
model = "llama-3.1-8b-instant"

[cohere]
api_key = ""
model = "command-a-03-2025"

[ollama]
api_key = ""
model = "glm-5.3-flash:cloud"

[nim]
api_key = ""
model = "meta/llama-3.1-8b-instruct"

[settings]
max_tokens = 2048
temperature = 0.3
"""
                os.makedirs(os.path.dirname(toml_path), exist_ok=True)
                with open(toml_path, "w", encoding="utf-8") as f:
                    f.write(template)
                logger.warning(
                    f"⚠️ API key dosyası bulunamadı, TOML şablonu oluşturuldu: {toml_path}\n"
                    "  Lütfen 'data/user/api_keys.toml' dosyasına key'lerinizi girin."
                )
                return {}
        except (OSError, PermissionError) as e:
            logger.error(f"❌ API key dosyası erişim hatası: {e}")
            return {}
        except (tomli.TOMLDecodeError, ValueError, TypeError) as e:
            logger.error(f"❌ API key'leri yüklenemedi (parse hatası): {e}", exc_info=True)
            return {}

    def save_api_keys(self, api_keys: dict) -> bool:
        """API key'leri data/user/api_keys.toml dosyasına kaydet.
        
        JSON-TOML: Sadece TOML formatı kullanılır, JSON desteği kaldırıldı.
        
        Args:
            api_keys: Kaydedilecek API key'ler ve ayarlar
            
        Returns:
            True → başarıyla kaydedildi
            False → hata oluştu
        """
        toml_path = data_path("api_keys.toml")
        try:
            import tomli_w
            os.makedirs(os.path.dirname(toml_path), exist_ok=True)
            
            # API keys formatından TOML formatına çevir
            toml_data = {
                "groq": {
                    "api_key": api_keys.get("groq", ""),
                    "model": api_keys.get("groq_model", "").strip() or "llama-3.1-8b-instant"
                },
                "cohere": {
                    "api_key": api_keys.get("cohere", ""),
                    "model": api_keys.get("cohere_model", "command-a-03-2025")
                },
                "ollama": {
                    "api_key": api_keys.get("ollama_key", ""),
                    "model": api_keys.get("ollama_model", "").strip()
                },
                "nim": {
                    "api_key": api_keys.get("nim", ""),
                    "model": api_keys.get("nim_model", "").strip() or "meta/llama-3.1-8b-instruct"
                },
                "settings": {
                    "max_tokens": api_keys.get("max_tokens", 2048),
                    "temperature": api_keys.get("temperature", 0.3)
                }
            }
            
            with open(toml_path, "wb") as f:
                tomli_w.dump(toml_data, f)
            logger.info(f"✅ API key'leri kaydedildi (TOML): {toml_path}")
            return True
        except (OSError, PermissionError) as e:
            logger.error(f"❌ API key dosyası yazma hatası: {e}")
            return False
        except (tomli.TOMLDecodeError, ValueError, TypeError) as e:
            logger.error(f"❌ API key'leri kaydedilemedi (parse hatası): {e}", exc_info=True)
            return False

    def _init_groq_client(self) -> None:
        try:
            if not self.groq_api_key:
                logger.warning("⚠️ Groq API key tanımlanmamış")
                return

            if not GROQ_AVAILABLE:
                logger.warning("⚠️ Groq kütüphanesi yüklü değil")
                return

            cleaned_key = self.groq_api_key.strip()
            if len(cleaned_key) < 30:
                logger.warning(f"⚠️ Groq key çok kısa: {len(cleaned_key)} karakter")

            self.groq_client = GroqClient(api_key=cleaned_key)
            logger.info(f"✅ Groq client hazır - Model: {self.groq_model}")
        except (ImportError, ConnectionError, ValueError) as e:
            logger.error(f"Groq API başlatma hatası: {type(e).__name__}: {e}")
            self.groq_client = None

    def _init_cohere_client(self) -> None:
        try:
            if not self.cohere_api_key:
                logger.warning("⚠️ Cohere API key tanımlanmamış")
                return
            
            # ✅ DÜZELTME: Key temizleme eklendi
            cleaned_key = self.cohere_api_key.strip()
            if len(cleaned_key) < 30:
                logger.warning(f"⚠️ Cohere key çok kısa: {len(cleaned_key)} karakter")
            
            self.cohere_client = cohere.Client(cleaned_key)
            logger.info(f"✅ Cohere client hazır - Model: {self.cohere_model}")
        except (ImportError, ConnectionError, ValueError) as e:
            logger.error(f"Cohere API başlatma hatası: {e}", exc_info=True)
            self.cohere_client = None

    def _init_nim_client(self) -> None:
        """NVIDIA NIM client - OpenAI API uyumlu"""
        try:
            if not self.nim_api_key:
                logger.warning("⚠️ NVIDIA NIM API key tanımlanmamış")
                return

            if not NIM_AVAILABLE:
                logger.warning("⚠️ OpenAI kütüphanesi yüklü değil")
                return

            cleaned_key = self.nim_api_key.strip()
            if len(cleaned_key) < 10:
                logger.warning(f"⚠️ NIM key çok kısa: {len(cleaned_key)} karakter")

            # NVIDIA NIM, OpenAI uyumlu endpoint kullanır
            # Varsayılan endpoint: https://integrate.api.nvidia.com/v1
            self.nim_client = NimClient(
                api_key=cleaned_key,
                base_url="https://integrate.api.nvidia.com/v1"
            )
            logger.info(f"✅ NVIDIA NIM client hazır - Model: {self.nim_model}")
        except (ImportError, ConnectionError, ValueError) as e:
            logger.error(f"NIM API başlatma hatası: {type(e).__name__}: {e}")
            self.nim_client = None

    def set_api_key(self, api_key: str, provider: str = None) -> bool:
        """API key'i güncelle ve ilgili client'ı yeniden başlat.

        Args:
            api_key:  Yeni API key (boş string reddedilir)
            provider: 'ollama' | 'cohere' — None ise client_preference kullanılır

        Returns:
            True  → client başarıyla başlatıldı
            False → geçersiz key veya başlatma hatası
        """
        if not api_key or not api_key.strip():
            logger.warning("set_api_key: boş key reddedildi")
            return False

        provider = (provider or self.client_preference or 'ollama').lower()

        try:
            if provider == 'ollama':
                self.ollama_api_key = api_key.strip()
                self._init_ollama_client()
                ok = self.ollama_client is not None

            elif provider == 'cohere':
                self.cohere_api_key = api_key.strip()
                self._init_cohere_client()
                ok = self.cohere_client is not None

            elif provider == 'groq':
                self.groq_api_key = api_key.strip()
                self._init_groq_client()
                ok = self.groq_client is not None

            elif provider == 'nim':
                self.nim_api_key = api_key.strip()
                self._init_nim_client()
                ok = self.nim_client is not None

            else:
                logger.error(f"set_api_key: bilinmeyen provider '{provider}'")
                return False

            level = logging.INFO if ok else logging.WARNING
            logger.log(level,
                       f"{'✅' if ok else '⚠️'} set_api_key "
                       f"provider={provider} ok={ok}")
            return ok

        except (ValueError, TypeError, AttributeError) as e:
            logger.error(f"set_api_key hatası: {e}", exc_info=True)
            return False

    # Ollama Cloud'un emekliye ayırdığı modeller ve yerine geçen modeller.
    # Kaynak: API'nin 410 Gone yanıtları (örn. "cogito-2.1:671b was retired...").
    OLLAMA_RETIRED_MODEL_REPLACEMENTS = {
        "cogito-2.1:671b-cloud": "glm-5.3-flash:cloud",
        "cogito-2.1:671b": "glm-5.3-flash:cloud",
    }

    @staticmethod
    def _normalize_model_name(name: str) -> str:
        """Model adlarını karşılaştırma için normalize eder.

        Ollama Cloud modelleri ':cloud' / '-cloud' ekleriyle yazılır; API hata
        metninde bu ek genellikle düşer, bu yüzden eki yok sayarız.
        """
        normalized = (name or "").strip().lower()
        for suffix in (":cloud", "-cloud"):
            if normalized.endswith(suffix):
                normalized = normalized[: -len(suffix)]
        return normalized

    @classmethod
    def _parse_retired_ollama_model(cls, error_text: str) -> str:
        """Hata metninden emekliye ayrılmış Ollama model adını çıkarır."""
        for model in cls.OLLAMA_RETIRED_MODEL_REPLACEMENTS:
            if model in error_text:
                return model
        match = re.search(r"([A-Za-z0-9_.:-]+:\S+) was retired", error_text)
        if match:
            return match.group(1)
        return ""

    def _migrate_retired_ollama_model(self, exc) -> bool:
        """Emekliye ayrılmış Ollama modelini güncel modelle değiştirir ve kalıcı kaydeder.

        Args:
            exc: API'ın döndürdüğü hata nesnesi (status 410/404 veya 'retired' içeren mesaj)

        Returns:
            True  → model değiştirildi, istek yeni modelle tekrarlanabilir
            False → bu hata model emekliliği değil, işlem yapılmadı
        """
        try:
            status_code = getattr(exc, "status_code", None)
            error_text = str(getattr(exc, "error", None) or exc)
            if status_code not in (410, 404) and "retired" not in error_text.lower():
                return False

            retired_model = self._parse_retired_ollama_model(error_text)
            if not retired_model:
                return False

            # Önce bilinen eşleşme, yoksa API'nin önerdiği model ("Try X.")
            replacement = self.OLLAMA_RETIRED_MODEL_REPLACEMENTS.get(retired_model)
            if not replacement:
                replacement = self._resolve_model_replacement("ollama", exc)
            if not replacement:
                logger.warning(
                    f"⚠️ Ollama modeli emekliye ayrılmış: {retired_model} "
                    f"(örnek yok, elle güncelleyin)"
                )
                return False

            current = self._normalize_model_name(self.ollama_model)
            retired_norm = self._normalize_model_name(retired_model)
            replacement_norm = self._normalize_model_name(replacement)
            if current and current not in (retired_norm, replacement_norm):
                return False

            logger.warning(
                f"♻️ Ollama modeli emekliye ayrılmış: {retired_model} → {replacement}"
            )
            self.ollama_model = replacement

            # Kalıcı kaydet — bir daha aynı hatayla karşılaşılmasın
            try:
                self.api_keys = self.load_api_keys()
                self.api_keys["ollama_model"] = replacement
                self.save_api_keys(self.api_keys)
            except (OSError, ValueError, TypeError) as e:
                logger.error(f"Yeni Ollama modeli kaydedilemedi: {e}", exc_info=True)
            return True
        except (AttributeError, TypeError, ValueError) as e:
            logger.error(f"Ollama model geçişi analiz hatası: {e}", exc_info=True)
            return False

    def _init_ollama_client(self) -> None:
        """Ollama Cloud API client initialization - native ollama kütüphanesi kullanır"""
        try:
            if not self.ollama_api_key:
                logger.warning("⚠️ Ollama API key tanımlanmamış")
                return
            
            if OLLAMA_LIB_AVAILABLE and OllamaClient:
                # ✅ Native ollama Python kütüphanesi ile Cloud API
                self.ollama_client = OllamaClient(
                    host="https://ollama.com",
                    headers={"Authorization": "Bearer " + self.ollama_api_key}
                )
                logger.info(f"✅ Ollama Cloud client hazır (native lib) - Model: {self.ollama_model}")
            else:
                # Fallback: HTTP API dict
                logger.warning("⚠️ Native ollama kütüphanesi yok, HTTP fallback kullanılıyor")
                self.ollama_client = {
                    "api_key": self.ollama_api_key,
                    "host": "https://ollama.com",
                    "mode": "cloud_http"
                }
                logger.info(f"✅ Ollama Cloud client hazır (HTTP fallback) - Model: {self.ollama_model}")
        except (ImportError, ConnectionError, ValueError) as e:
            logger.error(f"Ollama API başlatma hatası: {e}", exc_info=True)
            self.ollama_client = None

    # Sağlayıcı yedekleme sırası: aktif sağlayıcı yok/başarısız olursa bu sıra denenir
    PROVIDER_FALLBACK_ORDER = ("ollama", "cohere", "groq", "nim")

    # Model adı → api_keys.toml anahtarı
    PROVIDER_MODEL_KEYS = {
        "ollama": "ollama_model",
        "groq": "groq_model",
        "nim": "nim_model",
        "cohere": "cohere_model",
    }

    @staticmethod
    def _is_ai_error_response(response) -> bool:
        """AI'dan hata metni mi geldi (gerçek analiz değil)?"""
        if not response or not isinstance(response, str):
            return False
        text = response.strip()
        return (
            text.startswith("❌")
            or text.startswith("AI isteği")
            or "sağlayıcısı desteklenmiyor" in text
            or "client aktif değil" in text
        )

    @staticmethod
    def _is_model_error(exc) -> bool:
        """Hata, model adından kaynaklanıyor mu (404/410/model_not_found)?"""
        status_code = getattr(exc, "status_code", None)
        text = str(exc).lower()
        return (
            status_code in (404, 410)
            or "model_not_found" in text
            or "does not exist" in text
            or "was retired" in text
            or "no such model" in text
            or "error code: 404" in text
            or "error code: 410" in text
        )
        # 402 (payment/credits required) → model hatası değil, kredi/abonman sorunu


    def _persist_provider_model(self, provider: str, model: str) -> None:
        """Seçilen modeli api_keys.toml dosyasına kalıcı olarak yazar."""
        key = self.PROVIDER_MODEL_KEYS.get(provider)
        if not key or not model:
            return
        try:
            self.api_keys = self.load_api_keys()
            self.api_keys[key] = model
            self.save_api_keys(self.api_keys)
            logger.info(f"💾 {provider.upper()} modeli kaydedildi: {model}")
        except (OSError, ValueError, TypeError) as e:
            logger.error(f"{provider.upper()} modeli kaydedilemedi: {e}", exc_info=True)

    @staticmethod
    def _extract_model_ids(models) -> list:
        """OpenAI/Groq uyumlu model listesi çıktısından model kimliklerini toplar."""
        ids = []
        data = getattr(models, "data", None)
        if data is None and isinstance(models, dict):
            data = models.get("data")
        for item in data or []:
            model_id = getattr(item, "id", None)
            if model_id is None and isinstance(item, dict):
                model_id = item.get("id")
            if model_id:
                ids.append(str(model_id))
        return ids

    # Sohbet dışı modeller (görsel/ses/embedding) otomatik seçilmez
    NON_CHAT_MODEL_MARKERS = (
        "whisper", "guard", "moderation", "embed", "tts", "speech",
        "audio", "whisper-large", "distil-whisper",
    )

    @classmethod
    def _filter_chat_models(cls, model_ids: list) -> list:
        """Sadece sohbet (chat) için uygun model kimliklerini bırakır."""
        return [
            model_id for model_id in model_ids
            if not any(marker in model_id.lower() for marker in cls.NON_CHAT_MODEL_MARKERS)
        ]

    def _discover_groq_model(self) -> str:
        """Groq hesabında kullanılabilir bir sohbet modeli bulur."""
        if not self.groq_client:
            return ""
        try:
            ids = self._extract_model_ids(self.groq_client.models.list())
        except Exception as e:
            logger.error(f"Groq model listesi alınamadı: {e}", exc_info=True)
            return ""
        ids = self._filter_chat_models(ids)
        if not ids:
            return ""
        for preferred in ("llama-3.1-8b-instant", "llama-3.3-70b-versatile", "llama3-8b-8192"):
            for model_id in ids:
                if preferred in model_id:
                    return model_id
        llama_ids = [m for m in ids if "llama" in m.lower()]
        return (llama_ids or ids)[0]

    def _discover_nim_model(self) -> str:
        """NVIDIA NIM'de kullanılabilir bir model bulur."""
        if not self.nim_client:
            return ""
        try:
            ids = self._extract_model_ids(self.nim_client.models.list())
        except Exception as e:
            logger.error(f"NIM model listesi alınamadı: {e}", exc_info=True)
            return ""
        ids = self._filter_chat_models(ids)
        if not ids:
            return ""
        for keyword in ("nemotron", "llama-3.3", "llama-3.1", "llama", "instruct"):
            for model_id in ids:
                if keyword in model_id.lower():
                    return model_id
        return ids[0]

    def _discover_ollama_model(self) -> str:
        """Ollama Cloud'da kullanılabilir bir model bulur."""
        client = self.ollama_client
        if not client:
            return ""
        try:
            if isinstance(client, dict):
                return ""
            listing = client.list()
            models = getattr(listing, "models", None)
            if models is None and isinstance(listing, dict):
                models = listing.get("models")
            ids = []
            for item in models or []:
                model_id = getattr(item, "model", None) or getattr(item, "name", None)
                if model_id is None and isinstance(item, dict):
                    model_id = item.get("model") or item.get("name")
                if model_id:
                    ids.append(str(model_id))
            if not ids:
                return ""
            cloud_ids = [m for m in ids if "cloud" in m.lower()]
            return (cloud_ids or ids)[0]
        except Exception as e:
            logger.debug(f"Ollama model listesi alınamadı: {e}")
            return ""

    def _resolve_model_replacement(self, provider: str, exc) -> str:
        """Model hatasına göre çalışan yeni bir model adı çözer."""
        error_text = str(getattr(exc, "error", None) or exc)

        if provider == "ollama":
            # API'nin önerdiği modeli kullan: "... Try glm-5.3-flash:cloud."
            match = re.search(r"[Tt]ry\s+([A-Za-z0-9_.:/-]+)", error_text)
            if match:
                suggested = match.group(1).strip().rstrip(".,")
                if suggested and suggested != self.ollama_model:
                    return suggested
            retired = self._parse_retired_ollama_model(error_text)
            replacement = self.OLLAMA_RETIRED_MODEL_REPLACEMENTS.get(retired)
            if replacement:
                return replacement
            return self._discover_ollama_model()

        if provider == "groq":
            return self._discover_groq_model()

        if provider == "nim":
            return self._discover_nim_model()

        return ""

    def _provider_client(self, provider: str):
        """Sağlayıcı adına karşılık gelen client nesnesini döndürür."""
        return {
            "ollama": self.ollama_client,
            "cohere": self.cohere_client,
            "groq": self.groq_client,
            "nim": self.nim_client,
        }.get(provider)

    def _provider_request_order(self) -> list:
        """Client'ı hazır sağlayıcıları sıralı döndürür; aktif sağlayıcı başa alınır."""
        order = [
            provider for provider in self.PROVIDER_FALLBACK_ORDER
            if self._provider_client(provider)
        ]
        preference = (self.client_preference or "").lower()
        if preference in order:
            order.remove(preference)
            order.insert(0, preference)
        return order

    def _dispatch_provider_request(
        self, provider, prompt, max_tokens, temperature, timeout, system
    ):
        """İlgili sağlayıcının istek metodunu çağırır."""
        if provider == "ollama":
            return self._make_ollama_request(prompt, max_tokens, temperature, timeout, system)
        if provider == "cohere":
            return self._make_cohere_request(prompt, max_tokens, temperature, timeout, system)
        if provider == "groq":
            return self._make_groq_request(prompt, max_tokens, temperature, timeout, system)
        if provider == "nim":
            return self._make_nim_request(prompt, max_tokens, temperature, timeout, system)
        return None

    def make_request(self, prompt, max_tokens=None, temperature=None, timeout=None, system=None) -> str:
        """AI isteği gönderir; aktif sağlayıcı yoksa veya hata verirse
        hazır diğer sağlayıcılara otomatik olarak yedeklenir."""
        if not self.client_preference:
            return "AI sağlayıcısı seçilmemiş."

        # Desteklenmeyen provider → erken dön, try bloğuna girme
        if self.client_preference not in ('ollama', 'cohere', 'groq', 'nim'):
            return (
                f"{self.client_preference.upper()} sağlayıcısı desteklenmiyor. "
                "Sadece Ollama, Cohere, Groq ve NVIDIA NIM kullanın."
            )

        requested_provider = (self.client_preference or "").lower()

        # Aktif sağlayıcı yoksa bile hazır diğer sağlayıcılar denenir
        candidates = self._provider_request_order()
        if not candidates:
            return (
                f"❌ {requested_provider.upper() or 'AI'} client aktif değil ve "
                "yedeklenebilecek başka sağlayıcı da yok. "
                "Lütfen en az bir API key girin."
            )
        if requested_provider not in candidates:
            logger.warning(
                f"⚠️ {requested_provider.upper()} client'ı hazır değil, "
                f"yedek sağlayıcılar deneniyor: {', '.join(candidates)}"
            )

        max_tokens = max_tokens if max_tokens is not None else self.max_tokens
        temperature = temperature if temperature is not None else self.temperature

        elapsed = time.time() - self.last_request_time
        if elapsed < self.request_delay:
            time.sleep(self.request_delay - elapsed)
        self.last_request_time = time.time()

        last_error = ""
        for provider in candidates:
            if provider != requested_provider:
                logger.warning(
                    f"🔄 {requested_provider.upper()} devre dışı, {provider.upper()} deneniyor"
                )
                self.client_preference = provider
                self.provider = provider
                requested_provider = provider

            try:
                response = self._dispatch_provider_request(
                    provider, prompt, max_tokens, temperature, timeout, system
                )
            except requests.exceptions.Timeout as e:
                logger.error(f"make_request timeout [{provider}]: {e}", exc_info=True)
                last_error = f"AI isteği zaman aşımı ({provider.upper()}): {e}"
                continue
            except requests.exceptions.ConnectionError as e:
                logger.error(f"make_request connection error [{provider}]: {e}", exc_info=True)
                last_error = f"AI isteği bağlantı hatası ({provider.upper()}): {e}"
                continue
            except requests.exceptions.HTTPError as e:
                logger.error(f"make_request HTTP error [{provider}]: {e}", exc_info=True)
                last_error = f"AI isteği HTTP hatası ({provider.upper()}): {e}"
                continue
            except (ValueError, AttributeError, TypeError) as e:
                logger.error(f"make_request hatası [{provider}]: {e}", exc_info=True)
                last_error = f"AI isteği başarısız ({provider.upper()}): {e}"
                continue
            except Exception as e:
                # Sağlayıcı SDK hataları (openai.APIStatusError, groq.NotFoundError,
                # ollama.ResponseError vb.) de yedek sağlayıcıya geçişi tetiklemeli.
                logger.error(f"make_request sağlayıcı hatası [{provider}]: {e}", exc_info=True)
                last_error = f"AI isteği başarısız ({provider.upper()}): {e}"
                continue

            if response and str(response).strip():
                return response

            last_error = f"❌ {provider.upper()} yanıt alınamadı."

        return last_error or "❌ Hiçbir AI sağlayıcısı yanıt vermedi."


    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=4, max=10),
        retry=retry_if_exception_type(
            tuple(
                [
                    requests.exceptions.Timeout,
                    requests.exceptions.ConnectionError,
                    requests.exceptions.HTTPError,
                ] + ([cohere.TooManyRequestsError] if COHERE_AVAILABLE else [])
            )
        )
    )
    def _make_cohere_request(self, prompt, max_tokens, temperature, timeout=None, system=None) -> str:
        try:
            if not self.cohere_client:
                return None
            # Use provided system prompt or fallback to default
            preamble = system if system else 'Sen bir İngilizce kelime analiz asistanısın. Yanıtların SADECE geçerli TOML formatında olmalı. Hiçbir açıklama, markdown veya ek metin ekleme. Türkçe açıklama istendiğinde TÜRKÇE yanıt ver.'
            response = self.cohere_client.chat(
                model=self.cohere_model,
                message=prompt,
                preamble=preamble,
                max_tokens=max_tokens,
                temperature=temperature,
            )
            raw_text = response.text.strip()

            # Minimum uzunluk kontrolü
            if len(raw_text) < 100 and ("Tablo:" in prompt or "Format:" in prompt):
                return "Cohere yanıtı eksik geldi. Lütfen sağlayıcıyı değiştirin veya tekrar deneyin."

            return raw_text
        except (ConnectionError, TimeoutError, ValueError) as e:
            logger.error(f"Cohere istek hatası: {e}", exc_info=True)
            raise

    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=4, max=10),
        retry=retry_if_exception_type((
            requests.exceptions.Timeout,
            requests.exceptions.ConnectionError,
            requests.exceptions.HTTPError,
        ))
    )
    def _make_groq_request(self, prompt, max_tokens, temperature, timeout=None, system=None,
                           allow_model_fix: bool = True) -> str:
        try:
            if not self.groq_client:
                return None
            # Use provided system prompt or fallback to default
            system_content = system if system else 'Sen bir İngilizce kelime analiz asistanısın. Yanıtların SADECE geçerli TOML formatında olmalı. Hiçbir açıklama, markdown veya ek metin ekleme. Türkçe açıklama istendiğinde TÜRKÇE yanıt ver.'
            try:
                response = self.groq_client.chat.completions.create(
                    model=self.groq_model,
                    messages=[
                        {
                            'role': 'system',
                            'content': system_content
                        },
                        {'role': 'user', 'content': prompt}
                    ],
                    max_tokens=max_tokens,
                    temperature=temperature,
                )
            except Exception as e:
                # Model adı hatalı/emsal edilmiş → çalışan model bul, tekrar dene
                if allow_model_fix and self._is_model_error(e):
                    new_model = self._resolve_model_replacement("groq", e)
                    if new_model:
                        logger.warning(
                            f"♻️ Groq modeli değiştiriliyor: {self.groq_model} → {new_model}"
                        )
                        self.groq_model = new_model
                        self._persist_provider_model("groq", new_model)
                        return self._make_groq_request(
                            prompt, max_tokens, temperature, timeout, system,
                            allow_model_fix=False
                        )
                logger.error(f"Groq API hatası: {e}", exc_info=True)
                raise
            raw_text = response.choices[0].message.content.strip()

            # Minimum uzunluk kontrolü
            if len(raw_text) < 100 and ("Tablo:" in prompt or "Format:" in prompt):
                return "Groq yanıtı eksik geldi. Lütfen sağlayıcıyı değiştirin veya tekrar deneyin."

            return raw_text
        except requests.exceptions.Timeout as e:
            logger.error(f"Groq timeout: {e}")
            raise
        except requests.exceptions.ConnectionError as e:
            logger.error(f"Groq connection error: {e}")
            raise
        except requests.exceptions.HTTPError as e:
            logger.error(f"Groq HTTP error: {e}")
            raise
        except (ConnectionError, TimeoutError, ValueError) as e:
            logger.error(f"Groq istek hatası: {e}", exc_info=True)
            raise

    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=4, max=10),
        retry=retry_if_exception_type((
            requests.exceptions.Timeout,
            requests.exceptions.ConnectionError,
            requests.exceptions.HTTPError,
        ))
    )
    def _make_ollama_request(self, prompt, max_tokens, temperature, timeout=None, system=None,
                             allow_model_migration: bool = True) -> str:
        """Ollama API isteği gönder - native ollama kütüphanesi veya HTTP fallback"""
        try:
            if not self.ollama_client:
                return None
            
            # Use provided system prompt or fallback to default
            system_content = system if system else 'Sen bir İngilizce kelime analiz asistanısın. Yanıtların SADECE geçerli TOML formatında olmalı. Hiçbir açıklama, markdown veya ek metin ekleme. Türkçe açıklama istendiğinde TÜRKÇE yanıt ver.'
            
            # ✅ Native ollama Python kütüphanesi (OllamaClient instance)
            if OLLAMA_LIB_AVAILABLE and hasattr(self.ollama_client, 'chat'):
                messages = [
                    {
                        'role': 'system',
                        'content': system_content
                    },
                    {'role': 'user', 'content': prompt}
                ]
                try:
                    response = self.ollama_client.chat(
                        model=self.ollama_model,
                        messages=messages,
                        options={
                            'temperature': temperature,
                            'num_predict': max_tokens
                        }
                    )
                except Exception as e:
                    # Emekliye ayrılmış model → güncel modele geç, isteği bir kez tekrarla
                    if allow_model_migration and self._migrate_retired_ollama_model(e):
                        return self._make_ollama_request(
                            prompt, max_tokens, temperature, timeout, system,
                            allow_model_migration=False
                        )
                    logger.error(f"Ollama Cloud istek hatası (native): {e}", exc_info=True)
                    raise
                # HATA-K6: Güvenli response erişimi
                if hasattr(response, 'message'):
                    content = response.message
                    raw_text = (content.content if hasattr(content, 'content') else str(content)).strip()
                elif isinstance(response, dict):
                    raw_text = response.get('message', {}).get('content', '').strip()
                else:
                    logger.error(f"Beklenmeyen Ollama yanıt tipi: {type(response)}")
                    raw_text = ""
                if not raw_text:
                    logger.warning("Ollama Cloud yanıtı boş geldi (native lib) - Cohere'ye geçiş yapılıyor")
                    # Otomatik Cohere'ye geç
                    if self.cohere_client:
                        self.client_preference = "cohere"
                        self.provider = "cohere"  # senkronize et
                        logger.info("🔄 Otomatik geçiş: Ollama → Cohere")
                    return None
                logger.info(f"✅ Ollama Cloud yanıtı alındı (native lib): {len(raw_text)} karakter")
                return raw_text
            
            # Fallback: HTTP API (native kütüphane yoksa veya dict client ise)
            import requests as req_lib
            
            if isinstance(self.ollama_client, dict):
                host = self.ollama_client['host']
                api_key = self.ollama_client.get('api_key', '')
            else:
                host = 'https://ollama.com'
                api_key = self.ollama_api_key
            
            # Cloud HTTP format
            url = f"{host}/v1/chat/completions"
            headers = {
                'Authorization': f'Bearer {api_key}',
                'Content-Type': 'application/json'
            }
            data = {
                'model': self.ollama_model,
                'messages': [
                    {
                        'role': 'system',
                        'content': 'Sen bir İngilizce kelime analiz asistanısın. Yanıtların SADECE geçerli TOML formatında olmalı. Hiçbir açıklama, markdown veya ek metin ekleme. Türkçe açıklama istendiğinde TÜRKÇE yanıt ver.'
                    },
                    {'role': 'user', 'content': prompt}
                ],
                'max_tokens': max_tokens,
                'temperature': temperature,
                'stream': False
            }
            
            response = req_lib.post(url, json=data, headers=headers, timeout=120)
            try:
                response.raise_for_status()
            except Exception as e:
                if allow_model_migration and self._migrate_retired_ollama_model(e):
                    return self._make_ollama_request(
                        prompt, max_tokens, temperature, timeout, system,
                        allow_model_migration=False
                    )
                raise
            result = response.json()
            choices = result.get('choices', [])
            raw_text = choices[0].get('message', {}).get('content', '').strip() if choices else ''
            
            if not raw_text:
                logger.warning("Ollama yanıtı boş geldi (HTTP fallback)")
                return None
            
            logger.info(f"✅ Ollama Cloud yanıtı alındı (HTTP fallback): {len(raw_text)} karakter")
            return raw_text
            
        except requests.exceptions.Timeout as e:
            logger.error(f"Ollama timeout: {e}")
            raise
        except requests.exceptions.ConnectionError as e:
            logger.error(f"Ollama connection error: {e}")
            raise
        except requests.exceptions.HTTPError as e:
            masked = (self.ollama_api_key[:4] + "***") if self.ollama_api_key else "?"
            logger.error(f"Ollama HTTP hatası: {e.response.status_code} (key: {masked})")
            raise
        except (ConnectionError, TimeoutError, ValueError) as e:
            logger.error(f"Ollama Cloud istek hatası: {type(e).__name__}: {e}")
            raise

    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=4, max=10),
        retry=retry_if_exception_type((
            requests.exceptions.Timeout,
            requests.exceptions.ConnectionError,
            requests.exceptions.HTTPError,
        ))
    )
    def _make_nim_request(self, prompt, max_tokens, temperature, timeout=None, system=None,
                          allow_model_fix: bool = True) -> str:
        """NVIDIA NIM isteği - OpenAI API uyumlu"""
        try:
            if not self.nim_client:
                return None

            system_content = system if system else 'You are an English language analysis assistant. Respond ONLY in valid TOML format. No explanations, markdown, or extra text.'

            try:
                response = self.nim_client.chat.completions.create(
                    model=self.nim_model or "meta/llama-3.1-8b-instruct",
                    messages=[
                        {"role": "system", "content": system_content},
                        {"role": "user", "content": prompt}
                    ],
                    max_tokens=max_tokens,
                    temperature=temperature,
                    stream=False
                )
            except Exception as e:
                # Model emekliye ayrılmış (410) veya erişilemiyor (404) → çalışan model bul
                if allow_model_fix and self._is_model_error(e):
                    new_model = self._resolve_model_replacement("nim", e)
                    if new_model:
                        logger.warning(
                            f"♻️ NIM modeli değiştiriliyor: {self.nim_model} → {new_model}"
                        )
                        self.nim_model = new_model
                        self._persist_provider_model("nim", new_model)
                        return self._make_nim_request(
                            prompt, max_tokens, temperature, timeout, system,
                            allow_model_fix=False
                        )
                logger.error(f"NIM API hatası: {e}", exc_info=True)
                raise
            msg = response.choices[0].message
            # Bazı reasoning modelleri (nemotron vb.) content=None, reasoning_content=dolu döndürür
            raw_text = (getattr(msg, "content", None) or getattr(msg, "reasoning_content", None) or "").strip()

            if not raw_text:
                return None  # boş yanıt → fallback

            if len(raw_text) < 100 and ("Tablo:" in prompt or "Format:" in prompt):
                return "NIM yanıtı eksik geldi. Lütfen sağlayıcıyı değiştirin."

            return raw_text
        except Exception as e:
            # openai paketi kurulu değilken de güvenli çalışsın (sınıf adıyla kontrol)
            if type(e).__name__ in ("BadRequestError", "APIError"):
                logger.error(f"NIM API hatası: {e}")
            raise

    def is_proper_noun(self, word, sentence) -> bool:
        prompt = f"""Cümle: '{sentence}'
'{word}' kelimesi bir özel isim mi (kişi, yer, kuruluş adı)? Sadece 'evet' veya 'hayır' yanıtla."""
        response = self.make_request(prompt, max_tokens=64, temperature=0.1)
        return response and 'evet' in response.lower()

    def generate_example_sentences(self, word, count=3) -> str:
        """✅ GÜNCELLENDİ v99: max_tokens 2048 → 300"""
        prompt = f"'{word}' kelimesi için {count} farklı örnek İngilizce cümle oluştur. Her cümleyi ayrı satırda ver. Structured format kullanma, sadece cümleleri yaz."
        response = self.make_request(prompt, max_tokens=300, system=SYSTEM_PROMPT)
        if response:
            sentences = [s.strip() for s in response.split('\n') if s.strip() and len(s.strip()) > 10]
            return sentences[:count]
        return []

    def explain_word_usage(self, word, sentence=None) -> str:
        """✅ GÜNCELLENDİ v99: max_tokens 2048 → 512 + SYSTEM_PROMPT"""
        if sentence:
            prompt = f"""Aşağıdaki cümlede '{word}' kelimesinin kullanımını detaylı açıkla:
'{sentence}'
Yanıtını TÜRKÇE ver."""
        else:
            prompt = f"""'{word}' kelimesinin kullanımını detaylı açıkla. Yanıtını TÜRKÇE ver."""
        response = self.make_request(prompt, max_tokens=1024, system=SYSTEM_PROMPT)
        return response or "AI açıklaması şu anda mevcut değil."

    def get_synonyms_antonyms(self, word) -> dict:
        """✅ GÜNCELLENDİ v99: max_tokens 2048 → 256 + SYSTEM_PROMPT"""
        prompt = f"""'{word}' kelimesinin İngilizce eş anlamlılarını ve zıt anlamlarını bul. Format:
Eş anlamlılar: kelime1, kelime2, kelime3
Zıt anlamlılar: kelime4, kelime5"""
        response = self.make_request(prompt, max_tokens=512, temperature=0.3, system=SYSTEM_PROMPT)
        return response or "Eş/zıt anlamlılar bulunamadı."

    def analyze_learning_pattern(self, words, performance_data) -> str:
        """✅ GÜNCELLENDİ v99: max_tokens 2048 → 512 + SYSTEM_PROMPT"""
        prompt = f"""Kullanıcının kelime öğrenme performansını analiz et:
        Öğrenilen kelimeler: {', '.join(words[:10])}
        Performans verisi: {str(performance_data)}
        Bu kullanıcı için öğrenme önerileri ve zorlandığı kelime türlerini tespit et."""
        response = self.make_request(prompt, max_tokens=1024, system=SYSTEM_PROMPT)
        return response or "Performans analizi mevcut değil."

    def generate_quiz_questions(self, words_list, difficulty="medium") -> str:
        """✅ GÜNCELLENDİ v99: Türkçe prompt + SYSTEM_PROMPT + optimize max_tokens"""
        sample_size = min(10, len(words_list))
        if sample_size < 3:
            return "En az 3 kelime gerekir."
        word_sample = ', '.join(random.sample(words_list, sample_size))
        
        prompt = (
            f"Aşağıdaki İngilizce kelimelerle {difficulty} seviyesinde 3 farklı türde soru oluştur: "
            "boşluk doldurma, tanım eşleştirme ve bağlam kullanımı.\n"
            f"Kelimeler: {word_sample}\n\n"
            "KURALLAR:\n"
            "— Sorular ve seçenekler İNGİLİZCE; kısa açıklamalar TÜRKÇE\n"
            "— Her sorunun doğru cevabı gramer açısından hatasız olmalı\n"
            "— Yanlış seçenekler (distractors) makul ama açıkça yanlış olmalı\n"
            "— Çıktıdan önce her soruyu kendi kendine kontrol et\n\n"
            "ÇIKTI FORMATI (TOML veya markdown kullanma, düz metin):\n\n"
            "[soru]\n"
            "1. Complete the sentence: 'The ___ nature of the problem made it difficult to solve.'\n"
            "A- rare\n"
            "B- ubiquitous\n"
            "C- hidden\n"
            "D- unique\n"
            "Cevap: B\n"
            "Kısa açıklama: 'Ubiquitous' her yerde bulunan anlamına gelir.\n\n"
            "[soru]\n"
            "2. Which word means 'found everywhere'?\n"
            "A- rare\n"
            "B- ubiquitous\n"
            "C- hidden\n"
            "D- unique\n"
            "Cevap: B\n"
            "Kısa açıklama: 'Ubiquitous' 'found everywhere' için doğru eş anlamlıdır.\n\n"
            "Tam olarak 3 soru oluştur."
        )
        
        response = self.make_request(prompt, max_tokens=2048, system=SYSTEM_PROMPT)
        return response or "Quiz soruları oluşturulamadı."

    def create_story_with_words(self, word_list) -> str:
        """✅ GÜNCELLENDİ v99: max_tokens 2048 → 512 + SYSTEM_PROMPT"""
        sample = random.sample(word_list, min(8, len(word_list))) if len(word_list) >= 8 else word_list
        words = ', '.join(sample)
        prompt = f"""Write a short English story (100-150 words) that naturally incorporates ALL of these words: {words}

CRITICAL RULES:
- Story must be in ENGLISH only
- ALL provided words must appear at least once in the story
- Use words naturally - do not force them; the story should read fluently
- Bold ONLY the provided vocabulary words (from the list above) like **word** when they first appear
- NEVER bold common words like "the", "a", "an", "to", "of", "in", "on", "at", "is", "are", "was", "were", "and", "but", "or"
- Include a short Turkish summary (2-3 sentences) at the end titled 'Özet:'
- Story should have a clear beginning, middle, and end
- Grammar and spelling must be correct

Example: If "exemplify" is provided → "This case will **exemplify** the problem." (only "exemplify" is bold, NOT "will" or "the")

Output format (plain text, no markdown code blocks):

Title: [Story Title]

[Story text with **bold** vocabulary words]

Özet:
[Turkish summary]"""
        response = self.make_request(prompt, max_tokens=2048, system=SYSTEM_PROMPT)
        return response or "Hikaye oluşturulamadı."

    def check_story_word_coverage(self, story_text, toml_words) -> dict:
        """Hikayedeki bold kelimelerin TOML dosyasından gelme oranını hesapla"""
        import re
        
        # Bold kelimeleri bul (**word** formatı)
        bold_words = re.findall(r'\*\*([^*]+)\*\*', story_text)
        
        # TOML kelimeleriyle karşılaştır
        toml_words_lower = [w.lower() for w in toml_words]
        matched = [w for w in bold_words if w.lower() in toml_words_lower]
        unmatched = [w for w in bold_words if w.lower() not in toml_words_lower]
        
        coverage = len(matched) / len(bold_words) * 100 if bold_words else 0
        
        return {
            'total_bold_words': len(bold_words),
            'matched_from_toml': len(matched),
            'coverage_percent': round(coverage, 1),
            'matched_words': matched,
            'unmatched_words': unmatched
        }

    def suggest_learning_path(self, user_level, weak_areas, known_words_count=0) -> str:
        """✅ GÜNCELLENDİ v99: max_tokens 2048 → 512 + SYSTEM_PROMPT"""
        prompt = f"""Create a 1-week English vocabulary learning plan.

Student Profile:
- Level: {user_level}
- Weak areas: {', '.join(weak_areas)}
- Known vocabulary size: approximately {known_words_count} words

CRITICAL RULES:
- Response must be in TURKISH
- Plan must be realistic and actionable (30-45 minutes per day)
- Each day must include: specific activities, recommended word count, and review strategy
- Include 1 rest day
- Suggest specific techniques for the weak areas mentioned

Output format (plain text, no markdown code blocks):

Haftalık Kelime Öğrenme Planı
================================

Gün 1 - [Theme/Focus]
- Aktivite: [detailed description]
- Hedef: [X new words]
- Teknik: [specific technique]
- Tekrar: [review method]

Gün 2 - [Theme/Focus]
...

[Continue through Day 7]

Genel Tavsiyeler:
[3-4 bullet points with learning tips]"""
        response = self.make_request(prompt, max_tokens=2048, system=SYSTEM_PROMPT)
        return response or "Öğrenme planı oluşturulamadı."

    def analyze_pronunciation_difficulty(self, word) -> str:
        # Basit heuristic bazlı zorluk hesaplaması (AI yerine)
        word_lower = word.lower().strip()
        
        # Kelime uzunluğu
        length = len(word)
        
        # Karmaşık harf kombinasyonları
        complex_patterns = 0
        for pattern in ['ch', 'sh', 'th', 'ph', 'gh', 'tion', 'sion', 'ough', 'augh', 'eigh']:
            if pattern in word_lower:
                complex_patterns += 1
        
        # wordfreq Zipf skoru (varsa)
        zipf = 0
        if WORDFREQ_AVAILABLE:
            try:
                from wordfreq import zipf_frequency
                zipf = zipf_frequency(word_lower, 'en')
            except ImportError:
                logger.debug(f"wordfreq kütüphanesi yok, ZIPF hesaplanamadı: {word_lower}")
            except Exception as e:
                logger.debug(f"wordfreq ZIPF hesaplama hatası ({word_lower}): {e}")
        
        # Basit zorluk hesaplaması (1-10)
        difficulty = 3  # baz
        
        # Uzunluk etkisi
        if length > 8:
            difficulty += 2
        elif length > 5:
            difficulty += 1
        
        # Karmaşık desenler
        difficulty += complex_patterns
        
        # Zipf skoru (sık kullanılan = kolay)
        if zipf > 4:
            difficulty -= 1
        elif zipf < 2:
            difficulty += 1
        
        # Sınırla
        return str(max(1, min(10, difficulty)))

    def generate_sentence_analysis(self, sentence) -> str:
        """@deprecated: generate_enhanced_sentence_analysis kullanın"""
        return self.generate_enhanced_sentence_analysis(sentence)

    def translate_paragraph_with_context(self, paragraph: str) -> str:
        """Paragraftaki kelimelerin cümle bağlamına göre Türkçe anlamlarını parantez içinde yazar.

        Sözlük anlamı değil, kelimenin geçtiği cümledeki kullanımına uygun
        bağlamsal Türkçe anlam üretilir. İngilizce metin yapısı korunur.
        """
        if not paragraph or not paragraph.strip():
            return "Analiz edilecek paragraf boş."

        if PROMPTS_V99_AVAILABLE:
            prompt = build_paragraph_context_prompt(paragraph)
        else:
            prompt = f"""Aşağıdaki İngilizce paragrafı kelime kelime bağlamsal olarak anlamlandır.

KESİN KURALLAR:
1. İngilizce metnin cümle yapısını ve kelime sırasını AYNEN koru.
2. Her içerik kelimesinden (isim, fiil, sıfat, zarf) hemen sonra parantez içinde o kelimenin BU CÜMLEDEKİ bağlamsal Türkçe anlamını yaz.
3. Kelimenin sözlükteki genel/ilk anlamını DEĞİL, cümledeki kullanımına uygun Türkçe anlamı kullan.
4. Edatlar, artikeller (a, an, the), bağlaçlar ve yardımcı fiiller için parantez ekleme.
5. Özel isimlere (kişi, yer, marka) parantez ekleme.
6. Aynı kelime farklı cümlelerde farklı anlamdaysa her cümlede o cümlenin bağlamına uygun anlamı yaz.
7. Paragrafı Türkçeye çevirme; İngilizce metni koruyarak yalnızca kelime yanlarına bağlamsal anlam ekle.
8. Yanıt olarak SADECE işlenmiş paragrafı ver. Açıklama, başlık, madde işareti veya markdown kullanma.

ÖRNEK:
Girdi: He runs a small shop near the river.
Çıktı: He runs (işletiyor) a small (küçük) shop (dükkân) near (yakınında) the river (nehir).

PARAGRAF:
{paragraph.strip()}
"""
        response = self.make_request(prompt, max_tokens=3000, temperature=0.2)
        return response or "Paragraf bağlam analizi şu anda mevcut değil."

    def generate_enhanced_sentence_analysis(self, sentence) -> str:
        """✅ GÜNCELLENDİ v99: prompts_v99 modülü kullanılıyor - token tasarrufu + system prompt"""
        content_words, root_map = self._extract_content_words(sentence)

        max_retries = 3
        last_response = ""  # HATA-K1: Döngü başında tanımlanmalı

        # Use v99 prompts if available, otherwise fallback to inline prompt
        if PROMPTS_V99_AVAILABLE:
            enhanced_prompt = build_analysis_prompt(sentence)
        else:
            # Fallback to old inline prompt for backward compatibility
            enhanced_prompt = f"""
Aşağıdaki İngilizce cümleyi analiz et ve SADECE TOML formatında yanıt ver.
CÜMLE: "{sentence}"
original_sentence = "{sentence}"
[words]
words = [{{ word = "kelime1", meaning = "anlam1", element = "cümle öğesi" }}]
[grammar]
structure = "Subject + Verb + Object"
tense = "Present"
voice = "Active"
[translation]
turkish = "Tam Türkçe çeviri"
[cümle_öğeleri]
cümle_ogeleri = [{{ text = "text", type = "NP", function = "Özne", translation = "çeviri" }}]
[chunks]
sentence_meaning = "Cümlenin bütünsel anlamı"
chunks = [{{ number = 1, text = "text", meaning = "meaning", type = "grammar_pattern" }}]
"""

        for attempt in range(max_retries):
            # Use SYSTEM_PROMPT from v99 if available
            system_prompt = SYSTEM_PROMPT if PROMPTS_V99_AVAILABLE else None
            response = self.make_request(enhanced_prompt, max_tokens=3000, system=system_prompt)

            if not response:
                continue

            # Hata metni geldiyse tekrar denemek anlamsız — erken çık
            if self._is_ai_error_response(response):
                logger.error(f"❌ AI hata yanıtı: {response}")
                return response

            last_response = response
            logger.info(f"🔍 AI yanıt uzunluğu: {len(response)} karakter")
            logger.info(f"🔍 AI yanıt (ilk 500 char):\n{response[:500]}")

            validator = AnalysisValidator(
                original_sentence=sentence,
                expected_words=content_words,
                root_map=root_map,
            )
            result = validator.validate(response)
            
            if result.is_valid:
                logger.info(f"✅ Geçerli yanıt (deneme {attempt + 1})")
                # Post-processing: words dizisindeki kelimeleri lowercase'e zorla
                response = validator._apply_post_processing(response)
                return response
            
            logger.warning(
                f"⚠️ Deneme {attempt + 1}/{max_retries}:\n"
                + "\n".join(f"  - {e}" for e in result.errors)
            )
            
            if attempt < max_retries - 1:
                # Extract wrong chunk texts and meanings for v99 retry prompt
                tr_chars = set('çğışöüÇĞİŞÖÜ')
                wrong_chunk_texts = [
                    m for m in re.findall(r'text\s*=\s*"([^"]+)"', last_response)
                    if any(c in tr_chars for c in m)
                ][:5]
                
                wrong_meanings = [
                    m for m in re.findall(r'meaning\s*=\s*"([^"]+)"', last_response)
                    if m.lower() in ['the', 'of', 'as', 'a', 'an', 'in', 'on', 'at', 'to', 'for', 'with', 'and', 'but', 'or']
                ][:5]
                
                if PROMPTS_V99_AVAILABLE:
                    enhanced_prompt = build_retry_prompt(
                        sentence=sentence,
                        errors=result.errors,
                        missing_words=result.missing_words,
                        wrong_chunk_texts=wrong_chunk_texts,
                        wrong_meanings=wrong_meanings,
                    )
                else:
                    # Fallback to old retry prompt
                    prev_excerpt = (
                        last_response[:800] + "\n...(kısaltıldı)"
                        if len(last_response) > 800
                        else last_response
                    )
                    enhanced_prompt = self._build_retry_prompt(
                        sentence=sentence,
                        previous_resp=prev_excerpt,
                        errors=result.errors,
                        missing_words=result.missing_words,
                        content_words=content_words
                    )
        
        logger.error(f"❌ {max_retries} denemede geçerli yanıt alınamadı")
        # BAŞARISIZ: None döndür, kaydetme
        return None

    def _build_retry_prompt(
        self,
        sentence: str,
        previous_resp: str,
        errors: list,
        missing_words: list,
        content_words: list
    ) -> str:
        """v99 uyumluluğu için alias — build_retry_prompt'a yönlendirir."""
        import re
        tr_chars = set('çğışöüÇĞİŞÖÜ')
        wrong_chunk_texts = [
            m for m in re.findall(r'text\s*=\s*"([^"]+)"', previous_resp)
            if any(c in tr_chars for c in m)
        ][:5]
        wrong_meanings = [
            m for m in re.findall(r'meaning\s*=\s*"([^"]+)"', previous_resp)
            if m.lower() in {'the','of','as','a','an','in','on','at','to','for','with','and','but','or'}
        ][:5]
        return build_retry_prompt(
            sentence=sentence,
            errors=errors,
            missing_words=missing_words,
            wrong_chunk_texts=wrong_chunk_texts,
            wrong_meanings=wrong_meanings,
        )

    def _get_zeyrek_roots(self, word: str) -> set:
        """Zeyrek ile kelimenin köklerini döndür."""
        roots = set()
        analyzer = _get_zeyrek_analyzer()
        if not analyzer:
            roots.add(word.lower())
            return roots

        try:
            results = analyzer.analyze(word)
            if not results:
                roots.add(word.lower())
                return roots

            for parse_list in results:
                if not parse_list:
                    continue
                analysis = parse_list[0]
                if hasattr(analysis, 'lemma') and analysis.lemma:
                    roots.add(analysis.lemma.lower())
        except (AttributeError, TypeError, IndexError) as e:
            logger.debug(f"Zeyrek kök analizi hatası ({word}): {e}")

        if not roots:
            roots.add(word.lower())
        return roots

    def _extract_content_words(self, sentence: str) -> tuple[list, dict]:
        """
        spaCy ile cümleden anlamlı kelimeleri çıkarır.
        spaCy varsa: POS tabanlı filtreleme + lemma normalizasyonu
        spaCy yoksa: Stopword listesi fallback

        Returns:
            content_words: Prompt'a gidecek orijinal form listesi
            root_map:      {lemma: [orijinal_form, ...]} — validator için
        """
        tokens = _spacy_helper.get_content_words(sentence)

        content_words = []
        root_map      = {}
        seen_lemmas   = set()

        for token in tokens:
            original = token['original']
            lemma    = token['lemma']
            pos      = token['pos']

            # Aynı lemma'dan birden fazla form — lemma'yı bir kez ekle
            if lemma in seen_lemmas:
                root_map.setdefault(lemma, []).append(original.lower())
                continue

            seen_lemmas.add(lemma)
            content_words.append(original.lower())
            root_map.setdefault(lemma, []).append(original.lower())

        logger.info(
            f"📝 content_words: {len(content_words)} kelime "
            f"({'spaCy' if _spacy_helper.available else 'fallback'})"
        )
        logger.debug(f"  Kelimeler: {content_words}")

        return content_words, root_map

    def _words_match(self, expected: str, found: str) -> bool:
        """Prefix tabanlı kök benzerliği — minimum 5 karakter."""
        if len(expected) < 5 or len(found) < 5:
            return False
        
        prefix_len = 0
        for a, b in zip(expected, found):
            if a == b:
                prefix_len += 1
            else:
                break
        
        if prefix_len < 5:
            return False
        
        return (prefix_len / len(expected) >= 0.7 or
                prefix_len / len(found)    >= 0.7)

    # ✅ YENİ: Dinamik Core Meaning metodları
    def get_ollama_core_meaning(self, word) -> str:
        """✅ GÜNCELLENDİ v99: prompts_v99 modülü kullanılıyor - zaman gezgini persona kaldırıldı"""
        try:
            if not self.ollama_client:
                return "❌ Ollama API aktif değil."
            
            # Use v99 prompt if available, otherwise fallback
            if PROMPTS_V99_AVAILABLE:
                user_prompt = build_core_meaning_prompt(word)
                system_prompt = SYSTEM_PROMPT
                max_tokens = 600
            else:
                # Fallback to old prompt for backward compatibility
                user_prompt = f"""'{word}' İngilizce kelimesini Türkçe konuşan bir öğrenciye öğret.
Yanıtını TÜRKÇE yaz. Aşağıdaki formatı AYNEN kullan.

Kelime: {word}
Kullanıldığı Bağlamlar:
· [Örnek cümle 1]
· [Örnek cümle 2]
Eş Anlamlılar: [eş anlamlılar]
Zıt Anlamlılar: [zıt anlamlılar]
Tohum Anlam: [1-2 cümle açıklama]
Sonuç: [1-3 kelimelik Türkçe öz]"""
                system_prompt = None
                max_tokens = 1024
            
            # ✅ Native ollama kütüphanesi (OllamaClient instance)
            if OLLAMA_LIB_AVAILABLE and hasattr(self.ollama_client, 'chat'):
                messages = [{'role': 'user', 'content': user_prompt}]
                if system_prompt:
                    messages.insert(0, {'role': 'system', 'content': system_prompt})
                response = self.ollama_client.chat(
                    model=self.ollama_model,
                    messages=messages,
                    options={'temperature': self.temperature, 'num_predict': max_tokens}
                )
                # _make_ollama_request ile aynı pattern
                if hasattr(response, 'message'):
                    content = response.message
                    raw_response = (
                        content.content if hasattr(content, 'content') else str(content)
                    ).strip()
                elif isinstance(response, dict):
                    raw_response = response.get('message', {}).get('content', '').strip()
                else:
                    logger.error(f"Beklenmeyen Ollama yanıt tipi: {type(response)}")
                    raw_response = ""
            else:
                # HTTP fallback
                import requests as req_lib
                api_key = self.ollama_api_key
                url = "https://ollama.com/v1/chat/completions"
                messages = [{'role': 'user', 'content': user_prompt}]
                if system_prompt:
                    messages.insert(0, {'role': 'system', 'content': system_prompt})
                headers = {'Authorization': f'Bearer {api_key}', 'Content-Type': 'application/json'}
                data = {
                    'model': self.ollama_model,
                    'messages': messages,
                    'max_tokens': max_tokens, 'temperature': self.temperature, 'stream': False
                }
                resp = req_lib.post(url, json=data, headers=headers, timeout=120)
                resp.raise_for_status()
                choices = resp.json().get('choices', [])
                raw_response = choices[0].get('message', {}).get('content', '').strip() if choices else ''
            
            if not raw_response:
                return "❌ Ollama yanıtı boş geldi."
            
            logger.info("Core meaning başarılı (Ollama)")
            return raw_response
            
        except (ConnectionError, TimeoutError, ValueError) as e:
            logger.error(f"Core meaning Ollama hatası: {str(e)}", exc_info=True)

            # Fallback: Normal açıklama döndür
            try:
                normal_explanation = self.explain_word_usage(word)
                return f"""🛸 CORE MEANING MODU GEÇİCİ OLARAK KULLANILAMIYOR

    Normal AI Açıklaması:
    {normal_explanation}

    Hata: {str(e)}"""
            except (ConnectionError, TimeoutError, ValueError) as e2:
                logger.warning(f"Core meaning hatası: {e2}")
                return f"Core meaning hatası: {str(e2)}"

    def get_cohere_core_meaning(self, word) -> str:
        """✅ GÜNCELLENDİ v99: prompts_v99 modülü kullanılıyor - zaman gezgini persona kaldırıldı"""
        if not self.cohere_client:
            return "Cohere API aktif değil."
        
        # Use v99 prompt if available, otherwise fallback
        if PROMPTS_V99_AVAILABLE:
            user_prompt = build_core_meaning_prompt(word)
            preamble = SYSTEM_PROMPT
            max_tokens = 600
        else:
            # Fallback to old prompt for backward compatibility
            user_prompt = f"""'{word}' İngilizce kelimesini Türkçe konuşan bir öğrenciye öğret.
Yanıtını TÜRKÇE yaz. Aşağıdaki formatı AYNEN kullan.

Kelime: {word}
Kullanıldığı Bağlamlar:
· [Örnek cümle 1]
· [Örnek cümle 2]
Eş Anlamlılar: [eş anlamlılar]
Zıt Anlamlılar: [zıt anlamlılar]
Tohum Anlam: [1-2 cümle açıklama]
Sonuç: [1-3 kelimelik Türkçe öz]"""
            preamble = None
            max_tokens = 1024
        
        try:
            response = self.cohere_client.chat(
                model=self.cohere_model,
                message=user_prompt,
                preamble=preamble if preamble else 'Sen bir İngilizce kelime analiz asistanısın. Yanıtların SADECE geçerli TOML formatında olmalı.',
                max_tokens=max_tokens,
                temperature=self.temperature,
            )
            raw_response = response.text.strip()
            
            return raw_response
        except (ConnectionError, TimeoutError, ValueError) as e:
            logger.error(f"Cohere hatası: {str(e)}", exc_info=True)
            return f"Cohere hatası: {str(e)}"

    def get_core_meaning(self, word) -> str:
        """Aktif sağlayıcıya göre tohum anlam analizi üretir.

        Groq ve NVIDIA NIM bu metot üzerinden desteklenir; Ollama/Cohere için
        özel (daha verimli) implementasyonlar kullanılmaya devam eder.
        """
        preference = (self.client_preference or "").lower()

        if preference == "ollama":
            return self.get_ollama_core_meaning(word)
        if preference == "cohere":
            return self.get_cohere_core_meaning(word)
        if preference in ("groq", "nim"):
            if preference == "groq" and not self.groq_client:
                return "❌ Groq client aktif değil."
            if preference == "nim" and not self.nim_client:
                return "❌ NVIDIA NIM client aktif değil."

            if PROMPTS_V99_AVAILABLE:
                user_prompt = build_core_meaning_prompt(word)
                max_tokens = 600
            else:
                user_prompt = f"""'{word}' İngilizce kelimesini Türkçe konuşan bir öğrenciye öğret.
Yanıtını TÜRKÇE yaz. Aşağıdaki formatı AYNEN kullan.

Kelime: {word}
Kullanıldığı Bağlamlar:
· [Örnek cümle 1]
· [Örnek cümle 2]
Eş Anlamlılar: [eş anlamlılar]
Zıt Anlamlılar: [zıt anlamlılar]
Tohum Anlam: [1-2 cümle açıklama]
Sonuç: [1-3 kelimelik Türkçe öz]"""
                max_tokens = 1024

            response = self.make_request(
                user_prompt, max_tokens=max_tokens, temperature=self.temperature,
                system=SYSTEM_PROMPT if PROMPTS_V99_AVAILABLE else None
            )
            return response or "AI'dan yanıt alınamadı."
        return "Desteklenmeyen sağlayıcı."

class ErrorAnalyzer:
    """TOML dosyasındaki hatalı analizleri tespit eder"""
    
    def __init__(self):
        self.grammar_words = {'the', 'of', 'as', 'a', 'an', 'in', 'on', 'at', 'to', 'for', 'with', 'and', 'but', 'or', 'from', 'into'}
    
    def scan_toml_file(self, toml_path: str) -> list:
        """TOML dosyasını tarar ve hatalı analizleri döndürür"""
        errors = []
        try:
            with open(toml_path, 'rb') as f:
                data = tomli.load(f)
            if not data:
                return errors
            
            toml_name = os.path.basename(toml_path)
            
            for section_id, section_data in data.items():
                if not section_id.startswith('s_'):
                    continue
                
                sentence = section_data.get('original_sentence', '')
                words = section_data.get('words', [])
                translation = section_data.get('translation', {})
                grammar = section_data.get('grammar', {})
                
                # HATA 1: Boş veya None words listesi
                if not words or len(words) == 0:
                    errors.append({
                        'section_id': section_id,
                        'toml_name': toml_name,
                        'sentence': sentence[:80] + '...' if len(sentence) > 80 else sentence,
                        'error_type': 'Boş words[]',
                        'details': 'Analiz başarısız - kelime listesi boş'
                    })
                    continue  # Bu section için başka kontrol yapma
                
                # HATA 2: TOML bloğu içeren original_sentence
                if 'toml' in sentence.lower() or 'original_sentence' in sentence or '```' in sentence or 'words = [' in sentence:
                    errors.append({
                        'section_id': section_id,
                        'toml_name': toml_name,
                        'sentence': sentence[:80] + '...' if len(sentence) > 80 else sentence,
                        'error_type': 'Bozuk Sentence',
                        'details': 'original_sentence TOML bloğu içeriyor'
                    })
                
                # HATA 3: Başarısız analiz - translation
                if isinstance(translation, dict):
                    turkish = translation.get('turkish', '')
                    if turkish in ['Analiz başarısız', 'Analysis failed', 'Unknown', '']:
                        errors.append({
                            'section_id': section_id,
                            'toml_name': toml_name,
                            'sentence': sentence[:80] + '...' if len(sentence) > 80 else sentence,
                            'error_type': 'Başarısız Analiz',
                            'details': f'turkish="{turkish}"'
                        })
                
                # HATA 4: Unknown grammar değerleri
                # Hem [grammar] section formatı hem flat format (grammar_structure, grammar_tense, grammar_voice)
                structure, tense, voice = '', '', ''
                
                grammar = section_data.get('grammar', {})
                if isinstance(grammar, dict) and grammar.get('structure'):
                    # [grammar] section formatı
                    structure = grammar.get('structure', '')
                    tense = grammar.get('tense', '')
                    voice = grammar.get('voice', '')
                else:
                    # Flat format (grammar_structure, grammar_tense, grammar_voice)
                    structure = section_data.get('grammar_structure', '')
                    tense = section_data.get('grammar_tense', '')
                    voice = section_data.get('grammar_voice', '')
                
                if structure in ['Unknown', ''] or tense in ['Unknown', ''] or voice in ['Unknown', '']:
                    errors.append({
                        'section_id': section_id,
                        'toml_name': toml_name,
                        'sentence': sentence[:80] + '...' if len(sentence) > 80 else sentence,
                        'error_type': 'Eksik Grammar',
                        'details': f'structure={structure}, tense={tense}, voice={voice}'
                    })
                
                # HATA 5: words listesi liste değil
                if not isinstance(words, list):
                    errors.append({
                        'section_id': section_id,
                        'toml_name': toml_name,
                        'sentence': sentence[:80] + '...' if len(sentence) > 80 else sentence,
                        'error_type': 'Hatalı Format',
                        'details': f'words tipi: {type(words).__name__}'
                    })
                    continue
                
                for word_entry in words:
                    word = word_entry.get('word', '')
                    meaning = word_entry.get('meaning', '')
                    
                    if not meaning or meaning.strip() == '':
                        errors.append({
                            'section_id': section_id,
                            'toml_name': toml_name,
                            'sentence': sentence[:80] + '...' if len(sentence) > 80 else sentence,
                            'error_type': 'Boş Meaning',
                            'details': f"word='{word}'"
                        })
                    
                    word_lower = word.lower().strip()
                    meaning_lower = meaning.lower().strip()
                    if word_lower in self.grammar_words and word_lower == meaning_lower:
                        errors.append({
                            'section_id': section_id,
                            'toml_name': toml_name,
                            'sentence': sentence[:80] + '...' if len(sentence) > 80 else sentence,
                            'error_type': 'İngilizce Meaning',
                            'details': f"word='{word}' meaning='{meaning}'"
                        })
                    
                    if meaning and not any(c in 'çğışöüÇĞİŞÖÜ' for c in meaning):
                        try:
                            zeyrek_results = _zeyrek_analyze_word(meaning)
                            if not zeyrek_results:
                                errors.append({
                                    'section_id': section_id,
                                    'toml_name': toml_name,
                                    'sentence': sentence[:80] + '...' if len(sentence) > 80 else sentence,
                                    'error_type': 'İngilizce Meaning',
                                    'details': f"word='{word}' meaning='{meaning}'"
                                })
                        except (ImportError, AttributeError, TypeError):
                            pass
        except (tomli.TOMLDecodeError, OSError, KeyError, TypeError) as e:
            logger.error(f"TOML tarama hatası: {e}")
        
        return errors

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

    def add_cefr_zeyrek_to_existing_toml(self, filename="kelimeler.toml") -> bool:
        """Mevcut TOML dosyasındaki kelimelere CEFR seviyesi ve zeyrek dil ayrımı ekler"""
        try:
            filepath = data_path(filename)
            if not os.path.exists(filepath):
                logger.error(f"❌ Dosya bulunamadı: {filepath}")
                return False
            
            with open(filepath, 'r', encoding='utf-8') as f:
                content = f.read()
            
            lines = content.split('\n')
            output_lines = []
            current_word = None
            
            for i, line in enumerate(lines):
                output_lines.append(line)
                
                # Kelime başlangıcını tespit et
                if re.match(r'\[\[.*\.words\]\]', line):
                    current_word = None
                elif 'word = ' in line and current_word is None:
                    # Kelimeyi çıkar
                    match = re.search(r'word\s*=\s*"([^"]+)"', line)
                    if match:
                        current_word = match.group(1)

                        already_has_fields = False
                        for j in range(i + 1, min(i + 25, len(lines))):
                            nxt = lines[j]
                            if re.match(r'\[\[.*\.words\]\]', nxt) or 'word = ' in nxt:
                                break
                            if 'seviye = ' in nxt or 'zeyrek = ' in nxt:
                                already_has_fields = True
                                break
                        
                        # CEFR seviyesi hesapla
                        cefr_level = "?"
                        if WORDFREQ_AVAILABLE:
                            try:
                                score = zipf_frequency(current_word.lower(), 'en')
                                if score >= 5.5: cefr_level = "A1"
                                elif score >= 4.5: cefr_level = "A2"
                                elif score >= 3.5: cefr_level = "B1"
                                elif score >= 2.5: cefr_level = "B2"
                                elif score >= 1.5: cefr_level = "C1"
                                else: cefr_level = "C2"
                            except (ImportError, ValueError, TypeError) as e:
                                logger.debug(f"CEFR hesaplama hatası: {e}")

                        # Zeyrek dil tespiti (Türkçe mi?)
                        zeyrek_result = "false"
                        analyzer = _get_zeyrek_analyzer()
                        if analyzer:
                            try:
                                analysis = analyzer.analyze(current_word)
                                # Daha doğru kontrol: Analiz sonucunun gerçekten Türkçe olduğunu doğrula
                                if analysis and len(analysis) > 0:
                                    # İlk analiz sonucunun kökünü kontrol et
                                    first_parse_list = analysis[0]
                                    if not first_parse_list:
                                        continue
                                    first_analysis = first_parse_list[0]
                                    # ZEYREK Türkçe kelimeler için anlamlı morfolojik analiz döner
                                    # İngilizce kelimeler için genellikle boş veya anlamsız sonuç döner
                                    if hasattr(first_analysis, 'lemma') and first_analysis.lemma:
                                        # Kök ve ekleri kontrol et - Türkçe karakterler içermeli
                                        root = first_analysis.lemma
                                        # Türkçe karakter kontrolü (ç, ğ, ı, ö, ş, ü)
                                        turkish_chars = set('çğıöşüÇĞİÖŞÜ')
                                        if any(char in turkish_chars for char in root.lower()):
                                            zeyrek_result = "true"
                                            logger.debug(f"✅ ZEYREK Türkçe tespiti: {current_word} -> {root}")
                            except (AttributeError, TypeError, IndexError) as e:
                                logger.debug(f"Zeyrek analiz hatası: {e}")

                        # Seviye ve zeyrek alanlarını ekle
                        if not already_has_fields:
                            output_lines.append(f'seviye = "{cefr_level}"')
                            output_lines.append(f'zeyrek = "{zeyrek_result}"')
                        current_word = None  # İşlendi, sıfırla
            
            # Yedek oluştur
            backup_path = filepath + '.backup'
            with open(backup_path, 'w', encoding='utf-8') as f:
                f.write(content)
            logger.info(f"✅ Yedek oluşturuldu: {backup_path}")
            
            # Çıktıyı atomik olarak yaz
            import tempfile
            fd, tmp_path = tempfile.mkstemp(dir=os.path.dirname(filepath), suffix='.tmp')
            try:
                with os.fdopen(fd, 'w', encoding='utf-8') as f:
                    f.write('\n'.join(output_lines))
                os.replace(tmp_path, filepath)
                logger.info(f"✅ TOML dosyası güncellendi: {filepath}")
                return True
            except (OSError, PermissionError, IOError) as e:
                import contextlib
                with contextlib.suppress(OSError):
                    os.unlink(tmp_path)
                raise
        except (OSError, PermissionError, IOError, tomli.TOMLDecodeError) as e:
            logger.error(f"❌ TOML dosyası güncellenemedi: {e}")
            import traceback
            logger.error(traceback.format_exc())
            return False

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
            try:
                from wordfreq import zipf_frequency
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
            except ImportError:
                pass
        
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

    def test_enhanced_pronunciation(self) -> None:
        """Gelişmiş telaffuz sistemini test et - DEVRE DIŞI (production'da kaldırıldı)"""
        pass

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

    def save_common_words_to_file(self, common_words) -> None:
        file_path = data_path("common_words.txt")
        existing = self.load_common_words_from_file()
        updated = existing | {w.lower() for w in common_words}
        with open(file_path, 'w', encoding='utf-8') as f:
            f.write("# Bu dosya AI ile tespit edilen sık kullanılan kelimeleri içerir.\n")
            for word in sorted(updated):
                f.write(word + '\n')
        logger.info(f"Sık kelimeler kaydedildi: {file_path} ({len(updated)} adet)")

    def detect_common_words_with_ai(self, word_list, sample_size=20) -> set:
        if not self.ai_assistant or not self.ai_assistant.has_available_provider():
            logger.warning("AI kullanılamıyor: API key yok.")
            return set()
        filtered_words = [
            w for w in word_list
            if len(w) > 2 and w.isalpha() and w.lower() not in self.COMMON_WORDS
        ]
        if len(filtered_words) < 3:
            return set()
        sample = random.sample(filtered_words, min(sample_size, len(filtered_words)))
        prompt = f"""
        Aşağıdaki kelimelerin hangileri İngilizce'de çok sık kullanılan (yüksek frekanslı) kelimelerdir?
        Sadece o kelimelerin ismini yaz, her birini yeni satırda, başka hiçbir açıklama ekleme.
        Liste:
        {', '.join(sample)}
        """
        response = self.ai_assistant.make_request(prompt, max_tokens=256, temperature=0.1)
        detected = set()
        if response:
            lines = response.strip().split('\n')
            for line in lines:
                word = re.sub(r'^[-*•\s]+', '', line).strip().lower()
                word = re.sub(r'[^a-z]', '', word)
                if len(word) > 1 and word in [w.lower() for w in sample]:
                    detected.add(word)
            logger.info(f"AI ile tespit edilen sık kelimeler: {detected}")
        return detected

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

    def process_sentence_analysis_result(self, sentence, analysis_result, provider="unknown") -> str:
        """Cümle analizi sonucunu işle ve kaydet"""
        try:
            # Analizi otomatik kaydet (tek kayıt mekanizması)
            success = self.save_sentence_analysis_to_toml(sentence, analysis_result, provider=provider)
            if success:
                logger.info("✅ Cümle analizi başarıyla kaydedildi")
            else:
                logger.warning("⚠️ Cümle analizi dosyaya kaydedilemedi")
            return analysis_result
        except (OSError, PermissionError, tomli.TOMLDecodeError, ValueError) as e:
            logger.error(f"❌ Cümle analizi işlenemedi: {e}")
            return f"Hata: Cümle analizi işlenemedi: {str(e)}"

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

    def debug_cohere_parsing(self, content) -> None:
        """Cohere parsing sorunlarını debug et"""
        logger.debug("=== COHERE PARSING DEBUG ===")
        
        # Cümle çıkarımı
        sentence = self.extract_english_sentence_universal(content)
        logger.debug(f"Cümle bulundu: {sentence}")
        
        # Kelime çiftleri
        word_pairs = self.extract_word_pairs_universal_enhanced(content)
        logger.debug(f"Kelime çiftleri bulundu: {len(word_pairs)}")
        for pair in word_pairs:
            logger.debug(f"  - {pair['english']} = {pair['turkish']}")
        
        # Ham tablo verisi
        table_matches = re.findall(r'\|\s*([^|\n]+?)\s*\|\s*([^|\n]+?)\s*\|\s*([^|\n]+?)\s*\|', content)
        logger.debug(f"Ham tablo satırları: {len(table_matches)}")
        for match in table_matches[:5]:  # İlk 5 satırı göster
            logger.debug(f"  - {match}")

    def _is_header_or_separator_row(self, english: str, turkish: str, sentence: str) -> bool:
        """Header ve separator satırlarını tespit eder"""
        
        # Boş alan kontrolü
        if not english or not turkish:
            return True
        
        english_lower = english.lower().strip()
        turkish_lower = turkish.lower().strip()
        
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

    def get_sentence_analysis_from_file(self, sentence: str) -> str:
        """kelimeler.toml'den cümle analizini yeniden oluşturur.

        Eski kod `analysis_result` anahtarını arıyordu — bu alan hiç yazılmıyor.
        Yeni kod kaydedilen gerçek alanlardan metni yeniden inşa eder.
        """
        if not sentence:
            return ""

        search_norm = re.sub(r'\s+', ' ', sentence.strip().lower())

        try:
            filepath = data_path("kelimeler.toml")
            if not os.path.exists(filepath):
                return ""

            data = self._load_toml_safe(filepath)
            if not data:
                return ""

            logger.info(f"🔍 TOML'da {len(data)} entry aranıyor...")

            for key, value in data.items():
                if not isinstance(value, dict):
                    continue
                stored = value.get('original_sentence', '')
                if not stored:
                    continue
                stored_norm = re.sub(r'\s+', ' ', stored.strip().lower())

                if stored_norm == search_norm:
                    logger.info(f"✅ Analiz bulundu: key={key}")
                    return self._reconstruct_analysis_text(value)

        except (OSError, PermissionError, tomli.TOMLDecodeError, ValueError) as e:
            logger.warning(f"kelimeler.toml okuma hatası: {e}")

        logger.info(f"⚠️ Analiz bulunamadı: '{sentence[:50]}...'")
        return ""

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

class WordExplanationViewer:
    def __init__(self, parent, data_loader=None):
        self.parent = parent
        self.explanations = {}
        self.ai_assistant = None
        self.cache_manager = CacheManager()
        self.data_loader = data_loader

    def set_ai_assistant(self, ai_assistant) -> None:
        self.ai_assistant = ai_assistant

    def load_explanations_file(self) -> None:
        file_path = filedialog.askopenfilename(
            title="Kelime Açıklamaları Dosyasını Seçin",
            filetypes=[("TOML files", "*.toml")])
        if not file_path:
            return False
        return self.load_explanations_from_path(file_path)

    def load_explanations_from_path(self, file_path) -> None:
        if not file_path or not os.path.isfile(file_path):
            return False
        try:
            with open(file_path, 'r', encoding='utf-8') as file:
                content = file.read()
            self.explanations = self.parse_explanations(content)
            messagebox.showinfo("Başarılı", f"{len(self.explanations)} kelime açıklaması yüklendi!\n({os.path.basename(file_path)})")
            return True
        except (OSError, PermissionError, tomli.TOMLDecodeError, ValueError) as e:
            messagebox.showerror("Hata", f"Açıklama dosyası okunurken hata oluştu: {e}")
            return False

    def parse_explanations(self, content) -> dict:
        explanations = {}
        word_pattern = re.compile(
            r'''word\s*=\s*"([^"]+)"''',
            re.IGNORECASE | re.DOTALL)
        KNOWN_HEADERS = [
            'Görsel İlişkilendirme',
            'Açıklama',
            'Eş Anlamlılar',
            'Zıt Anlamlılar',
            'Örnek Cümleler',
            'Kullanıldığı Bağlamlar',
            'Tohum Anlamı',
        ]
        header_pattern = '|'.join(re.escape(h) for h in KNOWN_HEADERS)
        
        for m in word_pattern.finditer(content):
            word_raw = m.group(1).strip()
            # Find content after word= line
            start_idx = m.end()
            next_word_match = word_pattern.search(content, start_idx)
            if next_word_match:
                block = content[start_idx:next_word_match.start()].strip()
            else:
                block = content[start_idx:].strip()
            word = re.sub(r'[^\w\s]', '', word_raw).strip().lower()
            word = word.split()[0] if word else ''
            explanation_text = block
            parts = re.split(rf'({header_pattern}):', block.strip(), flags=re.IGNORECASE)
            sections = {}
            i = 0
            while i < len(parts):
                part = parts[i].strip()
                matched_header = None
                for header in KNOWN_HEADERS:
                    if part.lower() == header.lower():
                        matched_header = header
                        break
                if matched_header and i + 1 < len(parts):
                    sections[matched_header] = parts[i + 1].strip()
                    i += 2
                else:
                    i += 1
            parts_list = []
            if sections.get('Görsel İlişkilendirme'):
                parts_list.append("Görsel İlişkilendirme:\n" + sections['Görsel İlişkilendirme'])
            if sections.get('Açıklama'):
                parts_list.append("Açıklama:\n" + sections['Açıklama'])
            explanation_text = "\n".join(parts_list) if parts_list else block.strip()
            explanation_text = re.sub(r'\n{3,}', '\n', explanation_text)
            explanation_text = explanation_text.strip()
            if explanation_text and word:
                explanations[word] = explanation_text
        if not explanations:
            alt_pattern = re.compile(r'word\s*=\s*"([^"]+)"', re.DOTALL | re.IGNORECASE)
            alt_matches = list(alt_pattern.finditer(content))
            for i, m in enumerate(alt_matches):
                word = m.group(1).strip().lower()
                word = re.sub(r'[^\w\s]', '', word).strip()
                word = word.split()[0] if word else ''
                # Find content after word= line
                start_idx = m.end()
                next_word_match = alt_matches[i + 1] if i + 1 < len(alt_matches) else None
                if next_word_match:
                    block = content[start_idx:next_word_match.start()].strip()
                else:
                    block = content[start_idx:].strip()
                if len(block) > 10 and word:
                    explanations[word] = block
        normalized = {}
        for k, v in explanations.items():
            nk = ' '.join(k.split()).lower()
            normalized[nk] = v.strip()
        return normalized

    def clean_explanation_text(self, text) -> str:
        if not text:
            return text
        text = text.replace('\r\n', '\n').replace('\r', '\n').strip()

        # TOML formatını doğal metne çevir
        lines = []
        for line in text.split('\n'):
            stripped = line.strip()
            if re.match(r'^[A-Za-z_][A-Za-z0-9_]*\s*=\s*["\']', stripped):
                # key = value formatı → sadece value
                parts = stripped.split('=', 1)
                if len(parts) == 2:
                    value = parts[1].strip().strip('"').strip("'")
                    if value:
                        lines.append(value)
                continue
            # Köşeli parantez placeholder'ları temizle
            if '[' in stripped and ']' in stripped:
                continue
            if stripped:
                lines.append(stripped)

        text = '\n'.join(lines)

        # Tekrarlanan satırları temizle
        paragraphs = re.split(r'\n\s*\n+', text)
        seen = set()
        new_pars = []
        for p in paragraphs:
            p_norm = '\n'.join([line.strip() for line in p.split('\n')]).strip()
            if not p_norm:
                continue
            if p_norm not in seen:
                seen.add(p_norm)
                new_pars.append(p_norm)
        cleaned = '\n'.join(new_pars)
        lines = []
        prev = None
        for line in cleaned.split('\n'):
            cur = line.strip()
            if cur == prev:
                continue
            lines.append(line)
            prev = cur
        return '\n'.join(lines).strip()

    def get_ai_explanation_for_word_in_context(self, word, sentence) -> str:
        word_lower = word.lower().strip()
        cache_key = "ctx_" + re.sub(r'[^\w]', '_', word_lower)

        # 1) Önce önbelleğe bak: AI kapalıyken veya çevrimdışıyken kayıtlı açıklama gösterilir
        try:
            cache = self.load_explanations_cache(self.EXPLANATION_CACHE_FILE)
            cached = cache.get(cache_key)
            if isinstance(cached, dict) and cached.get("explanation"):
                return f"{cached['explanation']}\n\n📦 Önbellekten gösteriliyor (çevrimdışı)."
        except Exception as e:
            logger.warning(f"Bağlam önbelleği okunamadı ({word}): {e}")

        prompt = f"""
        Aşağıdaki cümlede geçen '{word}' kelimesini şu formatta açıkla:
        Görsel İlişkilendirme: [Kelimeyi hatırlamak için Türk öğrencilerin anlayacağı bir görsel ipucu ver. Metafor veya hayal gücü kullan.]
        Açıklama: [Kelimenin bu cümledeki anlamı, bağlamı ve önemi hakkında 2-3 cümlelik bir açıklama yap. Dini, tarihsel veya duygusal bağlam varsa ekle.]
        Cümle: "{sentence}"
        """
        if self.ai_assistant and self.ai_assistant.has_available_provider():
            response = self.ai_assistant.make_request(prompt, max_tokens=512, system=SYSTEM_PROMPT)
            if response:
                try:
                    cache = self.load_explanations_cache(self.EXPLANATION_CACHE_FILE)
                    cache[cache_key] = {
                        "sentence": sentence or "",
                        "explanation": response,
                    }
                    self.save_explanations_cache(cache, self.EXPLANATION_CACHE_FILE)
                except Exception as e:
                    logger.warning(f"Bağlam önbelleğe kaydedilemedi ({word}): {e}")
                return response
        return "AI açıklaması alınamadı."

    def save_ai_content_auto(self, word, content, content_type="general") -> None:
        """AI içeriğini TOML dosyasına güvenle ekler.

        Triple-quote ve özel karakter sorunları json.dumps ile engellenir.
        Benzersiz section key ile duplicate section hatası önlenir.
        """
        type_to_file = {
            "core_meaning": "zaman_gezgini_analizleri.toml",
            "explanation": "ai_aciklamalar.toml",
            "quiz": "ai_quiz_icerikleri.toml",
            "story": "ai_hikaye_icerikleri.toml",
            "plan": "ai_ogrenme_planlari.toml",
            "sentence_analysis": "kelimeler.toml",
        }
        filename = data_path(type_to_file.get(content_type, "ai_uretilen_icerikler.toml"))
        timestamp = time.strftime("%Y-%m-%d %H:%M:%S")
        # Benzersiz section key: KELIME_unixts → duplicate imkansız
        safe_word = re.sub(r'[^A-Za-z0-9_]', '_', word.upper())
        section_key = f"{safe_word}_{int(time.time())}"
        # json.dumps: """ / \\ / \n / \t / kontrol karakterleri hepsini kaçışlar
        safe_content = json.dumps(content, ensure_ascii=False)
        try:
            file_exists = os.path.exists(filename)
            file_is_empty = file_exists and os.path.getsize(filename) == 0
            with open(filename, 'a', encoding='utf-8') as f:
                if not file_exists or file_is_empty:
                    title_map = {
                        "core_meaning": "Zaman Gezgini Analizleri",
                        "explanation": "AI Kelime Açıklamaları",
                        "quiz": "AI Quiz İçerikleri",
                        "story": "AI Hikaye İçerikleri",
                        "plan": "AI Öğrenme Planları",
                        "sentence_analysis": "AI Cümle Analizleri",
                    }
                    title = title_map.get(content_type, "AI Üretilmiş İçerikler")
                    f.write(f"# {title}\n")
                    f.write(f"# Format: TOML\n")
                    f.write(f"#\n")
                f.write(f"\n[{section_key}]\n")
                f.write(f'timestamp = "{timestamp}"\n')
                f.write(f'content = {safe_content}\n')
            logger.info(f"✅ AI içeriği kaydedildi: {filename} [{section_key}]")
            return True
        except (OSError, PermissionError) as e:
            logger.error(f"❌ AI içeriği kaydedilemedi ({content_type}): {e}")
            return False

    def save_combined_explanations(self, word, local_content, ai_content) -> bool:
        """Yerel ve AI açıklamalarını birleşik TOML dosyasına ekler."""
        invalid = {
            "Yükleniyor...",
            "Bu kelime için yerel açıklama bulunamadı.",
            "AI açıklamaları yükleniyor...",
            "AI kullanılamıyor. API key ayarlayın.",
        }
        local_valid = bool(local_content and local_content.strip()
                           and local_content not in invalid)
        ai_valid = bool(ai_content and ai_content.strip()
                           and ai_content not in invalid)
        if not local_valid and not ai_valid:
            return False
        timestamp = time.strftime("%Y-%m-%d %H:%M:%S")
        filename = data_path("birlesik_aciklamalar.toml")
        safe_word = re.sub(r'[^A-Za-z0-9_]', '_', word.upper())
        section_key = f"{safe_word}_{int(time.time())}"
        try:
            file_exists = os.path.exists(filename)
            file_is_empty = file_exists and os.path.getsize(filename) == 0
            with open(filename, 'a', encoding='utf-8') as f:
                if not file_exists or file_is_empty:
                    f.write("# Birleşik Açıklamalar\n")
                    f.write("# Format: TOML\n")
                    f.write("#\n")
                f.write(f"\n[{section_key}]\n")
                f.write(f'timestamp = "{timestamp}"\n')
                if local_valid:
                    f.write(f'local_content = {json.dumps(local_content, ensure_ascii=False)}\n')
                if ai_valid:
                    f.write(f'ai_content = {json.dumps(ai_content, ensure_ascii=False)}\n')
            logger.info(f"✅ Birleşik açıklama kaydedildi: {filename} [{section_key}]")
            return True
        except (OSError, PermissionError) as e:
            logger.error(f"❌ Birleşik açıklama kaydedilemedi: {e}")
            return False

    def generate_explanations(self, word, local_content, ai_content) -> str:
        """Yerel ve AI açıklamalarını birleştirerek otomatik kaydet"""
        return self.save_combined_explanations(word, local_content, ai_content)

    def show_ai_content_popup(self, word, sentence):
        """AI içeriğini popup pencerede göster"""
        if not self.ai_assistant:
            messagebox.showerror("Hata", "AI asistanı başlatılamadı!")
            return

        loading = tk.Toplevel(self.parent)
        loading.title("AI Yükleniyor...")
        loading.geometry("300x80")
        loading.configure(bg="#f8f9fa")
        tk.Label(loading, text="AI içeriği yükleniyor...",
                 font=("Arial", 11), bg="#f8f9fa").pack(expand=True, pady=20)
        loading.update()

        def _load_in_background():
            content = self.load_ai_enrichment(word, sentence)
            # UI güncellemesi ana thread'e
            loading.after(0, lambda c=content: _show_popup(c))

        def _show_popup(content):
            try:
                if loading.winfo_exists():
                    loading.destroy()
            except tk.TclError:
                pass

            if content:
                content_text = ""
                if content.get("visual_hint"):
                    content_text += f"Görsel İpucu: {content['visual_hint']}\n"
                if content.get("explanation"):
                    content_text += f"Açıklama:\n{content['explanation']}\n"
                if content.get("synonyms"):
                    content_text += f"Eş/Zıt Anlamlılar:\n{content['synonyms']}\n"
                if content.get("examples"):
                    content_text += "Örnek Cümleler:\n"
                    for ex in content["examples"]:
                        content_text += f"- {ex}\n"
                self.save_ai_content_auto(word, content_text, "explanation")

            popup = tk.Toplevel(self.parent)
            popup.title(f"AI: {word.capitalize()}")
            popup.geometry("600x500")
            popup.configure(bg="#f8f9fa")
            popup.rowconfigure(0, weight=1)
            popup.rowconfigure(1, weight=0)
            popup.columnconfigure(0, weight=1)

            text_frame = tk.Frame(popup, bg="#f8f9fa")
            text_frame.grid(row=0, column=0, sticky="nsew", padx=10, pady=(10, 5))

            content_display = scrolledtext.ScrolledText(text_frame, wrap=tk.WORD, font=("Arial", 11),
                                                         bg="white", fg="#2c3e50", padx=10, pady=10)
            content_display.pack(fill="both", expand=True)

            if content:
                if content.get("visual_hint"):
                    content_display.insert(tk.END, f"Görsel İpucu: {content['visual_hint']}\n\n", "bold")
                if content.get("explanation"):
                    content_display.insert(tk.END, f"Açıklama:\n{content['explanation']}\n\n")
                if content.get("synonyms"):
                    content_display.insert(tk.END, f"Eş/Zıt Anlamlılar:\n{content['synonyms']}\n\n")
                if content.get("examples"):
                    content_display.insert(tk.END, "Örnek Cümleler:\n")
                    for ex in content["examples"]:
                        content_display.insert(tk.END, f"- {ex}\n")
            else:
                content_display.insert(tk.END, "AI içeriği alınamadı.")

            content_display.config(state="disabled")

            button_frame = tk.Frame(popup, bg="#f8f9fa")
            button_frame.grid(row=1, column=0, sticky="ew", padx=10, pady=(5, 10))

            close_btn = tk.Button(button_frame, text="Kapat", command=popup.destroy,
                               font=("Arial", 11), bg="#e74c3c", fg="white", padx=20, pady=5)
            close_btn.pack(side=tk.RIGHT)

        threading.Thread(target=_load_in_background, daemon=True).start()

    def load_ai_enrichment(self, word, sentence):
        """AI'dan zenginleştirilmiş içerik yükler"""
        if not self.ai_assistant:
            return {}
        try:
            explanation = self.ai_assistant.explain_word_usage(word, sentence)
            synonyms = self.ai_assistant.get_synonyms_antonyms(word)
            examples = self.ai_assistant.generate_example_sentences(word, count=2)
            visual_hint = self.generate_visual_hint_from_ai(word, sentence)
            return {
                "explanation": explanation,
                "synonyms": synonyms,
                "examples": examples,
                "visual_hint": visual_hint
            }
        except (ConnectionError, TimeoutError, ValueError) as e:
            logger.error(f"AI zenginleştirme hatası: {e}", exc_info=True)
            return {}

    def generate_visual_hint_from_ai(self, word, sentence) -> str:
        """✅ GÜNCELLENDİ v99: prompts_v99 modülü kullanılıyor - optimize edilmiş görsel ipucu"""
        prompt = build_visual_hint_prompt(word, sentence or "")
        if self.ai_assistant and self.ai_assistant.has_available_provider():
            response = self.ai_assistant.make_request(prompt, max_tokens=200, system=SYSTEM_PROMPT)
            if response:
                return response.strip()
        return ""

    def show_explanation_window(self, word, sentence=None) -> None:
        word_lower = word.lower().strip()
        word_lower = re.sub(r'[^\w\s]', '', word_lower)
        explanation_window = tk.Toplevel(self.parent)
        explanation_window.title(f"Kelime Açıklaması: {word_lower.capitalize()}")
        explanation_window.geometry("800x600")
        explanation_window.configure(bg="#f8f9fa")
        main_frame = tk.Frame(explanation_window, bg="#f8f9fa", padx=20, pady=20)
        main_frame.pack(fill=tk.BOTH, expand=True)

        title_label = tk.Label(main_frame, text=f"{word_lower.capitalize()} - Detaylı Açıklama",
                              font=("Arial", 16, "bold"), bg="#f8f9fa", fg="#2c3e50")
        title_label.pack(pady=(0, 15))
        notebook = ttk.Notebook(main_frame)
        notebook.pack(fill="both", expand=True, pady=(0, 15))
        local_frame = ttk.Frame(notebook, padding=10)
        notebook.add(local_frame, text="Yerel Açıklamalar")
        ai_frame = ttk.Frame(notebook, padding=10)
        notebook.add(ai_frame, text="AI Açıklamalar")
        zaman_frame = ttk.Frame(notebook, padding=10)
        notebook.add(zaman_frame, text="🚀 Zaman Gezgini")
        ai_content_frame = ttk.Frame(notebook, padding=10)
        notebook.add(ai_content_frame, text="AI İçeriği Göster")

        local_text = scrolledtext.ScrolledText(local_frame, font=("Arial", 11), wrap="word")
        local_text.pack(fill="both", expand=True)
        local_text.insert("1.0", "Yükleniyor...")
        local_text.config(state="disabled")
        ai_text = scrolledtext.ScrolledText(ai_frame, font=("Arial", 11), wrap="word")
        ai_text.pack(fill="both", expand=True)
        ai_text.insert("1.0", "AI açıklamaları yükleniyor...")
        ai_text.config(state="disabled")
        zaman_text = scrolledtext.ScrolledText(zaman_frame, font=("Arial", 11), wrap="word")
        zaman_text.pack(fill="both", expand=True)
        zaman_text.insert("1.0", "Zaman Gezgini yükleniyor...")
        zaman_text.config(state="disabled")
        ai_content_text = scrolledtext.ScrolledText(ai_content_frame, font=("Arial", 11), wrap="word")
        ai_content_text.pack(fill="both", expand=True)
        ai_content_text.insert("1.0", "AI içeriği yükleniyor...")
        ai_content_text.config(state="disabled")

        # Butonlar için sabit alt frame (scrollbar dışında)
        button_frame = tk.Frame(main_frame, bg="#f8f9fa")
        button_frame.pack(fill="x", pady=10)
        save_button = tk.Button(button_frame, text="💾 Tüm Açıklamaları Kaydet",
                               command=lambda: self.save_all_explanations_manual(word, local_text, ai_text, zaman_text, ai_content_text),
                               font=("Arial", 11), bg="#27ae60", fg="white", padx=20, pady=5)
        save_button.pack(side=tk.LEFT, padx=5)
        close_button = tk.Button(button_frame, text="Kapat", command=explanation_window.destroy,
                               font=("Arial", 11), bg="#e74c3c", fg="white", padx=20, pady=5)
        close_button.pack(side=tk.RIGHT, padx=20)
        self.center_window(explanation_window)
        def load_contents():
            final_local_content = ""
            ai_content = ""
            # YEREL AÇIKLAMALARI YÜKLE
            if sentence:
                ai_contextual_explanation = self.get_ai_explanation_for_word_in_context(word, sentence)
                if "AI açıklaması alınamadı" not in ai_contextual_explanation:
                    final_local_content = ai_contextual_explanation
                else:
                    explanation_text = ""
                    if word_lower in self.explanations:
                        explanation_text = self.clean_explanation_text(self.explanations.get(word_lower, ""))
                    if explanation_text:
                        final_local_content = explanation_text
                    else:
                        final_local_content = ai_contextual_explanation
            else:
                explanation_text = ""
                if word_lower in self.explanations:
                    explanation_text = self.clean_explanation_text(self.explanations.get(word_lower, ""))
                else:
                    candidates = difflib.get_close_matches(word_lower, list(self.explanations.keys()), n=3, cutoff=0.7)
                    if candidates:
                        explanation_text = f"Tam eşleşme bulunamadı. Benzer kelimeler:\n"
                        for cand in candidates:
                            explanation_text += f"{cand}: {self.explanations.get(cand, '')[:100]}...\n"
                    else:
                        explanation_text = "Bu kelime için yerel açıklama bulunamadı."
                final_local_content = explanation_text
            try:
                if explanation_window.winfo_exists():
                    explanation_window.after(0, lambda: self.update_text_widget(local_text, final_local_content))
            except tk.TclError:
                pass
            # AI AÇIKLAMALARINI YÜKLE
            if self.ai_assistant and self.ai_assistant.has_available_provider():
                general_ai_explanation = self.ai_assistant.explain_word_usage(word, sentence)
                synonyms = self.ai_assistant.get_synonyms_antonyms(word)
                examples = self.ai_assistant.generate_example_sentences(word, 2)
                ai_content = f"🤖 Genel Açıklama:\n{general_ai_explanation}\n"
                ai_content += f"🔗 Eş/Zıt Anlamlılar:\n{synonyms}\n"
                ai_content += "🔤 Örnek Cümleler:\n"
                for ex in examples:
                    ai_content += f"• {ex}\n"
                # Çevrimdışı kullanım için önbelleğe kaydet
                self._save_word_to_cache(word_lower, {
                    "explanation": general_ai_explanation or "",
                    "synonyms": synonyms if isinstance(synonyms, str) else "\n".join(synonyms or []),
                    "examples": list(examples or []),
                })
                try:
                    if explanation_window.winfo_exists():
                        # HATA-O16: Early binding ile değeri yakala
                        explanation_window.after(0, lambda c=ai_content: self.update_text_widget(ai_text, c))
                except tk.TclError:
                    pass
            else:
                cached = self.get_cached_explanation(word_lower)
                if isinstance(cached, dict) and cached.get("explanation"):
                    ai_content = "📦 Çevrimdışı mod: önbellekteki kayıtlı açıklama\n\n"
                    ai_content += f"🤖 Genel Açıklama:\n{cached.get('explanation')}\n"
                    if cached.get("synonyms"):
                        ai_content += f"🔗 Eş/Zıt Anlamlılar:\n{cached.get('synonyms')}\n"
                    cached_examples = cached.get("examples") or []
                    if cached_examples:
                        ai_content += "🔤 Örnek Cümleler:\n"
                        for ex in cached_examples:
                            ai_content += f"• {ex}\n"
                else:
                    ai_content = "AI kullanılamıyor (çevrimdışı) ve bu kelime için önbellekte kayıt yok."
                try:
                    if explanation_window.winfo_exists():
                        # HATA-O16: Early binding ile değeri yakala
                        explanation_window.after(0, lambda c=ai_content: self.update_text_widget(ai_text, c))
                except tk.TclError:
                    pass
            # ZAMAN GEZGİNİ İÇERİĞİNİ YÜKLE
            if self.ai_assistant and self.ai_assistant.has_available_provider():
                try:
                    core_meaning = self.ai_assistant.get_core_meaning(word)
                    
                    provider_name = self.ai_assistant.client_preference.upper()
                    if provider_name == "OLLAMA":
                        model_name = self.ai_assistant.ollama_model
                    elif provider_name == "COHERE":
                        model_name = self.ai_assistant.cohere_model
                    else:
                        model_name = "Bilinmeyen"
                    
                    zaman_content = f"📊 Model: {provider_name} | {model_name}\n\n{core_meaning}"
                    self.save_ai_content_auto(word, core_meaning, "core_meaning")
                    
                    try:
                        if explanation_window.winfo_exists():
                            explanation_window.after(0, lambda c=zaman_content: self.update_text_widget(zaman_text, c))
                    except tk.TclError:
                        pass
                except (ConnectionError, TimeoutError, ValueError) as e:
                    zaman_content = f"Zaman Gezgini içeriği alınamadı: {str(e)}"
                    try:
                        if explanation_window.winfo_exists():
                            explanation_window.after(0, lambda c=zaman_content: self.update_text_widget(zaman_text, c))
                    except tk.TclError:
                        pass
            else:
                zaman_content = self.get_cached_core_meaning(word)
                if zaman_content:
                    zaman_content = "📦 Çevrimdışı mod: kayıtlı Zaman Gezgini analizi\n\n" + zaman_content
                else:
                    zaman_content = "AI kullanılamıyor (çevrimdışı) ve bu kelime için kayıtlı Zaman Gezgini analizi yok."
                try:
                    if explanation_window.winfo_exists():
                        explanation_window.after(0, lambda c=zaman_content: self.update_text_widget(zaman_text, c))
                except tk.TclError:
                    pass
            # AI İÇERİĞİNİ YÜKLE (AI İçeriği Göster sekmesi için)
            ai_enrichment_content = self.load_ai_enrichment(word, sentence)
            if ai_enrichment_content:
                content_text = ""
                if ai_enrichment_content.get("visual_hint"):
                    content_text += f"Görsel İpucu: {ai_enrichment_content['visual_hint']}\n\n"
                if ai_enrichment_content.get("explanation"):
                    content_text += f"Açıklama:\n{ai_enrichment_content['explanation']}\n\n"
                if ai_enrichment_content.get("synonyms"):
                    content_text += f"Eş/Zıt Anlamlılar:\n{ai_enrichment_content['synonyms']}\n\n"
                if ai_enrichment_content.get("examples"):
                    content_text += "Örnek Cümleler:\n"
                    for ex in ai_enrichment_content["examples"]:
                        content_text += f"- {ex}\n"
                try:
                    if explanation_window.winfo_exists():
                        explanation_window.after(0, lambda c=content_text: self.update_text_widget(ai_content_text, c))
                except tk.TclError:
                    pass
            else:
                try:
                    if explanation_window.winfo_exists():
                        explanation_window.after(0, lambda: self.update_text_widget(ai_content_text, "AI içeriği alınamadı."))
                except tk.TclError:
                    pass
            # OTOMATIK BIRLESIK KAYDETME
            try:
                if explanation_window.winfo_exists():
                    # HATA-O16: Early binding ile değerleri yakala
                    explanation_window.after(100, lambda flc=final_local_content, ac=ai_content: self.save_combined_explanations(word, flc, ac))
            except tk.TclError:
                pass
        threading.Thread(target=load_contents, daemon=True).start()

    def save_all_explanations_manual(self, word, local_text_widget, ai_text_widget, zaman_text_widget, ai_content_text_widget) -> None:
        """Manuel kaydetme butonu için - tüm 4 sekme içeriklerini kaydeder"""
        try:
            local_text_widget.config(state="normal")
            local_content = local_text_widget.get("1.0", tk.END).strip()
            local_text_widget.config(state="disabled")
            ai_text_widget.config(state="normal")
            ai_content = ai_text_widget.get("1.0", tk.END).strip()
            ai_text_widget.config(state="disabled")
            zaman_text_widget.config(state="normal")
            zaman_content = zaman_text_widget.get("1.0", tk.END).strip()
            zaman_text_widget.config(state="disabled")
            ai_content_text_widget.config(state="normal")
            ai_enrichment_content = ai_content_text_widget.get("1.0", tk.END).strip()
            ai_content_text_widget.config(state="disabled")
            
            success = self.save_all_four_sections(word, local_content, ai_content, zaman_content, ai_enrichment_content)
            if success:
                messagebox.showinfo("Başarılı", "Tüm açıklamalar data/birlesik_aciklamalar.toml dosyasına kaydedildi!")
            else:
                messagebox.showwarning("Uyarı", "Kaydedilecek geçerli içerik bulunamadı!")
        except (OSError, PermissionError) as e:
            messagebox.showerror("Hata", f"Açıklamalar kaydedilemedi: {str(e)}")

    def save_all_four_sections(self, word, local_content, ai_content, zaman_content, ai_enrichment_content) -> bool:
        """Tüm 4 sekme içeriğini ayrı ayrı kaydeder"""
        invalid = {
            "Yükleniyor...",
            "Bu kelime için yerel açıklama bulunamadı.",
            "AI açıklamaları yükleniyor...",
            "AI kullanılamıyor.",
            "Zaman Gezgini yükleniyor...",
            "AI içeriği yükleniyor...",
        }
        
        timestamp = time.strftime("%Y-%m-%d %H:%M:%S")
        safe_word = re.sub(r'[^A-Za-z0-9_]', '_', word.upper())
        
        # Yerel açıklamaları kaydet
        if local_content and local_content.strip() and local_content not in invalid:
            filename = data_path("birlesik_aciklamalar.toml")
            section_key = f"{safe_word}_LOCAL_{int(time.time())}"
            try:
                with open(filename, 'a', encoding='utf-8') as f:
                    f.write(f"\n[{section_key}]\n")
                    f.write(f'timestamp = "{timestamp}"\n')
                    f.write(f'type = "local"\n')
                    f.write(f'content = {json.dumps(local_content, ensure_ascii=False)}\n')
            except (OSError, PermissionError) as e:
                logger.error(f"Yerel açıklama kaydedilemedi: {e}")

        # AI açıklamalarını kaydet
        if ai_content and ai_content.strip() and ai_content not in invalid:
            filename = data_path("birlesik_aciklamalar.toml")
            section_key = f"{safe_word}_AI_{int(time.time())}"
            try:
                with open(filename, 'a', encoding='utf-8') as f:
                    f.write(f"\n[{section_key}]\n")
                    f.write(f'timestamp = "{timestamp}"\n')
                    f.write(f'type = "ai"\n')
                    f.write(f'content = {json.dumps(ai_content, ensure_ascii=False)}\n')
            except (OSError, PermissionError) as e:
                logger.error(f"AI açıklama kaydedilemedi: {e}")

        # Zaman gezgini içeriğini kaydet
        if zaman_content and zaman_content.strip() and zaman_content not in invalid:
            filename = data_path("birlesik_aciklamalar.toml")
            section_key = f"{safe_word}_ZAMAN_{int(time.time())}"
            try:
                with open(filename, 'a', encoding='utf-8') as f:
                    f.write(f"\n[{section_key}]\n")
                    f.write(f'timestamp = "{timestamp}"\n')
                    f.write(f'type = "zaman"\n')
                    f.write(f'content = {json.dumps(zaman_content, ensure_ascii=False)}\n')
            except (OSError, PermissionError) as e:
                logger.error(f"Zaman gezgini kaydedilemedi: {e}")

        # AI enrichment içeriğini kaydet
        if ai_enrichment_content and ai_enrichment_content.strip() and ai_enrichment_content not in invalid:
            filename = data_path("birlesik_aciklamalar.toml")
            section_key = f"{safe_word}_ENRICHMENT_{int(time.time())}"
            try:
                with open(filename, 'a', encoding='utf-8') as f:
                    f.write(f"\n[{section_key}]\n")
                    f.write(f'timestamp = "{timestamp}"\n')
                    f.write(f'type = "enrichment"\n')
                    f.write(f'content = {json.dumps(ai_enrichment_content, ensure_ascii=False)}\n')
            except (OSError, PermissionError) as e:
                logger.error(f"AI enrichment kaydedilemedi: {e}")

        # En az biri kaydedildiyse true döndür
        return bool((local_content and local_content.strip() and local_content not in invalid) or
                   (ai_content and ai_content.strip() and ai_content not in invalid) or
                   (zaman_content and zaman_content.strip() and zaman_content not in invalid) or
                   (ai_enrichment_content and ai_enrichment_content.strip() and ai_enrichment_content not in invalid))

    def update_text_widget(self, text_widget, content) -> None:
        """Text widget'ını güncelle"""
        text_widget.config(state="normal")
        text_widget.delete("1.0", tk.END)
        text_widget.insert("1.0", content)
        text_widget.config(state="disabled")

    def center_window(self, window) -> None:
        try:
            if not window.winfo_exists():
                return
        except tk.TclError:
            return
        window.update_idletasks()
        width = window.winfo_width()
        height = window.winfo_height()
        x = (window.winfo_screenwidth() // 2) - (width // 2)
        y = (window.winfo_screenheight() // 2) - (height // 2)
        window.geometry(f"{width}x{height}+{x}+{y}")

    EXPLANATION_CACHE_FILE = "ai_explanations_cache.toml"

    def get_cached_explanation(self, word) -> Optional[str]:
        cache = self.load_explanations_cache(self.EXPLANATION_CACHE_FILE)
        return cache.get(word.lower().strip(), None)

    def _save_word_to_cache(self, word_lower, entry) -> None:
        """Kelime açıklamasını çevrimdışı kullanım için önbelleğe kaydet."""
        try:
            cache = self.load_explanations_cache(self.EXPLANATION_CACHE_FILE)
            cache[word_lower] = entry
            self.save_explanations_cache(cache, self.EXPLANATION_CACHE_FILE)
        except Exception as e:
            logger.warning(f"Kelime önbelleğe kaydedilemedi ({word_lower}): {e}")

    def get_cached_core_meaning(self, word) -> Optional[str]:
        """zaman_gezgini_analizleri.toml içindeki kelimeye ait son kaydı döndür."""
        try:
            path = data_path("zaman_gezgini_analizleri.toml")
            if not os.path.exists(path):
                return None
            try:
                import tomllib
            except ImportError:
                import tomli as tomllib
            with open(path, "rb") as f:
                data = tomllib.load(f)
            prefix = re.sub(r'[^A-Za-z0-9_]', '_', word.upper()) + "_"
            matches = [
                (key, val.get("content"))
                for key, val in data.items()
                if isinstance(val, dict) and key.startswith(prefix) and val.get("content")
            ]
            if not matches:
                return None
            matches.sort(key=lambda item: item[0])
            return matches[-1][1]
        except Exception as e:
            logger.warning(f"Kayıtlı Zaman Gezgini analizi okunamadı ({word}): {e}")
            return None

    def batch_generate_explanations(self, word_list, batch_size=10) -> dict:
        if not self.ai_assistant or not self.ai_assistant.has_available_provider():
            return {}
        cache_file = "ai_explanations_cache.toml"
        cache = self.load_explanations_cache(cache_file)
        words_to_process = [word for word in word_list if word.lower() not in cache]
        if not words_to_process:
            return cache
        results = {}
        for i in range(0, len(words_to_process), batch_size):
            batch = words_to_process[i:i+batch_size]
            prompt = self.create_batch_prompt(batch)
            response = self.ai_assistant.make_request(prompt, max_tokens=4096, temperature=0.3)
            if response:
                batch_results = self.parse_batch_response(response, batch)
                results.update(batch_results)
                cache.update(batch_results)
                self.save_explanations_cache(cache, cache_file)
            else:
                logger.warning(f"Toplu istek başarısız: {batch}")
        return cache

    def create_batch_prompt(self, word_list) -> str:
        """✅ GÜNCELLENDİ v99: prompts_v99 modülü kullanılıyor - TOML formatı"""
        if PROMPTS_V99_AVAILABLE:
            return build_batch_prompt(word_list)
        else:
            # Fallback to old text format for backward compatibility
            prompt = """Aşağıdaki kelimelerin her biri için TÜRKÇE olarak şu formatı kullanarak açıklama üret:
---
Kelime: [kelime]
Görsel İpucu: [Kısa, yaratıcı görsel benzetme]
Açıklama: [2-3 cümlelik kullanım açıklaması]
Eş Anlamlılar: [eş anlamlılar]
Zıt Anlamlılar: [zıt anlamlılar]
Örnek Cümleler:
- [Örnek cümle 1]
- [Örnek cümle 2]
---
Kelimeler:"""
            for word in word_list:
                prompt += f"\n{word}"
            return prompt

    def parse_batch_response(self, response, word_list) -> dict:
        """✅ GÜNCELLENDİ v99: TOML formatı parsing - tomllib kullanılıyor"""
        # If using v99 prompts, parse TOML format
        if PROMPTS_V99_AVAILABLE and response.strip().startswith('['):
            try:
                # Remove possible markdown fence
                clean = re.sub(r"```[a-z]*\n?", "", response).strip()
                try:
                    import tomllib
                except ImportError:
                    import tomli as tomllib
                data = tomllib.loads(clean)
                results = {}
                word_list_lower = [w.lower() for w in word_list]
                for key, value in data.items():
                    if key.lower() in word_list_lower:
                        # Map TOML fields to internal format
                        explanation = {
                            "visual_hint": value.get("gorsel_ipucu", ""),
                            "explanation": value.get("aciklama", ""),
                            "synonyms": value.get("es_anlamlilar", []),
                            "antonyms": value.get("zit_anlamlilar", []),
                            "examples": value.get("ornek_cumleler", [])
                        }
                        results[key.lower()] = explanation
                return results
            except (tomli.TOMLDecodeError, ValueError, TypeError) as e:
                logger.warning(f"Batch TOML parse hatası: {e}")
                # Fallback to old format parsing

        # Fallback: old text format parsing
        results = {}
        sections = response.split("---")
        for section in sections:
            lines = section.strip().split('\n')
            if len(lines) < 2:
                continue
            word_line = lines[0].strip()
            if not word_line.startswith("Kelime:"):
                continue
            word = word_line.replace("Kelime:", "").strip().lower()
            if word not in [w.lower() for w in word_list]:
                continue
            explanation = {
                "visual_hint": "",
                "explanation": "",
                "synonyms": "",
                "antonyms": "",
                "examples": []
            }
            for line in lines[1:]:
                if line.startswith("Görsel İpucu:"):
                    explanation["visual_hint"] = line.replace("Görsel İpucu:", "").strip()
                elif line.startswith("Açıklama:"):
                    explanation["explanation"] = line.replace("Açıklama:", "").strip()
                elif line.startswith("Eş Anlamlılar:"):
                    explanation["synonyms"] = line.replace("Eş Anlamlılar:", "").strip()
                elif line.startswith("Zıt Anlamlılar:"):
                    explanation["antonyms"] = line.replace("Zıt Anlamlılar:", "").strip()
                elif line.startswith("- "):
                    explanation["examples"].append(line.strip())
            results[word] = explanation
        return results

    def load_explanations_cache(self, cache_file) -> dict:
        """Önbelleği data/user klasöründen yükle"""
        # cache_file sadece dosya adıysa data/user yoluna ekle
        if not os.path.dirname(cache_file):
            cache_file = data_path(cache_file)
        
        if os.path.exists(cache_file) and cache_file.lower().endswith('.toml'):
            try:
                try:
                    import tomllib
                except ImportError:
                    import tomli as tomllib
                with open(cache_file, 'rb') as f:
                    data = tomllib.load(f)
                return data if isinstance(data, dict) else {}
            except (OSError, PermissionError, tomli.TOMLDecodeError, ValueError) as e:
                logger.error(f"Önbellek yüklenemedi: {e}")
                return {}

        return {}

    def save_explanations_cache(self, cache, cache_file) -> None:
        """Önbelleği data/user klasörüne kaydet"""
        try:
            # cache_file sadece dosya adıysa data/user yoluna ekle
            if not os.path.dirname(cache_file):
                cache_file = data_path(cache_file)
            if cache_file.lower().endswith('.toml'):
                try:
                    import tomli_w
                    with open(cache_file, 'wb') as f:
                        tomli_w.dump(cache, f)
                except ImportError:
                    with open(cache_file, 'w', encoding='utf-8') as f:
                        json.dump(cache, f, ensure_ascii=False, indent=2)
            else:
                with open(cache_file, 'w', encoding='utf-8') as f:
                    json.dump(cache, f, ensure_ascii=False, indent=2)
            logger.info(f"Önbellek kaydedildi: {cache_file}")
        except (OSError, PermissionError) as e:
            logger.error(f"Önbellek kaydedilemedi: {e}")

    def save_ai_explanations_to_toml(self, word_list, filename) -> bool:
        """AI açıklamalarını data/user klasörüne TOML formatında kaydet"""
        if not self.ai_assistant or not self.ai_assistant.has_available_provider():
            messagebox.showerror("Hata", "AI aktif değil. API key gerekli.")
            return False
        try:
            # filename sadece dosya adıysa data/user yoluna ekle
            if not os.path.dirname(filename):
                filename = data_path(filename)
            cache = self.batch_generate_explanations(word_list, batch_size=10)
            with open(filename, 'w', encoding='utf-8') as f:
                f.write("# AI Üretilmiş Kelime Açıklamaları\n")
                f.write("# Format: TOML (duzyazi, markdown yok)\n")
                f.write("#\n")
                for i, word in enumerate(word_list, 1):
                    explanation_data = cache.get(word.lower().strip(), None)
                    if not explanation_data:
                        continue
                    f.write(f"[{word.upper()}]\n")
                    if explanation_data.get("visual_hint"):
                        f.write(f'visual_hint = {_toml_str(explanation_data["visual_hint"])}\n')
                    if explanation_data.get("explanation"):
                        f.write(f'explanation = {_toml_str(explanation_data["explanation"])}\n')
                    synonyms = explanation_data.get("synonyms", "")
                    antonyms = explanation_data.get("antonyms", "")
                    if synonyms:
                        f.write(f'synonyms = "{synonyms}"\n')
                    if antonyms:
                        f.write(f'antonyms = "{antonyms}"\n')
                    if explanation_data.get("examples"):
                        f.write("examples = [\n")
                        for ex in explanation_data["examples"]:
                            f.write(f'  "{ex}",\n')
                        f.write("]\n")
                    f.write(f"\n")
            messagebox.showinfo("Başarılı", f"{len(word_list)} kelime için AI açıklama oluşturuldu ve kaydedildi:\n📄 {filename}")
            return True
        except (OSError, PermissionError) as e:
            messagebox.showerror("Hata", f"Dosya kaydedilemedi: {str(e)}")
            return False

    # ✅ GÜNCELLENDİ: show_core_meaning metodunda model bilgisi gösterimi
    def show_core_meaning(self, word):
        """✅ GÜNCELLENDİ: Model bilgisi de gösteriliyor"""
        if not self.ai_assistant:
            messagebox.showerror("Hata", "AI asistanı başlatılamadı!")
            return

        loading = tk.Toplevel(self.parent)
        loading.title("AI Düşünüyor...")
        loading.geometry("350x120")
        loading.configure(bg="#f8f9fa")
        tk.Label(loading, text="Zaman Gezgini cevap bekliyor...", 
                font=("Arial", 11), bg="#f8f9fa").pack(expand=True, pady=20)
        loading.update()

        def fetch_and_display():
            try:
                core_meaning = self.ai_assistant.get_core_meaning(word)
                
                # UI güncellemelerini ana thread'e yönlendir
                try:
                    if loading.winfo_exists():
                        loading.after(0, lambda: self._show_core_meaning_result(loading, word, core_meaning))
                except tk.TclError:
                    pass
            except (ConnectionError, TimeoutError, ValueError) as e:
                try:
                    if loading.winfo_exists():
                        loading.after(0, lambda err=str(e): self._show_core_meaning_error(loading, err))
                except tk.TclError:
                    pass

        threading.Thread(target=fetch_and_display, daemon=True).start()
    
    def _show_core_meaning_result(self, loading, word, core_meaning) -> None:
        """Ana thread'de çalışır - UI güncellemeleri"""
        try:
            if loading.winfo_exists():
                loading.destroy()
        except tk.TclError:
            pass
        
        provider_name = self.ai_assistant.client_preference.upper()
        if provider_name == "OLLAMA":
            model_name = self.ai_assistant.ollama_model
        elif provider_name == "COHERE":
            model_name = self.ai_assistant.cohere_model
        else:
            model_name = "Bilinmeyen"
        
        # İçeriği otomatik kaydet (sessizce)
        self.save_ai_content_auto(word, core_meaning, "core_meaning")
        
        popup = tk.Toplevel(self.parent)
        popup.title(f"AI: {word.capitalize()}'in Temel Anlamı")
        popup.geometry("600x500")
        popup.configure(bg="#f8f9fa")
        
        main_frame = tk.Frame(popup, bg="#f8f9fa", padx=20, pady=20)
        main_frame.pack(fill="both", expand=True)
        
        title = tk.Label(main_frame, text=f"{word.capitalize()}'in Temel Anlamı",
                        font=("Arial", 16, "bold"), bg="#f8f9fa", fg="#2c3e50")
        title.pack(pady=(0, 10))
        
        model_label = tk.Label(main_frame, text=f"{provider_name} | {model_name}",
                              font=("Arial", 9), bg="#f8f9fa", fg="#7f8c8d")
        model_label.pack(pady=(0, 15))
        
        content = scrolledtext.ScrolledText(main_frame, wrap=tk.WORD, font=("Arial", 11),
                                           bg="white", fg="#2c3e50", padx=10, pady=10)
        content.pack(fill="both", expand=True, pady=(0, 15))
        content.insert("1.0", core_meaning)
        content.config(state="disabled")
        
        close_btn = tk.Button(main_frame, text="Kapat", command=popup.destroy,
                             font=("Arial", 11), bg="#3498db", fg="white",
                             padx=30, pady=8, cursor="hand2")
        close_btn.pack()
        self.center_window(popup)
    
    def _show_core_meaning_error(self, loading, error_msg) -> None:
        """Ana thread'de hata göster"""
        try:
            if loading.winfo_exists():
                loading.destroy()
        except tk.TclError:
            pass
        messagebox.showerror("Hata", f"AI yanıtı alınırken hata oluştu: {error_msg}")

class TableViewer:
    def __init__(self, parent, table_html, sentence, data_loader=None):
        self.window = tk.Toplevel(parent)
        self.window.title("Cümle Analizi Tablosu")
        self.window.geometry("1000x700")
        self.window.configure(bg="#f8f9fa")
        self.data_loader = data_loader
        
        main_frame = tk.Frame(self.window, bg="#f8f9fa", padx=20, pady=20)
        main_frame.pack(fill=tk.BOTH, expand=True)
        title_label = tk.Label(main_frame, text="Cümle Analizi ve Kelime Tablosu",font=("Arial", 16, "bold"), bg="#f8f9fa", fg="#2c3e50")
        title_label.pack(pady=(0, 15))
        sentence_frame = tk.LabelFrame(main_frame, text="Analiz Edilen Cümle",font=("Arial", 12, "bold"), bg="#f8f9fa", fg="#34495e")
        sentence_frame.pack(fill="x", pady=(0, 20))
        # Cümle gösterim mantığını iyileştir
        display_sentence = sentence
        ai_result = None
        
        # Eğer sentence bir analiz içeriyorsa, oradan cümleyi çıkar
        if isinstance(sentence, str) and len(sentence) > 100:
            ai_result = sentence
            sentence_match = re.search(r'Cümle:\s*"([^"]+)"', ai_result)
            if sentence_match:
                display_sentence = sentence_match.group(1)
            else:
                    # İlk tırnak içindeki uzun metni dene
                    all_quotes = re.findall(r'"([^"]{20,})"', ai_result)
                    if all_quotes:
                        display_sentence = all_quotes[0]
                    else:
                        # Cümle çok uzunsa kısalt
                        if len(str(sentence)) > 200:
                            display_sentence = str(sentence)[:200] + "..."
                        else:
                            display_sentence = sentence
        elif isinstance(sentence, str) and len(sentence) > 200:
            # Çok uzun cümleleri kısalt
            display_sentence = sentence[:200] + "..."
        sentence_label = tk.Label(sentence_frame, text=display_sentence,
                                font=("Arial", 11), bg="#f8f9fa", fg="#2c3e50",
                                wraplength=850, justify="left")
        sentence_label.pack(padx=15, pady=10)

        # Scrollable container for content and button
        scroll_container = tk.Canvas(main_frame, bg="#f8f9fa", highlightthickness=0)
        scrollbar = ttk.Scrollbar(main_frame, orient="vertical", command=scroll_container.yview)
        scrollable_frame = tk.Frame(scroll_container, bg="#f8f9fa")

        scrollable_frame.bind(
            "<Configure>",
            lambda e: scroll_container.configure(scrollregion=scroll_container.bbox("all"))
        )

        # Scoped mousewheel binding
        _bind_scroll, _unbind_scroll = _make_scoped_scroll(scroll_container)
        _bind_scroll()
        self.window.bind("<Destroy>", lambda e: _unbind_scroll())

        scroll_container.create_window((0, 0), window=scrollable_frame, anchor="nw")
        scroll_container.configure(yscrollcommand=scrollbar.set)

        scroll_container.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")

        content_frame = tk.LabelFrame(scrollable_frame, text="Analiz Sonuçları",
                                    font=("Arial", 12, "bold"), bg="#f8f9fa", fg="#34495e")
        content_frame.pack(fill="both", expand=True, padx=10, pady=(0, 10))
        if ai_result:
            self.display_ai_analysis(content_frame, ai_result)
        elif table_html:
            self.display_table_data(content_frame, table_html)
        else:
            no_table_label = tk.Label(content_frame, text="Bu kelime için tablo verisi bulunamadı.",
                                    font=("Arial", 11), bg="#f8f9fa", fg="#7f8c8d")
            no_table_label.pack(pady=20)
        self.create_close_button(scrollable_frame)
        self.center_window()
    
    def create_close_button(self, parent_frame):
        """Kapat butonu oluştur - override edilebilir"""
        close_button = tk.Button(parent_frame, text="Kapat", command=self.window.destroy,
                               font=("Arial", 11), bg="#e74c3c", fg="white",
                               padx=20, pady=5, cursor="hand2")
        close_button.pack(pady=(10, 10))
    
    def display_ai_analysis(self, parent_frame, ai_result):
        notebook = ttk.Notebook(parent_frame)
        notebook.pack(fill="both", expand=True, padx=10, pady=10)
        raw_frame = ttk.Frame(notebook, padding=10)
        notebook.add(raw_frame, text="Tam Analiz")
        text_widget = scrolledtext.ScrolledText(raw_frame, font=("Arial", 10), wrap="word", height=25)
        text_widget.pack(fill="both", expand=True)
        # Format işaretleyicilerini temizle
        cleaned_result = ai_result or "AI analizi alınamadı."
        format_markers = [
            r'\[SENTENCE_ANALYSIS_START\]', r'\[SENTENCE_ANALYSIS_END\]',
            r'\[WORD_TABLE_START\]', r'\[WORD_TABLE_END\]',
            r'\[CHUNK_START\]', r'\[CHUNK_END\]',
            r'\[TRANSLATION_START\]', r'\[TRANSLATION_END\]'
        ]
        for marker in format_markers:
            cleaned_result = re.sub(marker, '', cleaned_result)
        text_widget.insert("1.0", cleaned_result.strip())
        text_widget.config(state="disabled")
        table_data = self.extract_table_from_ai_result(ai_result)
        if table_data:
            table_frame = ttk.Frame(notebook, padding=10)
            notebook.add(table_frame, text="Kelime Tablosu")
            self.create_table_view(table_frame, table_data)
        translation = self.extract_translation_from_ai_result(ai_result)
        if translation:
            translation_frame = ttk.Frame(notebook, padding=10)
            notebook.add(translation_frame, text="Türkçe Çeviri")
            translation_label = tk.Label(translation_frame, text="Türkçe Çeviri:",
                                        font=("Arial", 12, "bold"), fg="#2c3e50")
            translation_label.pack(anchor="w", pady=(10, 5))
            translation_text = tk.Label(translation_frame, text=translation,
                                      font=("Arial", 11), fg="#27ae60",
                                      wraplength=800, justify="left")
            translation_text.pack(anchor="w", padx=20, pady=10)
    
    def extract_table_from_ai_result(self, ai_result) -> str:
        """AI sonucundan KELİME tablosunu çıkar - SADECE TOML format"""
        if not ai_result:
            return None

        data_rows = []

        # SADECE TOML format - Markdown YOK
        # Hem [words] section hem de words = [ formatını destekle
        if '[words]' in ai_result:
            words_match = re.search(r'\[words\].*?(?=\[grammar\]|\[translation\]|\[chunks\]|\Z)', ai_result, re.DOTALL | re.IGNORECASE)
            if words_match:
                words_section = words_match.group(0)
            else:
                words_section = ai_result
        elif 'words = [' in ai_result:
            # words = [ formatı - section header yok
            words_match = re.search(r'words\s*=\s*\[.*?\](?=\s*(?:grammar|translation|chunks|\[|$))', ai_result, re.DOTALL | re.IGNORECASE)
            if words_match:
                words_section = words_match.group(0)
            else:
                # Son çare: words = [ ile başlayan kısmı al
                words_start = ai_result.find('words = [')
                if words_start != -1:
                    # Array'in sonunu bul
                    bracket_count = 0
                    in_array = False
                    array_end = words_start
                    for i, char in enumerate(ai_result[words_start:], words_start):
                        if char == '[':
                            bracket_count += 1
                            in_array = True
                        elif char == ']':
                            bracket_count -= 1
                            if bracket_count == 0 and in_array:
                                array_end = i + 1
                                break
                    words_section = ai_result[words_start:array_end]
                else:
                    words_section = ai_result
        elif 'word = "' in ai_result:
            words_section = ai_result
        else:
            return None

        # HATA-O6: Blok bazlı parse - alan sırası bağımsız
        obj_blocks = re.findall(r'\{([^}]+)\}', words_section, re.DOTALL)
        for block in obj_blocks:
            w = re.search(r'word\s*=\s*"([^"]*)"', block)
            m = re.search(r'meaning\s*=\s*"([^"]*)"', block)
            e = re.search(r'element\s*=\s*"([^"]*)"', block)
            if w and m:
                data_rows.append({'word': w.group(1), 'meaning': m.group(1), 'element': e.group(1) if e else ''})
        # Fallback: satır bazlı parse (blok parse başarısız olursa)
        if not data_rows:
            for line in words_section.split('\n'):
                line = line.strip()
                if 'word = "' in line and 'meaning = "' in line:
                    w = re.search(r'word\s*=\s*"([^"]+)"', line)
                    m = re.search(r'meaning\s*=\s*"([^"]+)"', line)
                    e = re.search(r'element\s*=\s*"([^"]+)"', line)
                    if w and m:
                        data_rows.append({'word': w.group(1), 'meaning': m.group(1), 'element': e.group(1) if e else ''})
        if data_rows:
            return data_rows

        return data_rows if data_rows else None
    
    def extract_translation_from_ai_result(self, ai_result) -> str:
        """Türkçe çeviriyi TOML formatindan çıkar - SADECE TOML"""
        if not ai_result:
            return None

        # SADECE TOML format - Markdown YOK
        # [translation] section'ını bul
        translation_match = re.search(
            r'\[translation\].*?turkish\s*=\s*"([^"]+)"',
            ai_result, re.IGNORECASE | re.DOTALL
        )
        
        if translation_match:
            translation = translation_match.group(1).strip()
            if translation and len(translation) > 5:
                if not self.looks_like_english(translation):
                    logger.info(f"✅ TOML Türkçe çeviri bulundu: {translation[:50]}...")
                    return translation
                else:
                    logger.warning(f"⚠️ TOML çeviri Türkçe değil: {translation[:50]}...")
        
        logger.warning("❌ TOML Türkçe çeviri bulunamadı")
        return "Çeviri bulunamadı"
    
    def is_grammar_description(self, text) -> bool:
        """Metnin gramer açıklaması olup olmadığını kontrol et"""
        if not text:
            return False
        text_lower = text.lower()
        # Gramer yapısı göstergeleri
        grammar_indicators = [
            'bağlaç', 'katılım', 'participial', 'yapısı', 'ana cümle',
            'np +', 'vp +', 'pp +', 'modal +', 'passive',
            'noun phrase', 'verb phrase', 'prep phrase',
            'subject +', 'object +', 'complement +',
            'sıralı cümle', 'bileşik cümle', 'alt cümle',
            'aktif çatı', 'edilgen çatı', 'dönüşlü çatı'
        ]
        return any(indicator in text_lower for indicator in grammar_indicators)

    def looks_like_english(self, text: str) -> bool:
        """True → İngilizce, False → Türkçe.

        Karar sırası:
        1. Türkçe özel karakter → kesin Türkçe
        2. İki+ İngilizce işlev kelimesi → kesin İngilizce
        3. ZEYREK analiz sonucu VAR + Türkçe ek VAR → Türkçe
        4. Yalnızca Türkçe ek → Türkçe (ZEYREK yoksa)
        5. Varsayılan → İngilizce
        """
        if not text or len(text.strip()) < 2:
            return True

        clean = re.sub(r'[^\w\s]', '', text).strip()
        if not clean:
            return True

        # 1. Türkçeye özgü karakterler — hızlı karar, ZEYREK gereksiz
        if any(ch in 'çğışöüÇĞİŞÖÜ' for ch in clean):
            return False

        words = clean.lower().split()

        # 2. İngilizce işlev kelimeleri — iki veya daha fazlası → İngilizce
        EN_MARKERS = {
            'the','and','is','are','was','were','with','from',
            'this','that','for','have','has','been','will','would',
            'could','should','may','might','must',
        }
        if sum(1 for w in words if w in EN_MARKERS) >= 2:
            return True

        # Türkçe ek seti — morfolojik kanıt
        TR_SUFFIXES = {
            'lık','lik','luk','lük','lar','ler','dan','den','tan','ten',
            'da','de','ta','te','ın','in','un','ün','yor','mak','mek',
            'dı','di','du','dü','tı','ti','tu','tü',
            'mış','miş','muş','müş','acak','ecek','arak','erek',
            'ince','unca','ünce','nca','nce',
        }

        def _has_tr_suffix(word: str) -> bool:
            """Kelimenin Türkçe ek ile bitip bitmediğini kontrol eder."""
            w = word.lower()
            return any(
                w.endswith(suf) and len(w) > len(suf) + 1
                for suf in TR_SUFFIXES
            )

        turkish_count = 0

        # 3. ZEYREK destekli kontrol — analiz var VE Türkçe ek var → güvenilir kanıt
        if ZEYREK_AVAILABLE and hasattr(self, '_zeyrek_analyzer') and self._zeyrek_analyzer:
            for word in words:
                if len(word) < 3:
                    continue
                try:
                    results = self._zeyrek_analyzer.analyze(word)
                    # ✅ Düzeltme: salt "analiz döndü" Türkçe kanıtı değil.
                    #    Her iki koşul birlikte → güvenilir Türkçe tespiti.
                    if results and _has_tr_suffix(word):
                        turkish_count += 1
                        if turkish_count >= 2:
                            return False
                except Exception as e:
                    logger.debug(f"_looks_like_english Zeyrek hatası: {e}")

        else:
            # 4. ZEYREK yoksa yalnızca ek kontrolü
            for word in words:
                if len(word) >= 3 and _has_tr_suffix(word):
                    turkish_count += 1
                    if turkish_count >= 2:
                        return False

        # 5. Yeterli Türkçe kanıt yok → İngilizce kabul et
        return True
    
    def create_table_view(self, parent_frame, table_data) -> None:
        columns = ("Kelime", "Bağlamdaki Anlamı", "Cümle Öğesi")
        tree = ttk.Treeview(parent_frame, columns=columns, show="headings", height=15)
        for col in columns:
            tree.heading(col, text=col)
            tree.column(col, width=250, anchor="w")
        for row in table_data:
            tree.insert("", "end", values=(
                row['word'], 
                row['meaning'], 
                row['element']
            ))
        scrollbar = ttk.Scrollbar(parent_frame, orient="vertical", command=tree.yview)
        tree.configure(yscrollcommand=scrollbar.set)
        tree.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")
    
    def display_table_data(self, parent_frame, table_html) -> None:
        matches = []
        # HATA-O7: TOML format desteği ekle
        if 'word = "' in table_html or '[words]' in table_html:
            words_match = re.search(r'\[words\].*?(?=\[grammar\]|\[translation\]|\[chunks\]|\Z)', table_html, re.DOTALL | re.IGNORECASE)
            if words_match:
                words_section = words_match.group(0)
                obj_blocks = re.findall(r'\{([^}]+)\}', words_section, re.DOTALL)
                for block in obj_blocks:
                    w = re.search(r'word\s*=\s*"([^"]*)"', block)
                    m = re.search(r'meaning\s*=\s*"([^"]*)"', block)
                    e = re.search(r'element\s*=\s*"([^"]*)"', block)
                    if w and m:
                        matches.append((w.group(1), m.group(1), e.group(1) if e else ''))
        # HTML tablosunu dene (Cohere formatı)
        if not matches:
            row_pattern = r'<tr>\s*<td class="english-word">([^<]+)</td>\s*<td class="turkish-meaning">([^<]+)</td>\s*<td class="sentence-element">([^<]+)</td>\s*</tr>'
            html_matches = re.findall(row_pattern, table_html, re.DOTALL)
            matches = html_matches
        
        if matches:
            tree_frame = tk.Frame(parent_frame, bg="#f8f9fa")
            tree_frame.pack(fill="both", expand=True, padx=10, pady=10)
            columns = ("Kelime", "Bağlamdaki Anlamı", "Cümle Öğesi")
            tree = ttk.Treeview(tree_frame, columns=columns, show="headings", height=15)
            for col in columns:
                tree.heading(col, text=col)
                tree.column(col, width=250, anchor="w")
            for match in matches:
                english_word = match[0].strip()
                meaning = match[1].strip()
                element = match[2].strip()
                
                # Boş satırları ve separator satırlarını atla
                if english_word and meaning and len(english_word) > 1 and not all(c in '-|' for c in english_word):
                    tree.insert("", "end", values=(english_word, meaning, element))
            scrollbar = ttk.Scrollbar(tree_frame, orient="vertical", command=tree.yview)
            tree.configure(yscrollcommand=scrollbar.set)
            tree.pack(side="left", fill="both", expand=True)
            scrollbar.pack(side="right", fill="y")
        else:
            text_widget = scrolledtext.ScrolledText(parent_frame, wrap="word", font=("Arial", 10),
                                                  bg="white", height=20)
            text_widget.insert("1.0", "Tablo verisi formatlanamadı. Ham veri:\n" + table_html)
            text_widget.config(state="disabled")
            text_widget.pack(fill="both", expand=True, padx=10, pady=10)
    
    def center_window(self):
        try:
            if not self.window.winfo_exists(): return
        except tk.TclError: return
        self.window.update_idletasks()
        width = self.window.winfo_width()
        height = self.window.winfo_height()
        x = (self.window.winfo_screenwidth() // 2) - (width // 2)
        y = (self.window.winfo_screenheight() // 2) - (height // 2)
        self.window.geometry(f"{width}x{height}+{x}+{y}")

class EnhancedTableViewer(TableViewer):
    """Gelişmiş cümle analizi görüntüleyici"""
    
    def __init__(self, parent, table_html, sentence, data_loader=None, save_on_confirm=False, parent_app=None):
        super().__init__(parent, table_html, sentence, data_loader)
        self.save_on_confirm = save_on_confirm
        self.sentence = sentence
        self.parent_app = parent_app
        # Pencere kapatma protocol handler'ı - onay dialogunu önle
        self.window.protocol("WM_DELETE_WINDOW", self.on_close)
    
    def create_close_button(self, parent_frame):
        """'Tamam' butonu oluştur - override"""
        close_button = tk.Button(parent_frame, text="Tamam", command=self.on_confirm,
                               font=("Arial", 11), bg="#27ae60", fg="white",
                               padx=20, pady=5, cursor="hand2")
        close_button.pack(pady=(10, 10))
    
    def on_confirm(self):
        """Tamam butonuna basıldığında - pencereyi kapat ve arka planda kaydet"""
        # Pencereyi hemen kapat
        self.window.destroy()
        
        # Kayıt işlemini arka planda yap
        if self.save_on_confirm and self.sentence and self.data_loader:
            def save_in_background():
                try:
                    # BAŞARISIZ analiz kontrolü - kaydetme
                    if self.sentence is None or "Cümle analizi başarısız" in self.sentence or "words = []" in self.sentence:
                        if self.parent_app and hasattr(self.parent_app, 'root'):
                            self.parent_app.root.after(0, lambda: messagebox.showwarning(
                                "Analiz Başarısız", 
                                "Cümle analizi başarısız oldu ve kaydedilemez.\n\nLütfen tekrar deneyin veya farklı bir cümle deneyin."
                            ))
                        return
                    
                    provider = self.data_loader.ai_assistant.client_preference if self.data_loader.ai_assistant else "unknown"
                    # self.sentence AI yanıtı (TOML formatında) - orijinal cümleyi çıkar
                    original_sentence = self.get_sentence_from_ai_result(self.sentence)
                    if original_sentence == "Cümle bulunamadı":
                        original_sentence = self.sentence[:100]  # Fallback: ilk 100 karakter
                    saved = self.data_loader.save_sentence_analysis_to_toml(original_sentence, self.sentence, provider=provider)
                    
                    if not saved:
                        # UI güncellemesi için ana thread'e geri dön
                        if self.parent_app and hasattr(self.parent_app, 'root'):
                            self.parent_app.root.after(0, lambda: messagebox.showinfo("Bilgi", "Bu cümle zaten daha önce analiz edilmiş ve kaydedilmiş."))
                    else:
                        # Cümle analizi sonrası kelime listesini güncelle
                        if self.parent_app and hasattr(self.parent_app, 'last_file_path'):
                            if self.parent_app.last_file_path and os.path.exists(self.parent_app.last_file_path):
                                self.parent_app.entries = self.data_loader.parse_kelimeler_toml_native(self.parent_app.last_file_path)
                                if self.parent_app and hasattr(self.parent_app, 'root') and hasattr(self.parent_app, 'file_status_label'):
                                    self.parent_app.root.after(0, lambda: self.parent_app.file_status_label.config(
                                        text=f"✅ {len(self.parent_app.entries)} kelime yüklendi: {os.path.basename(self.parent_app.last_file_path)}",
                                        fg="#27ae60"
                                    ))
                except Exception as e:
                    if self.parent_app and hasattr(self.parent_app, 'root'):
                        self.parent_app.root.after(0, lambda: messagebox.showerror("Hata", f"Analiz kaydedilemedi: {e}"))
            
            threading.Thread(target=save_in_background, daemon=True).start()
    
    def on_close(self):
        """Pencere X butonu ile kapatıldığında - kaydetmeden kapat"""
        self.window.destroy()
    
    def get_sentence_from_ai_result(self, ai_result) -> str:
        """✅ GELİŞTİRİLMİŞ: AI sonucundan orijinal cümleyi çıkar - DÜZELTİLDİ"""
        if not ai_result:
            return "Cümle bulunamadı"

        # Öncelikle daha spesifik pattern'lerle dene
        sentence_patterns = [
            r'Cümle:\s*\*\*"([^"]+)"\*\*',
            r'Cümle:\s*"([^"]+)"',
            r'İngilizce Cümle[:\s]*"([^"]+)"',
            r'Orijinal Cümle[:\s]*"([^"]+)"',
            r'Sentence[:\s]*"([^"]+)"',
            r'\[words\].*?original_sentence\s*=\s*"([^"]+)"',
            r'Analiz Edilen Cümle[:\s]*"([^"]+)"',
            # TOML format: original_sentence comes before [words]
            r'original_sentence\s*=\s*"([^"]+)"',
        ]
        
        for pattern in sentence_patterns:
            match = re.search(pattern, ai_result, re.IGNORECASE)
            if match:
                sentence = match.group(1).strip()
                if len(sentence) > 10:  # Anlamlı bir cümle uzunluğu kontrolü
                    return sentence
        
        # Ollama formatı için ek kontrol - [SENTENCE_ANALYSIS_START] ile başlayan format
        if "[SENTENCE_ANALYSIS_START]" in ai_result:
            # İlk cümleyi bulmaya çalış
            lines = ai_result.split('\n')
            for line in lines:
                line = line.strip()
                if line and not line.startswith('[') and not line.startswith('-') and len(line) > 10:
                    # Cümle olabilecek bir satır bulundu
                    if not any(keyword in line.lower() for keyword in ['yapı:', 'anlam:', 'dilbilgisi:', 'structure:', 'meaning:', 'grammar:']):
                        return line[:200]  # İlk 200 karakteri al
        
        # Eğer spesifik pattern'lerle bulamazsak, bölüm başlığından sonraki ilk tırnak içini ara
        section_match = re.search(r'\[words\](.*?)(?=\[|\Z)', ai_result, re.IGNORECASE | re.DOTALL)
        if section_match:
            section_content = section_match.group(1)
            # Bölüm içindeki ilk tırnak içi metni ara
            quote_match = re.search(r'"([^"]{15,})"', section_content)
            if quote_match:
                potential_sentence = quote_match.group(1).strip()
                # Basit bir İngilizce cümle kontrolü
                if (len(potential_sentence.split()) >= 3 and 
                    any(word in potential_sentence.lower() for word in ['the', 'is', 'are', 'was', 'were', 'and', 'but', 'for'])):
                    return potential_sentence
        
        # Son çare: tüm metindeki en uzun tırnak içi İngilizce metni bul
        all_quotes = re.findall(r'"([^"]{20,})"', ai_result)
        if all_quotes:
            # En uzun tırnak içi metni al ve İngilizce olup olmadığını kontrol et
            longest_quote = max(all_quotes, key=len)
            # Basit İngilizce kelime varlığı kontrolü
            english_indicators = ['the', 'is', 'are', 'was', 'were', 'and', 'but', 'for', 'with', 'that', 'this']
            if any(indicator in longest_quote.lower() for indicator in english_indicators):
                return longest_quote.strip()
        
        return "Cümle bulunamadı"
    
    def display_ai_analysis(self, parent_frame, ai_result):
        """✅ GÜNCELLENDİ: Gelişmiş cümle analizi görüntüleme - CÜMLE BULMA İYİLEŞTİRİLDİ"""
        notebook = ttk.Notebook(parent_frame)
        notebook.pack(fill="both", expand=True, padx=10, pady=10)
        
        # 1. Tam Analiz Sekmesi - Format işaretleyicilerini temizle
        raw_frame = ttk.Frame(notebook, padding=10)
        notebook.add(raw_frame, text="📋 Tam Analiz")
        text_widget = scrolledtext.ScrolledText(raw_frame, font=("Arial", 10), wrap="word", height=20)
        text_widget.pack(fill="both", expand=True)
        
        # Format işaretleyicilerini temizle
        cleaned_result = ai_result or "AI analizi alınamadı."
        format_markers = [
            r'\[SENTENCE_ANALYSIS_START\]', r'\[SENTENCE_ANALYSIS_END\]',
            r'\[WORD_TABLE_START\]', r'\[WORD_TABLE_END\]',
            r'\[CHUNK_START\]', r'\[CHUNK_END\]',
            r'\[TRANSLATION_START\]', r'\[TRANSLATION_END\]'
        ]
        for marker in format_markers:
            cleaned_result = re.sub(marker, '', cleaned_result)
        text_widget.insert("1.0", cleaned_result.strip())
        text_widget.config(state="disabled")
        
        # 2. Kelime Tablosu Sekmesi
        table_data = self.extract_table_from_ai_result(ai_result)
        logger.info(f"📊 Tablo verisi: {len(table_data) if table_data else 0} satır bulundu")
        table_tab_index = None
        if table_data:
            table_frame = ttk.Frame(notebook, padding=10)
            notebook.add(table_frame, text="📊 Kelime Tablosu")
            self.create_enhanced_table_view(table_frame, table_data)
            table_tab_index = notebook.index("end") - 1
        else:
            logger.warning("⚠️ Tablo verisi bulunamadı - ham AI yanıtı:")
            logger.warning(ai_result[:500] if ai_result else "None")
        
        # 3. Dilbilgisi Analizi Sekmesi
        grammar_data = self.extract_grammar_analysis(ai_result)
        if grammar_data:
            grammar_frame = ttk.Frame(notebook, padding=10)
            notebook.add(grammar_frame, text="📚 Dilbilgisi")
            self.create_grammar_view(grammar_frame, grammar_data)
        
        # 4. Cümle Analizi Sekmesi (cümle öğeleri)
        sentence_elements_data = self.extract_sentence_elements(ai_result)
        sentence_elements_frame = ttk.Frame(notebook, padding=10)
        notebook.add(sentence_elements_frame, text="🔍 Cümle Analizi")
        if sentence_elements_data:
            self.create_chunks_view(sentence_elements_frame, sentence_elements_data)
            logger.info(f"🔍 {len(sentence_elements_data)} cümle öğesi bulundu ve gösteriliyor")
        else:
            # Cümle öğesi verisi yoksa bilgi mesajı göster
            no_elements_label = tk.Label(sentence_elements_frame,
                                     text="⚠️ Bu cümle için cümle analizi bulunamadı.\n\n"
                                          "AI'dan gelen yanıtta '[cümle_öğeleri]' bölümü olmayabilir veya\n"
                                          "format farklı olabilir.\n\n"
                                          "Tam Analiz sekmesinden ham veriyi kontrol edebilirsiniz.",
                                     font=("Arial", 11), fg="#7f8c8d", bg="#f8f9fa",
                                     justify="center")
            no_elements_label.pack(expand=True, pady=50)
            logger.warning(f"⚠️ Cümle analizi bulunamadı. AI sonucu: {ai_result[:200] if ai_result else 'None'}...")

        # 5. Chunk Analizi Sekmesi (anlamlı kelime grupları: Chunk N – metin, Anlamı: açıklama)
        chunks_data = self.extract_chunks_from_analysis(ai_result)
        chunks_new_frame = ttk.Frame(notebook, padding=10)
        notebook.add(chunks_new_frame, text="🧩 Chunk Analizi")
        if chunks_data:
            self.create_new_chunks_view(chunks_new_frame, chunks_data)
            logger.info(f"🧩 {len(chunks_data)} chunk bulundu ve gösteriliyor")
        else:
            # Chunk verisi yoksa bilgi mesajı göster
            no_chunk_label = tk.Label(chunks_new_frame,
                                     text="⚠️ Bu cümle için chunk analizi bulunamadı.\n\n"
                                          "AI'dan gelen yanıtta '[chunk]' bölümü olmayabilir veya\n"
                                          "format farklı olabilir.\n\n"
                                          "Tam Analiz sekmesinden ham veriyi kontrol edebilirsiniz.",
                                     font=("Arial", 11), fg="#7f8c8d", bg="#f8f9fa",
                                     justify="center")
            no_chunk_label.pack(expand=True, pady=50)
            logger.warning(f"⚠️ Chunk analizi bulunamadı. AI sonucu: {ai_result[:200] if ai_result else 'None'}...")

        # 6. Türkçe Çeviri Sekmesi - ✅ GÜNCELLENDİ: DAHA GÜVENLİ ÇEVİRİ GÖSTERİMİ
        translation = self.extract_translation_from_ai_result(ai_result)
        translation_frame = ttk.Frame(notebook, padding=10)
        notebook.add(translation_frame, text="🔤 Çeviri")
        
        # Ana çerçeve
        main_trans_frame = tk.Frame(translation_frame)
        main_trans_frame.pack(fill="both", expand=True, padx=10, pady=10)
        
        # ✅ İYİLEŞTİRİLDİ: Cümle bulma algoritması güçlendirildi
        original_label = tk.Label(main_trans_frame, text="İngilizce Cümle:", 
                                font=("Arial", 12, "bold"), fg="#2c3e50")
        original_label.pack(anchor="w", pady=(0, 5))
        
        original_sentence = self.get_sentence_from_ai_result(ai_result)
        original_text = tk.Text(main_trans_frame, font=("Arial", 11), wrap="word", 
                              height=3, bg="#f8f9fa", relief="flat")
        original_text.pack(fill="x", pady=(0, 15))
        
        if original_sentence != "Cümle bulunamadı":
            original_text.insert("1.0", original_sentence)
            sentence_status = "✅ Bulundu"
            sentence_color = "#27ae60"
        else:
            # Cümle bulunamazsa yardımcı bilgi göster
            original_text.insert("1.0", "Orijinal cümle AI yanıtında tespit edilemedi.\n\n"
                                   "AI yanıtının 'Cümle:' başlığı altında cümleyi vermesi gerekiyor.\n"
                                   "Tam analiz sekmesinden ham AI yanıtını inceleyebilirsiniz.")
            sentence_status = "⚠️ Bulunamadı"
            sentence_color = "#e74c3c"
        
        original_text.config(state="disabled")
        
        # Cümle durumu göstergesi
        sentence_status_frame = tk.Frame(main_trans_frame)
        sentence_status_frame.pack(fill="x", pady=5)
        tk.Label(sentence_status_frame, text="Cümle Durumu:", 
               font=("Arial", 10, "bold"), fg="#7f8c8d").pack(side=tk.LEFT)
        tk.Label(sentence_status_frame, text=sentence_status, 
               font=("Arial", 10), fg=sentence_color).pack(side=tk.LEFT, padx=10)
        
        # Türkçe çeviri
        trans_label = tk.Label(main_trans_frame, text="Türkçe Çeviri:", 
                             font=("Arial", 12, "bold"), fg="#27ae60")
        trans_label.pack(anchor="w", pady=(15, 5))
        
        trans_text = tk.Text(main_trans_frame, font=("Arial", 11), wrap="word", 
                           height=4, bg="#e8f6f3", relief="flat")
        trans_text.pack(fill="x", pady=(0, 10))
        
        if translation and translation != "Çeviri bulunamadı":
            trans_text.insert("1.0", translation)
            trans_status = "✅ İyi"
            status_color = "#27ae60"
        else:
            trans_text.insert("1.0", "Türkçe çeviri bulunamadı.\nAI yanıtında Türkçe çeviri tespit edilemedi.\nTam analiz sekmesinden detayları inceleyebilirsiniz.")
            trans_status = "⚠️ Bulunamadı"
            status_color = "#e74c3c"
        
        trans_text.config(state="disabled")
        
        # Çeviri kalitesi değerlendirmesi
        quality_frame = tk.Frame(main_trans_frame)
        quality_frame.pack(fill="x", pady=10)
        quality_label = tk.Label(quality_frame, text="Çeviri Durumu:", 
                               font=("Arial", 10, "bold"), fg="#7f8c8d")
        quality_label.pack(side=tk.LEFT)
        quality_value = tk.Label(quality_frame, text=trans_status, 
                               font=("Arial", 10), fg=status_color)
        quality_value.pack(side=tk.LEFT, padx=10)
        
        # Yardımcı bilgiler
        if original_sentence == "Cümle bulunamadı" or translation == "Çeviri bulunamadı":
            help_label = tk.Label(main_trans_frame, 
                                text="💡 İpucu: AI'dan '[words]' ve '[translation]' başlıkları altında veri istediğinizden emin olun.",
                                font=("Arial", 9), fg="#e67e22", justify="left")
            help_label.pack(anchor="w", pady=5)
        
        # Tablo sekmesini varsayılan olarak göster (varsa)
        if table_tab_index is not None:
            notebook.select(table_tab_index)
            logger.info(f"📊 Tablo sekmesi aktif yapıldı (index: {table_tab_index})")
        
        # HTML Export butonu
        export_frame = tk.Frame(main_trans_frame, bg="#f8f9fa")
        export_frame.pack(fill="x", pady=(15, 5))
        tk.Button(export_frame, text="🌐 HTML Olarak Görüntüle", 
                 command=lambda: self.export_analysis_to_html(ai_result, original_sentence),
                 font=("Arial", 10), bg="#3498db", fg="white", padx=15).pack(side=tk.LEFT, padx=5)
    
    def export_analysis_to_html(self, ai_result, sentence) -> str:
        """Cümle analizini HTML olarak dışa aktar ve tarayıcıda aç"""
        if not ai_result:
            messagebox.showwarning("Uyarı", "Görüntülenecek analiz bulunamadı.")
            return

        # AI yanıtından parçaları çıkar; bulunan her şey HTML'e eklenir
        words = self.extract_table_from_ai_result(ai_result) or []
        translation = self.extract_translation_from_ai_result(ai_result) or ""
        if translation == "Çeviri bulunamadı":
            translation = ""
        try:
            grammar = self.extract_grammar_analysis(ai_result) if hasattr(self, "extract_grammar_analysis") else {}
        except Exception:
            grammar = {}

        original = sentence
        if hasattr(self, "get_sentence_from_ai_result"):
            extracted = self.get_sentence_from_ai_result(ai_result)
            if extracted and extracted != "Cümle bulunamadı":
                original = extracted

        try:
            import webbrowser
            out_dir = tempfile.mkdtemp(prefix="kelimeogren-html-")
            out_path = os.path.join(out_dir, "cumle_analizi.html")
            with open(out_path, "w", encoding="utf-8") as f:
                f.write(build_analysis_html(original, translation, grammar, words))
            webbrowser.open("file://" + out_path)
            messagebox.showinfo("HTML Hazır", f"Analiz HTML olarak oluşturuldu ve tarayıcıda açıldı:\n{out_path}")
            return out_path
        except OSError as e:
            logger.error(f"HTML dışa aktarma hatası: {e}")
            messagebox.showerror("Hata", f"HTML dosyası oluşturulamadı: {e}")
            return None
    
    def extract_grammar_analysis(self, ai_result) -> dict:
        """Dilbilgisi analizini çaikar - DÜZELTÍLDÍ"""
        if not ai_result:
            return {}
        section = re.search(r'\[grammar\](.*?)(?=\[|\Z)', ai_result, re.DOTALL | re.IGNORECASE)
        if not section:
            return {}
        content = section.group(1)
        out = {}
        for key, label in (("structure", "Yapı"), ("tense", "Zaman"), ("voice", "Çatı")):
            m = re.search(rf'{key}\s*=\s*"([^"]+)"', content, re.IGNORECASE)
            if m:
                out[label] = re.sub(r'\s+', ' ', m.group(1).strip())
        return out
    
    def extract_sentence_elements(self, ai_result) -> dict:
        """Cümle öğelerini çıkarır - cümle_öğeleri için"""
        elements = []
        if not ai_result:
            logger.warning("⚠️ extract_sentence_elements: ai_result boş!")
            return elements

        # Modül fonksiyonunu kullan - cümle_öğeleri parser
        return extract_sentence_elements_from_analysis(ai_result)

    def validate_chunks_language(self, chunks, original_sentence):
        """
        Modül seviyesi merkezi implementasyona delege et.
        Zeyrek analyzer: merkezi singleton (_get_zeyrek_analyzer) kullanır.
        """
        return _validate_chunks_language_impl(
            chunks,
            original_sentence=original_sentence,
        )

    def extract_chunks_from_analysis(self, ai_result) -> list:
        """Yeni chunk analizi formatını çıkarır - chunk için"""
        chunks = []
        if not ai_result:
            logger.warning("⚠️ extract_chunks_from_analysis: ai_result boş!")
            return chunks

        # Modül fonksiyonunu kullan - chunk parser (yeni format)
        import sys
        module = sys.modules[__name__]
        return module.extract_chunks_from_analysis(ai_result)
    
    def generate_chunks_from_table(self, table_data) -> list:
        """Auto-generate chunks from sentence elements"""
        chunks = []
        if not table_data:
            return chunks
        subjects, verbs, objects = [], [], []
        for row in table_data:
            elem = row.get('element', '').lower()
            word, meaning = row.get('word', ''), row.get('meaning', '')
            if any(e in elem for e in ['özne', 'subject']):
                subjects.append((word, meaning))
            elif any(e in elem for e in ['yüklem', 'fiil', 'verb']):
                verbs.append((word, meaning))
            elif any(e in elem for e in ['nesne', 'object']):
                objects.append((word, meaning))
        if subjects:
            chunks.append({'chunk': ' '.join([s[0] for s in subjects]), 'meaning': ' '.join([s[1] for s in subjects]), 'number': len(chunks) + 1})
        if verbs:
            chunks.append({'chunk': ' '.join([v[0] for v in verbs]), 'meaning': ' '.join([v[1] for v in verbs]), 'number': len(chunks) + 1})
        if objects:
            chunks.append({'chunk': ' '.join([o[0] for o in objects]), 'meaning': ' '.join([o[1] for o in objects]), 'number': len(chunks) + 1})
        logger.info(f"Auto chunks: {len(chunks)}")
        return chunks
    
    def create_grammar_view(self, parent_frame, grammar_data) -> None:
        """Dilbilgisi görünümü oluştur"""
        for section, content in grammar_data.items():
            section_frame = tk.Frame(parent_frame)
            section_frame.pack(fill="x", pady=5)
            tk.Label(section_frame, text=f"{section}:", 
                    font=("Arial", 11, "bold"), fg="#2c3e50").pack(anchor="w")
            tk.Label(section_frame, text=content,
                    font=("Arial", 10), fg="#34495e", wraplength=600, justify="left").pack(anchor="w")
    
    def create_enhanced_table_view(self, parent_frame, table_data) -> None:
        """Gelişmiş tablo görünümü - düzeltilmiş"""
        # Ana container frame
        container = tk.Frame(parent_frame, bg="#f8f9fa")
        container.pack(fill="both", expand=True, padx=5, pady=5)
        
        columns = ("Kelime", "Bağlamdaki Anlamı", "Cümle Öğesi", "Türkçe Karşılığı")
        tree = ttk.Treeview(container, columns=columns, show="headings", height=12)
        
        # Sütun genişlikleri
        tree.column("Kelime", width=100, anchor="w", minwidth=80)
        tree.column("Bağlamdaki Anlamı", width=300, anchor="w", minwidth=200)
        tree.column("Cümle Öğesi", width=150, anchor="w", minwidth=100)
        tree.column("Türkçe Karşılığı", width=120, anchor="w", minwidth=80)
        
        for col in columns:
            tree.heading(col, text=col)
        
        # Verileri ekle
        for row in table_data:
            turkish_meaning = self.simple_translate(row['word'])
            tree.insert("", "end", values=(
                row['word'], 
                row['meaning'], 
                row['element'],
                turkish_meaning
            ))
        
        # Scrollbar
        scrollbar = ttk.Scrollbar(container, orient="vertical", command=tree.yview)
        tree.configure(yscrollcommand=scrollbar.set)
        
        # Pack
        tree.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")
        
        # Bilgi label
        info_label = tk.Label(parent_frame, 
                             text=f"Toplam {len(table_data)} kelime",
                             font=("Arial", 9), fg="#7f8c8d", bg="#f8f9fa")
        info_label.pack(anchor="e", padx=5, pady=(0, 5))
    
    def simple_translate(self, word) -> str:
        """Basit kelime çevirisi"""
        simple_dict = {
            "the": "belirli tanımlık",
            "a": "belirsiz tanımlık", 
            "an": "belirsiz tanımlık",
            "is": "olmak",
            "are": "olmak",
            "was": "olmak",
            "were": "olmak",
            "have": "sahip olmak",
            "has": "sahip olmak",
            "had": "sahip olmak",
            "do": "yapmak",
            "does": "yapmak",
            "did": "yapmak",
            "will": "gelecek zaman",
            "would": "koşul",
            "could": "yetenek",
            "should": "gereklilik",
            "may": "olasılık",
            "might": "olasılık",
            "must": "zorunluluk"
        }
        return simple_dict.get(word.lower(), "")

    def create_chunks_view(self, parent_frame, chunks_data) -> None:
        """Cümle öğeleri görünümü — NP/VP/PP dilbilgisi yapısı."""
        if not chunks_data:
            tk.Label(
                parent_frame,
                text="Cümle analizi bulunamadı.",
                font=("Arial", 11), fg="#7f8c8d", bg="#f8f9fa",
            ).pack(pady=20)
            return

        tk.Label(
            parent_frame,
            text="🔍 Dilbilgisi Yapısı (Cümle Öğeleri)",
            font=("Arial", 14, "bold"), fg="#2c3e50", bg="#f8f9fa",
        ).pack(pady=(0, 15))

        # Scrollable alan
        canvas    = tk.Canvas(parent_frame, bg="#f8f9fa", highlightthickness=0)
        scrollbar = ttk.Scrollbar(parent_frame, orient="vertical", command=canvas.yview)
        inner     = tk.Frame(canvas, bg="#f8f9fa")

        inner.bind(
            "<Configure>",
            lambda e: canvas.configure(scrollregion=canvas.bbox("all")),
        )
        canvas.create_window((0, 0), window=inner, anchor="nw")
        canvas.configure(yscrollcommand=scrollbar.set)

        # HATA-O13: _make_scoped_scroll kullan (manuel binding yerine)
        _bind_scroll, _unbind_scroll = _make_scoped_scroll(canvas)
        _bind_scroll()
        # Not: _unbind_scroll otomatik olarak canvas destroy edildiğinde çağrılır

        canvas.pack(side="left",  fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")

        TYPE_COLORS = {
            "NP":   "#3498db",
            "VP":   "#e74c3c",
            "PP":   "#27ae60",
            "ADJP": "#9b59b6",
            "ADVP": "#f39c12",
            "CP":   "#1abc9c",
        }

        for element in chunks_data:
            chunk_text = element.get('chunk', element.get('text', ''))
            elem_type  = element.get('type', '')
            elem_func  = element.get('function', '')
            elem_trans = element.get('translation', '')

            color = TYPE_COLORS.get(elem_type.upper(), "#7f8c8d")

            card = tk.Frame(inner, bg="white", relief="ridge", borderwidth=2)
            card.pack(fill="x", padx=10, pady=5)

            # Tür rozeti + metin
            top = tk.Frame(card, bg="white")
            top.pack(fill="x", padx=10, pady=(8, 2))

            tk.Label(
                top, text=elem_type,
                font=("Arial", 10, "bold"), fg="white", bg=color,
                padx=8, pady=2,
            ).pack(side="left", padx=(0, 10))

            tk.Label(
                top, text=chunk_text,
                font=("Arial", 12, "bold"), fg="#2c3e50", bg="white",
            ).pack(side="left")

            if elem_func:
                tk.Label(
                    card, text=f"Görev: {elem_func}",
                    font=("Arial", 10), fg="#7f8c8d", bg="white",
                ).pack(anchor="w", padx=10, pady=(0, 2))

            if elem_trans:
                row = tk.Frame(card, bg="#ecf0f1")
                row.pack(fill="x", padx=10, pady=(0, 8))
                tk.Label(
                    row, text=f"Türkçe: {elem_trans}",
                    font=("Arial", 11), fg="#27ae60", bg="#ecf0f1",
                    wraplength=680,
                ).pack(anchor="w", padx=10, pady=5)

        tk.Label(
            parent_frame,
            text=f"Toplam {len(chunks_data)} cümle öğesi",
            font=("Arial", 9), fg="#7f8c8d", bg="#f8f9fa",
        ).pack(anchor="e", padx=5, pady=5)

    def create_new_chunks_view(self, parent_frame, chunks_data) -> None:
        """Yeni chunk analizi görünümü oluştur (Chunk N – metin, Anlamı: açıklama)"""
        if not chunks_data:
            tk.Label(parent_frame, text="Chunk analizi bulunamadı.",
                    font=("Arial", 11), fg="#7f8c8d", bg="#f8f9fa").pack(pady=20)
            return

        # Başlık
        header = tk.Label(parent_frame, text="🧩 Anlamlı Kelime Grupları (Chunks)",
                         font=("Arial", 14, "bold"), fg="#2c3e50", bg="#f8f9fa")
        header.pack(pady=(0, 15))

        # Scrollable frame
        canvas = tk.Canvas(parent_frame, bg="#f8f9fa", highlightthickness=0)
        scrollbar = ttk.Scrollbar(parent_frame, orient="vertical", command=canvas.yview)
        scrollable_frame = tk.Frame(canvas, bg="#f8f9fa")

        scrollable_frame.bind(
            "<Configure>",
            lambda e: canvas.configure(scrollregion=canvas.bbox("all"))
        )

        # Scoped mousewheel binding
        _bind_scroll, _unbind_scroll = _make_scoped_scroll(canvas)
        _bind_scroll()
        # HATA-O12: info_win üzerinde bind et (parent_frame değil)
        info_win = parent_frame.winfo_toplevel()
        info_win.bind("<Destroy>", lambda e: _unbind_scroll(), add=True)

        canvas.create_window((0, 0), window=scrollable_frame, anchor="nw")
        canvas.configure(yscrollcommand=scrollbar.set)

        canvas.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")

        # Chunk kartları
        # HATA-O19: enumerate kullanarak O(n²)'den O(n)'e düşür
        for idx, chunk in enumerate(chunks_data, 1):
            chunk_frame = tk.Frame(scrollable_frame, bg="white", relief="ridge", borderwidth=2)
            chunk_frame.pack(fill="x", padx=10, pady=8)

            # Chunk numarası ve metin
            chunk_num = chunk.get('number', idx)
            chunk_text = chunk.get('chunk', '')
            chunk_meaning = chunk.get('meaning', '')

            num_label = tk.Label(chunk_frame, text=f"Chunk {chunk_num}",
                               font=("Arial", 11, "bold"), fg="#3498db", bg="white")
            num_label.pack(anchor="w", padx=10, pady=(8, 2))

            text_label = tk.Label(chunk_frame, text=chunk_text,
                                 font=("Arial", 12), fg="#2c3e50", bg="white", wraplength=700)
            text_label.pack(anchor="w", padx=10, pady=(2, 5))

            # Anlamı
            meaning_frame = tk.Frame(chunk_frame, bg="#ecf0f1")
            meaning_frame.pack(fill="x", padx=10, pady=(0, 8))

            meaning_label = tk.Label(meaning_frame, text=f"Anlamı: {chunk_meaning}",
                                     font=("Arial", 11), fg="#27ae60", bg="#ecf0f1", wraplength=680)
            meaning_label.pack(anchor="w", padx=10, pady=5)

        # Bilgi label
        info_label = tk.Label(parent_frame,
                             text=f"Toplam {len(chunks_data)} kelime grubu",
                             font=("Arial", 9), fg="#7f8c8d", bg="#f8f9fa")
        info_label.pack(anchor="e", padx=5, pady=(5, 5))

class DictionaryGenerator:
    def __init__(self, parent, data_loader):
        self.parent = parent
        self.data_loader = data_loader
        self.word_pairs = []
    
    def setup_search(self, word_frame) -> None:
        search_frame = tk.Frame(word_frame, bg="#f8f9fa")
        search_frame.pack(fill="x", pady=5)
        # ✅ GELİŞMİŞ: Gelişmiş arama çubuğu
        tk.Label(search_frame, text="Gelişmiş Ara:", font=("Arial", 11), bg="#f8f9fa").pack(side=tk.LEFT, padx=5)
        self.search_entry = tk.Entry(search_frame, font=("Arial", 11), width=25)
        self.search_entry.pack(side=tk.LEFT, padx=5)
        self.search_entry.bind("<KeyRelease>", self.on_advanced_search)
        tk.Button(search_frame, text="Temizle", command=self.clear_search,
                 font=("Arial", 9), bg="#95a5a6", fg="white").pack(side=tk.LEFT, padx=5)
    
    def on_advanced_search(self, event=None) -> None:
        # HATA-O15: text_widget guard - henüz oluşturulmamışsa dön
        if not hasattr(self, 'text_widget') or self.text_widget is None:
            return
        query = self.search_entry.get().strip().lower()
        if not query:
            self.refresh_text_display(self.word_pairs)
            return
        filtered = []
        for pair in self.word_pairs:
            # İngilizce, Türkçe ve cümlede ara
            if (query in pair['english'].lower() or 
                query in pair['turkish'].lower() or 
                query in pair.get('sentence', '').lower()):
                filtered.append(pair)
        self.refresh_text_display(filtered)
    
    def refresh_text_display(self, pairs) -> None:
        self.text_widget.config(state="normal")
        self.text_widget.delete("1.0", tk.END)
        self.text_widget.insert(tk.END, f"Toplam {len(pairs)} eşleşme bulundu:\n")
        for i, pair in enumerate(pairs, 1):
            self.text_widget.insert(tk.END, f"{i}. {pair['english']} = {pair['turkish']}\n")
            self.text_widget.insert(tk.END, f"   Örnek: {pair['sentence']}\n")
            if pair.get("hint"):
                self.text_widget.insert(tk.END, f"   İpucu: {pair['hint']}\n")
            self.text_widget.insert(tk.END, "\n")
        self.text_widget.config(state="disabled")
    
    def clear_search(self) -> None:
        self.search_entry.delete(0, tk.END)
        self.refresh_text_display(self.word_pairs)
    
    def show_dictionary_window(self) -> None:
        self.window = tk.Toplevel(self.parent)
        self.window.title("Yerel Sözlük Oluşturucu")
        self.window.geometry("900x700")
        self.window.configure(bg="#f8f9fa")
        title_label = tk.Label(self.window, text="Yerel Sözlük Oluşturucu",
                              font=("Arial", 16, "bold"), bg="#f8f9fa", fg="#2c3e50")
        title_label.pack(pady=15)
        notebook = ttk.Notebook(self.window)
        notebook.pack(fill="both", expand=True, padx=20, pady=10)
        word_frame = ttk.Frame(notebook, padding=10)
        notebook.add(word_frame, text="Kelime Listesi")
        stats_frame = ttk.Frame(notebook, padding=10)
        notebook.add(stats_frame, text="İstatistikler")
        self.setup_search(word_frame)
        self.text_widget = scrolledtext.ScrolledText(word_frame, font=("Arial", 11), wrap="word")
        self.text_widget.pack(fill="both", expand=True)
        self.stats_text = scrolledtext.ScrolledText(stats_frame, font=("Arial", 11), wrap="word")
        self.stats_text.pack(fill="both", expand=True)
        button_frame = tk.Frame(self.window, bg="#f8f9fa")
        button_frame.pack(pady=10)
        generate_btn = tk.Button(button_frame, text="Sözlük Oluştur", command=self.generate_dictionary,
                               font=("Arial", 11), bg="#3498db", fg="white", width=20, height=2)
        generate_btn.pack(side=tk.LEFT, padx=5)
        save_btn = tk.Button(button_frame, text="TOML Olarak Kaydet", command=self.save_as_toml,
                           font=("Arial", 11), bg="#27ae60", fg="white", width=20, height=2)
        save_btn.pack(side=tk.LEFT, padx=5)
        close_btn = tk.Button(button_frame, text="Kapat", command=self.window.destroy,
                            font=("Arial", 11), bg="#e74c3c", fg="white", width=20, height=2)
        close_btn.pack(side=tk.LEFT, padx=5)
        self.stats_text.insert("1.0", "Sözlük oluşturulduktan sonra istatistikler burada görünecek...")
        self.stats_text.config(state="disabled")
    
    def generate_dictionary(self) -> None:
        """sozluk.toml dosyasindan kelime ciftlerini yukler, kelimeler.toml'dan guncel ise yeniden olusturur"""
        self.word_pairs = []
        sozluk_path = data_path("sozluk.toml")
        kelimeler_path = data_path("kelimeler.toml")

        # Tarih karsilastirmasi icin yardimci fonksiyon
        def parse_datetime(dt_str):
            if not dt_str:
                return None
            try:
                return time.mktime(time.strptime(dt_str, "%Y-%m-%d %H:%M:%S"))
            except (ValueError, TypeError) as e:
                try:
                    return time.mktime(time.strptime(dt_str.split('.')[0], "%Y-%m-%d %H:%M:%S"))
                except (ValueError, TypeError) as e2:
                    logger.debug(f"Datetime parsing hatası: {dt_str} -> {e2}")
                    return None

        # Kelimeler.toml dosyasinin degisiklik zamani
        kelimeler_mtime = os.path.getmtime(kelimeler_path) if os.path.exists(kelimeler_path) else 0

        # 1. Oncelikle sozluk.toml dosyasindan kelime ciftlerini oku
        sozluk_needs_update = False
        if os.path.exists(sozluk_path):
            try:
                import tomllib
                with open(sozluk_path, 'rb') as f:
                    data = tomllib.load(f)

                # Tarih karsilastirmasi
                sozluk_created = None
                if 'metadata' in data and 'created' in data['metadata']:
                    sozluk_created = parse_datetime(data['metadata']['created'])

                # Eger kelimeler.toml sozluk.toml'dan daha yeni ise guncelleme gerekli
                if sozluk_created and kelimeler_mtime > sozluk_created:
                    sozluk_needs_update = True
                    logger.info(f"kelimeler.toml ({time.ctime(kelimeler_mtime)}) sozluk.toml'dan ({time.ctime(sozluk_created)}) daha yeni - guncelleme gerekli")

                if not sozluk_needs_update and 'word_pairs' in data and data['word_pairs']:
                    for pair in data['word_pairs']:
                        self.word_pairs.append({
                            "english": pair.get('english', ''),
                            "turkish": pair.get('turkish', ''),
                            "sentence": pair.get('sentence', ''),
                            "hint": pair.get('hint', '')
                        })
                    self.refresh_text_display(self.word_pairs)
                    self.update_statistics()
                    messagebox.showinfo("Bilgi", f"sozluk.toml dosyasindan {len(self.word_pairs)} kelime cifti yuklendi.")
                    return
                elif sozluk_needs_update:
                    messagebox.showinfo("Bilgi", f"kelimeler.toml dosyasinda yeni kelimeler var. sozluk.toml guncelleniyor...")
                else:
                    messagebox.showwarning("Uyari", f"sozluk.toml dosyasinda 'word_pairs' bolumu bulunamadi veya bos.\nYol: {sozluk_path}")
            except Exception as e:
                logger.warning(f"sozluk.toml okunamadi: {e}")
                messagebox.showerror("Hata", f"sozluk.toml okunamadi:\n{e}\n\nKelimeler.toml'dan olusturulacak.")

        # 2. sozluk.toml yoksa, bos ise veya guncel degilse kelimeler.toml'dan olustur
        if not self.data_loader.entries:
            messagebox.showwarning("Uyari", "Önce bir kelimeler dosyasi yükleyin.")
            return

        for entry in self.data_loader.entries:
            base_word = entry.english if hasattr(entry, 'english') else ""
            original_word = entry.english_raw if hasattr(entry, 'english_raw') else base_word
            hint = entry.hint if hasattr(entry, 'hint') else ""
            if original_word != base_word:
                hint = f"[Orijinal: {original_word}] {hint}"
            self.word_pairs.append({
                "english": original_word,
                "turkish": entry.turkish if hasattr(entry, 'turkish') else "",
                "sentence": entry.sentence if hasattr(entry, 'sentence') else "",
                "hint": hint.strip()
            })
        self.refresh_text_display(self.word_pairs)
        self.update_statistics()
    
    def update_statistics(self) -> None:
        self.stats_text.config(state="normal")
        self.stats_text.delete("1.0", tk.END)
        self.stats_text.insert(tk.END, "📊 Kelime İstatistikleri\n")
        self.stats_text.insert(tk.END, f"Toplam Kelime: {len(self.word_pairs)}\n")
        word_lengths = [len(pair['english']) for pair in self.word_pairs]
        avg_length = sum(word_lengths) / len(word_lengths) if word_lengths else 0
        self.stats_text.insert(tk.END, f"Ortalama Kelime Uzunluğu: {avg_length:.2f}\n")
        if self.word_pairs:
            longest = max(self.word_pairs, key=lambda x: len(x['english']))
            shortest = min(self.word_pairs, key=lambda x: len(x['english']))
            self.stats_text.insert(tk.END, f"En Uzun Kelime: {longest['english']} ({len(longest['english'])} harf)\n")
            self.stats_text.insert(tk.END, f"En Kısa Kelime: {shortest['english']} ({len(shortest['english'])} harf)\n")
        self.stats_text.insert(tk.END, "🔤 Kelime Türleri (yaklaşık):\n")
        suffixes = {}
        for pair in self.word_pairs:
            word = pair['english']
            if len(word) > 3:
                suffix = word[-3:]
                suffixes[suffix] = suffixes.get(suffix, 0) + 1
        common_suffixes = sorted(suffixes.items(), key=lambda x: x[1], reverse=True)[:5]
        self.stats_text.insert(tk.END, "Yaygın Son Ekler:\n")
        for suffix, count in common_suffixes:
            self.stats_text.insert(tk.END, f"  -{suffix}: {count} kelime\n")
        self.stats_text.config(state="disabled")
    
    def save_as_toml(self) -> None:
        if not self.word_pairs:
            messagebox.showwarning("Uyarı", "Önce sözlük oluşturun.")
            return
        file_path = data_path("sozluk.toml")
        try:
            import tomli_w
            # Listeyi TOML uyumlu dict formatına çevir
            toml_data = {
                "word_pairs": self.word_pairs,
                "metadata": {
                    "total_words": len(self.word_pairs),
                    "created": time.strftime("%Y-%m-%d %H:%M:%S")
                }
            }
            with open(file_path, 'wb') as f:
                tomli_w.dump(toml_data, f)
            messagebox.showinfo("Başarılı", f"Sözlük başarıyla kaydedildi: {file_path}")
        except Exception as e:
            messagebox.showerror("Hata", f"Dosya kaydedilemedi: {str(e)}")

def build_paragraph_context_ui(parent, ai_assistant, window):
    """Paragraf bağlam analizi arayüzünü verilen kapsayıcı içine kurar.

    Args:
        parent:      Widget'ların yerleştirileceği frame
        ai_assistant: AIAssistant örneği
        window:      Toplevel pencere (after/winfo_exists ve parent için)
    """
    frame = tk.Frame(parent, bg="#f8f9fa", padx=10, pady=10)
    frame.pack(fill="both", expand=True)

    tk.Label(
        frame,
        text="📝 Paragraf Bağlam Analizi",
        font=("Arial", 14, "bold"), bg="#f8f9fa", fg="#2c3e50"
    ).pack(pady=(0, 5))
    tk.Label(
        frame,
        text=("İngilizce paragrafı girin. Her kelimenin sözlük anlamı değil, "
              "cümledeki bağlamsal Türkçe anlamı parantez içinde yazılır."),
        font=("Arial", 9), bg="#f8f9fa", fg="#7f8c8d", wraplength=620, justify="left"
    ).pack(anchor="w", pady=(0, 8))

    tk.Label(frame, text="İngilizce Paragraf:", font=("Arial", 10, "bold"),
             bg="#f8f9fa").pack(anchor="w")
    input_text = scrolledtext.ScrolledText(
        frame, height=8, font=("Arial", 11), wrap="word"
    )
    input_text.pack(fill="both", expand=True, pady=(2, 8))

    button_frame = tk.Frame(frame, bg="#f8f9fa")
    button_frame.pack(fill="x", pady=(0, 8))

    status_var = tk.StringVar(value="")
    status_label = tk.Label(button_frame, textvariable=status_var,
                            font=("Arial", 9), bg="#f8f9fa", fg="#27ae60")
    status_label.pack(side=tk.RIGHT, padx=8)

    tk.Label(frame, text="Bağlamsal Anlamlandırılmış Paragraf:",
             font=("Arial", 10, "bold"), bg="#f8f9fa").pack(anchor="w")
    result_text = scrolledtext.ScrolledText(
        frame, height=12, font=("Arial", 11), wrap="word"
    )
    result_text.pack(fill="both", expand=True, pady=(2, 0))

    def _copy_result():
        content = result_text.get("1.0", tk.END).strip()
        if not content:
            messagebox.showwarning("Uyarı", "Kopyalanacak sonuç yok.", parent=window)
            return
        try:
            window.clipboard_clear()
            window.clipboard_append(content)
            status_var.set("📋 Panoya kopyalandı")
        except tk.TclError as e:
            logger.error(f"Panoya kopyalama hatası: {e}", exc_info=True)
            messagebox.showerror("Hata", "Sonuç panoya kopyalanamadı.", parent=window)

    def _clear_all():
        input_text.delete("1.0", tk.END)
        result_text.delete("1.0", tk.END)
        status_var.set("")

    def _analyze():
        paragraph = input_text.get("1.0", tk.END).strip()
        if not paragraph:
            messagebox.showwarning("Uyarı", "Lütfen bir paragraf girin!", parent=window)
            return
        if not ai_assistant:
            messagebox.showwarning("Uyarı", "AI asistanı başlatılamadı!", parent=window)
            return

        result_text.delete("1.0", tk.END)
        result_text.insert("1.0", "⏳ AI paragrafı bağlamına göre analiz ediyor...")
        analyze_button.config(state="disabled")
        status_var.set("AI çalışıyor...")
        status_label.config(fg="#27ae60")

        result_queue = queue.Queue()

        def _worker():
            try:
                result = ai_assistant.translate_paragraph_with_context(paragraph)
            except Exception as e:
                logger.error(f"Paragraf bağlam analizi hatası: {e}", exc_info=True)
                result = f"❌ Paragraf analizi başarısız: {e}"
            result_queue.put(result)

        def _poll_result():
            try:
                if not window.winfo_exists():
                    return
            except tk.TclError:
                return

            try:
                result = result_queue.get_nowait()
            except queue.Empty:
                window.after(100, _poll_result)
                return

            result_text.delete("1.0", tk.END)
            result_text.insert("1.0", result)
            analyze_button.config(state="normal")
            if result.startswith("❌"):
                status_var.set("❌ Hata oluştu (ayrıntılar logda)")
                status_label.config(fg="#e74c3c")
            else:
                status_var.set("✅ Tamamlandı")
                status_label.config(fg="#27ae60")

        threading.Thread(target=_worker, daemon=True).start()
        window.after(100, _poll_result)

    analyze_button = tk.Button(
        button_frame, text="🔍 Bağlamsal Anlamları Yaz", command=_analyze,
        font=("Arial", 10), bg="#e67e22", fg="white", padx=10
    )
    analyze_button.pack(side=tk.LEFT, padx=(0, 5))
    tk.Button(
        button_frame, text="📋 Kopyala", command=_copy_result,
        font=("Arial", 10), bg="#3498db", fg="white", padx=10
    ).pack(side=tk.LEFT, padx=5)
    tk.Button(
        button_frame, text="🗑 Temizle", command=_clear_all,
        font=("Arial", 10), bg="#95a5a6", fg="white", padx=10
    ).pack(side=tk.LEFT, padx=5)

    return input_text, result_text


class AdvancedFeaturesWindow:
    def __init__(self, parent, ai_assistant, current_words):
        self.window = tk.Toplevel(parent)
        self.window.title("Gelişmiş AI Özellikleri")
        self.window.geometry("700x500")
        self.ai_assistant = ai_assistant
        self.current_words = current_words
        self.generated_content_type = None
        self.create_interface()
    
    def create_interface(self) -> None:
        notebook = ttk.Notebook(self.window)
        notebook.pack(fill="both", expand=True, padx=10, pady=10)
        quiz_frame = ttk.Frame(notebook, padding=10)
        notebook.add(quiz_frame, text="Quiz Oluştur")
        tk.Button(quiz_frame, text="Quiz Soruları Oluştur", 
                 command=self.generate_quiz,
                 font=("Arial", 11), bg="#3498db", fg="white").pack(pady=5)
        self.quiz_text = scrolledtext.ScrolledText(quiz_frame, height=15)
        self.quiz_text.pack(fill="both", expand=True, pady=5)
        story_frame = ttk.Frame(notebook, padding=10)
        notebook.add(story_frame, text="Hikaye Oluştur")
        tk.Button(story_frame, text="Kelimelerle Hikaye Oluştur",
                 command=self.create_story,
                 font=("Arial", 11), bg="#27ae60", fg="white").pack(pady=5)
        self.story_text = scrolledtext.ScrolledText(story_frame, height=15)
        self.story_text.pack(fill="both", expand=True, pady=5)
        plan_frame = ttk.Frame(notebook, padding=10)
        notebook.add(plan_frame, text="Öğrenme Planı")
        level_frame = tk.Frame(plan_frame)
        level_frame.pack(pady=5)
        tk.Label(level_frame, text="Seviye:", font=("Arial", 10)).pack(side=tk.LEFT, padx=5)
        self.level_var = tk.StringVar(value="intermediate")
        level_combo = ttk.Combobox(level_frame, textvariable=self.level_var, 
                                  values=["beginner", "intermediate", "advanced"], width=12)
        level_combo.pack(side=tk.LEFT, padx=5)
        tk.Button(level_frame, text="Plan Oluştur", command=self.create_plan,
                 font=("Arial", 11), bg="#9b59b6", fg="white").pack(side=tk.LEFT, padx=10)
        self.plan_text = scrolledtext.ScrolledText(plan_frame, height=15)
        self.plan_text.pack(fill="both", expand=True, pady=5)

        paragraph_frame = ttk.Frame(notebook, padding=10)
        notebook.add(paragraph_frame, text="📝 Paragraf Bağlam")
        build_paragraph_context_ui(paragraph_frame, self.ai_assistant, self.window)
    
    def generate_quiz(self) -> None:
        self.quiz_text.delete("1.0", tk.END)
        self.quiz_text.insert("1.0", "Quiz oluşturuluyor...")
        self.generated_content_type = "quiz"
        def create_quiz():
            quiz = self.ai_assistant.generate_quiz_questions(self.current_words, difficulty="medium")
            self.window.after(0, lambda: self.update_text(self.quiz_text, quiz))
        threading.Thread(target=create_quiz, daemon=True).start()
    
    def create_story(self):
        self.story_text.delete("1.0", tk.END)
        self.story_text.insert("1.0", "Hikaye oluşturuluyor...")
        self.generated_content_type = "story"
        def make_story():
            story = self.ai_assistant.create_story_with_words(self.current_words)
            # Kapsam kontrolü
            coverage = self.ai_assistant.check_story_word_coverage(story, self.current_words)
            coverage_info = f"\n\n📊 Kelime Kapsamı Analizi:\n" \
                          f"Toplam bold kelime: {coverage['total_bold_words']}\n" \
                          f"TOML'dan gelen: {coverage['matched_from_toml']}\n" \
                          f"Kapsam oranı: %{coverage['coverage_percent']}\n"
            if coverage['unmatched_words']:
                coverage_info += f"TOML'da olmayanlar: {', '.join(coverage['unmatched_words'])}\n"
            self.window.after(0, lambda: self.update_text(self.story_text, story + coverage_info))
        threading.Thread(target=make_story, daemon=True).start()
    
    def create_plan(self):
        self.plan_text.delete("1.0", tk.END)
        self.plan_text.insert("1.0", "Plan oluşturuluyor...")
        self.generated_content_type = "plan"
        def make_plan():
            level = self.level_var.get()
            known_count = len(self.current_words) if self.current_words else 0
            # Seviyeye göre zayıf alanları özelleştir
            level_lower = level.lower() if level else ""
            if "beginner" in level_lower or "a1" in level_lower or "a2" in level_lower:
                weak_areas = ["temel kelime haznesi", "basit gramer", "telaffuz"]
            elif "intermediate" in level_lower or "b1" in level_lower or "b2" in level_lower:
                weak_areas = ["orta seviye kelimeler", "karmaşık gramer", "collocations"]
            elif "advanced" in level_lower or "c1" in level_lower or "c2" in level_lower:
                weak_areas = ["ileri seviye kelimeler", "deyimler", "nuanced grammar"]
            else:
                weak_areas = ["kelime haznesi", "gramer"]
            plan = self.ai_assistant.suggest_learning_path(level, weak_areas, known_count)
            self.window.after(0, lambda: self.update_text(self.plan_text, plan))
        threading.Thread(target=make_plan, daemon=True).start()
    
    def update_text(self, text_widget, content) -> None:
        text_widget.delete("1.0", tk.END)
        # **markdown bold** → Tkinter bold tag render
        text_widget.tag_configure("bold", font=("Arial", 11, "bold"))
        parts = re.split(r'(\*\*.*?\*\*)', content)
        for part in parts:
            if part.startswith('**') and part.endswith('**') and len(part) > 4:
                text_widget.insert(tk.END, part[2:-2], ("bold",))
            else:
                text_widget.insert(tk.END, part)
        # İçeriği otomatik kaydet - GÜVENLİ SÜRÜM
        if hasattr(self, 'generated_content_type') and content.strip():
            content_type = self.generated_content_type
            # İçerik türüne göre başlık oluştur
            title_map = {
                "quiz": "AI Üretilmiş Quiz Soruları",
                "story": "AI Üretilmiş Hikaye", 
                "plan": "AI Üretilmiş Öğrenme Planı"
            }
            title = title_map.get(content_type, "AI Üretilmiş İçerik")
            try:
                filename = data_path(f"ai_{content_type}_icerikleri.toml")
                timestamp = time.strftime("%Y-%m-%d %H:%M:%S")
                # Benzersiz section key: tür + unix timestamp → duplicate key imkansız
                section_key = f"{content_type.upper()}_{int(time.time())}"
                # Dosya var mı ve boş mu kontrol et
                file_exists = os.path.exists(filename)
                file_is_empty = file_exists and os.path.getsize(filename) == 0
                
                # json.dumps: triple-quote, ters eğik çizgi, kontrol karakteri
                # sorunlarını tek seferde çözer. tomllib bu formatı doğru okur.
                safe_content = json.dumps(content, ensure_ascii=False)
                
                with open(filename, 'a', encoding='utf-8') as f:
                    if not file_exists or file_is_empty:
                        # Dosya yoksa veya boşsa başlık ekle
                        f.write(f"# {title}\n")
                        f.write(f"# Format: TOML\n")
                        f.write(f"#\n")
                    # TOML formatında güvenli string olarak ekle
                    f.write(f"\n[{section_key}]\n")
                    f.write(f'timestamp = "{timestamp}"\n')
                    # json.dumps zaten tırnak içeriyor: "..." → doğrudan yaz
                    f.write(f'content = {safe_content}\n')
                logger.info(f"✅ AI {content_type} kaydedildi → {filename} [{section_key}]")
            except Exception as e:
                logger.error(f"❌ AI içeriği kaydedilemedi: {e}")

class DataExporter:
    def __init__(self, entries):
        self.entries = entries
    
    def export_to_anki(self, filename) -> bool:
        try:
            with open(filename, 'w', newline='', encoding='utf-8') as csvfile:
                writer = csv.writer(csvfile, delimiter=';')
                writer.writerow(['Front', 'Back', 'Example'])
                for entry in self.entries:
                    writer.writerow([entry.english if hasattr(entry, 'english') else "",
                                   entry.turkish if hasattr(entry, 'turkish') else "",
                                   entry.sentence if hasattr(entry, 'sentence') else ""])
            return True
        except Exception as e:
            logger.error(f"Anki export hatası: {e}")
            return False
    
    def export_to_quizlet(self, filename) -> bool:
        try:
            with open(filename, 'w', encoding='utf-8') as f:
                for entry in self.entries:
                    f.write(f"{entry.english}\t{entry.turkish}\n")
            return True
        except Exception as e:
            logger.error(f"Quizlet export hatası: {e}")
            return False

class DifficultySelection:
    def __init__(self, root, entries, explanation_viewer, data_loader):
        self.root = root
        self.entries = entries
        self.explanation_viewer = explanation_viewer
        self.data_loader = data_loader
        self.window = tk.Toplevel(root)
        self.window.title("Zorluk Seçimi / Süre Ayarı")
        self.window.geometry("460x660")
        self.window.configure(bg="#f0f0f0")
        self.center_window()
        title_label = tk.Label(self.window, text="Zorluk Seviyesini Seçin", font=("Arial", 14, "bold"), bg="#f0f0f0")
        title_label.pack(pady=20)
        tk.Button(self.window, text="Kolay (40s)", width=30, height=2, font=("Arial", 12),
                 bg="#4CAF50", fg="white", command=lambda: self.start_flashcard('easy')).pack(pady=10)
        tk.Button(self.window, text="Orta (30s)", width=30, height=2, font=("Arial", 12),
                 bg="#FF9800", fg="white", command=lambda: self.start_flashcard('medium')).pack(pady=10)
        tk.Button(self.window, text="Zor (20s)", width=30, height=2, font=("Arial", 12),
                 bg="#F44336", fg="white", command=lambda: self.start_flashcard('hard')).pack(pady=10)
        tk.Button(self.window, text="🔁 Tekrar Zamanı (Aralıklı)", width=30, height=2, font=("Arial", 12),
                 bg="#3F51B5", fg="white", command=self.start_smart_review).pack(pady=10)
        tk.Button(self.window, text="🎯 Zayıf Kelimeler", width=30, height=2, font=("Arial", 12),
                 bg="#9C27B0", fg="white", command=self.start_weak_words).pack(pady=10)
        manual_frame = tk.LabelFrame(self.window, text="Manuel Süre Ayarı", font=("Arial", 12, "bold"), bg="#f0f0f0")
        manual_frame.pack(pady=10, padx=40, fill="x")
        inner_frame = tk.Frame(manual_frame, bg="#f0f0f0")
        inner_frame.pack(pady=15)
        tk.Label(inner_frame, text="Süre (saniye):", font=("Arial", 12), bg="#f0f0f0").pack(side=tk.LEFT, padx=5)
        self.manual_entry = tk.Entry(inner_frame, width=10, font=("Arial", 12))
        self.manual_entry.insert(0, "30")
        self.manual_entry.pack(side=tk.LEFT, padx=10)
        tk.Button(inner_frame, text="Başlat", command=self.start_manual,
                 font=("Arial", 12), bg="#2196F3", fg="white", padx=15, pady=5).pack(side=tk.LEFT, padx=10)
        info_label = tk.Label(self.window, text="Manuel süre için 10-120 saniye arası değer girin",
                             font=("Arial", 10), bg="#f0f0f0", fg="#666666")
        info_label.pack(pady=10)
        
        # ✅ Pencere kapatma protocol handler'ı
        self.window.protocol("WM_DELETE_WINDOW", self.on_window_close)
    
    def on_window_close(self) -> None:
        """Zorluk seçimi penceresi kapatıldığında ana pencereyi geri göster"""
        self.window.destroy()
        self.root.deiconify()
    
    def center_window(self):
        try:
            if not self.window.winfo_exists():
                return
        except tk.TclError:
            return
        self.window.update_idletasks()
        width = self.window.winfo_width()
        height = self.window.winfo_height()
        x = (self.window.winfo_screenwidth() // 2) - (width // 2)
        y = (self.window.winfo_screenheight() // 2) - (height // 2)
        self.window.geometry(f"{width}x{height}+{x}+{y}")
    
    def start_flashcard(self, difficulty) -> None:
        LEVEL_MAP = {
            'easy': {'A1', 'A2'},
            'medium': {'B1', 'B2'},
            'hard': {'C1', 'C2'},
        }
        target_levels = LEVEL_MAP.get(difficulty, set())

        def _norm_cefr(value) -> str:
            if value is None:
                return ""
            return str(value)

        # Geçerli kelimeleri say (nokta/sembol hariç)
        available = [
            e for e in self.entries
            if self.data_loader._is_valid_word_entry(getattr(e, 'english', ''))
            and _norm_cefr(getattr(e, 'cefr_level', '')).strip().upper() in target_levels
        ]

        if not available:
            # Mevcut dağılımı göster
            from collections import Counter
            dist = Counter(
                _norm_cefr(getattr(e, 'cefr_level', '?'))
                for e in self.entries
                if self.data_loader._is_valid_word_entry(getattr(e, 'english', ''))
            )
            dist_text = "\n".join(
                f"  {lv}: {cnt} kelime"
                for lv, cnt in sorted(dist.items())
                if lv
            ) or "  (seviye bilgisi yok)"

            difficulty_display = (difficulty or "Tümü").upper()
            messagebox.showwarning(
                "Seviye Uyarısı",
                f"'{difficulty_display}' seviyesinde uygun kelime bulunamadı.\n\n"
                f"Mevcut CEFR dağılımı:\n{dist_text}\n\n"
                f"Bu cümledeki kelimeler ağırlıklı olarak A1-B2 seviyesinde.\n"
                f"Daha fazla cümle analiz ederek C1/C2 kelimeler ekleyin\n"
                f"veya 'Orta' seviyeyi deneyin."
            )
            return

        self.window.destroy()
        # ✅ self.root.deiconify() KALDIRILDI
        # FlashcardMode.show_final_results (satır 5232) ve
        # close_flashcard (satır 5245) zaten master.deiconify() çağırıyor.
        # Burada çağırmak ana pencereyi flashcard açılmadan önce gösterir.
        FlashcardMode(
            self.root,
            self.entries,
            explanation_viewer=self.explanation_viewer,
            difficulty=difficulty,
            data_loader=self.data_loader,
        )

    def start_smart_review(self) -> None:
        """Tekrar zamanı gelmiş kelimelerle aralıklı tekrar oturumu başlat."""
        self.window.destroy()
        FlashcardMode(
            self.root,
            self.entries,
            explanation_viewer=self.explanation_viewer,
            data_loader=self.data_loader,
            mode='review',
        )

    def start_weak_words(self) -> None:
        """Başarı oranı düşük kelimelerle hedefli çalışma oturumu başlat."""
        self.window.destroy()
        FlashcardMode(
            self.root,
            self.entries,
            explanation_viewer=self.explanation_viewer,
            data_loader=self.data_loader,
            mode='weak',
        )

    def start_manual(self) -> None:
        try:
            time_sec = int(self.manual_entry.get())
            if not (10 <= time_sec <= 120):
                raise ValueError
        except ValueError:
            messagebox.showerror(
                "Hata",
                "Lütfen 10-120 saniye arası geçerli bir sayı girin!",
            )
            return

        self.window.destroy()
        # ✅ self.root.deiconify() KALDIRILDI — aynı gerekçe
        FlashcardMode(
            self.root,
            self.entries,
            explanation_viewer=self.explanation_viewer,
            manual_time=time_sec,
            data_loader=self.data_loader,
        )

class FlashcardMode:
    def __init__(self, root, entries, explanation_viewer=None, difficulty=None, manual_time=None, data_loader=None, mode=None):
        self.window = tk.Toplevel(root)
        self.mode = mode
        if mode == 'review':
            self.window.title("Tekrar Zamanı (Aralıklı Tekrar)")
        elif mode == 'weak':
            self.window.title("Zayıf Kelimeler")
        else:
            self.window.title("Flashcard Modu")
        self.window.geometry("1000x800")
        # #1 DÜZELTMESİ: CEFR seviyesine göre filtrele (Zipf skoru kullanarak)
        # Orijinal entries'i sakla (çoktan seçmeli seçenekler için)
        self.all_entries = entries
        self.learning_stats = root.learning_stats if hasattr(root, 'learning_stats') else LearningStats()
        filtered_entries = self._filter_by_cefr_level(entries, difficulty)
        if self.mode in ('review', 'weak'):
            filtered_entries = self._filter_entries_by_mode(filtered_entries, self.mode)

        # Boş entries kontrolü - yetersiz kelime varsa uyarı göster ve çık
        if not filtered_entries:
            if self.mode == 'review':
                messagebox.showinfo(
                    "Tekrar Zamanı",
                    "Şu an tekrar zamanı gelmiş kelime yok.\n\n"
                    "Kelimeleri çalıştıkça aralıklı tekrar planı oluşur."
                )
            elif self.mode == 'weak':
                messagebox.showinfo(
                    "Zayıf Kelimeler",
                    "Henüz zayıf kelime yok.\n\nÖnce birkaç kelime çalışın."
                )
            else:
                from collections import Counter
                dist = Counter(
                    getattr(e, 'cefr_level', '?')
                    for e in entries
                    if hasattr(e, 'cefr_level') and e.cefr_level
                )
                dist_text = "\n".join(
                    f"  {lv}: {cnt} kelime"
                    for lv, cnt in sorted(dist.items())
                ) or "  (seviye bilgisi yok)"

                difficulty_display = (difficulty or "Tümü").upper()
                messagebox.showwarning(
                    "Seviye Uyarısı",
                    f"'{difficulty_display}' seviyesinde uygun kelime bulunamadı.\n\n"
                    f"Mevcut CEFR dağılımı:\n{dist_text}\n\n"
                    f"Daha fazla cümle analiz ederek bu seviyede kelime ekleyin\n"
                    f"veya farklı bir zorluk seviyesi deneyin."
                )
            self.window.destroy()
            return

        if self.mode in ('review', 'weak'):
            self.entries = filtered_entries
        else:
            # Cümle bazlı gruplama ve rastgele kelime seçimi
            self.entries = self._select_words_by_session(filtered_entries, difficulty)

        # Boş kontrol — _select_words_by_session boş dönebilir
        if not self.entries:
            messagebox.showwarning(
                "Uyarı",
                "Seçilen kriterlere uygun kelime bulunamadı.\n\n"
                "Farklı bir zorluk seviyesi deneyin veya\n"
                "önce daha fazla cümle analizi yapın."
            )
            self.window.destroy()
            return  # __init__'ten çık, show_card çağrılmaz

        self.current_index = 0
        self.correct_count = 0
        self.timer_id = None
        self._auto_next_id = None
        self.canvas = None
        self.selected_choice = None
        self.card_history = []
        if manual_time:
            self.time_per_card = manual_time
        elif difficulty == 'easy':
            self.time_per_card = 40
        elif difficulty == 'medium':
            self.time_per_card = 30
        elif difficulty == 'hard':
            self.time_per_card = 20
        else:
            self.time_per_card = 30
        self.window.protocol("WM_DELETE_WINDOW", self.close_flashcard)
        self.data_loader = data_loader if data_loader else WordDataLoader()
        if explanation_viewer:
            self.explanation_viewer = explanation_viewer
        else:
            self.explanation_viewer = WordExplanationViewer(self.window, data_loader=self.data_loader)
        self.center_window()
        self.show_card()
    
    def _filter_by_cefr_level(self, entries, difficulty):
        """CEFR seviyesine göre entry'leri filtrele (Sadece TOML seviye alanı, wordfreq yok)"""
        logger.info(f"🔍 CEFR filtreleme: difficulty={difficulty}, toplam={len(entries)}")

        if not difficulty:
            return entries

        LEVEL_MAP = {
            'easy': {'A1', 'A2'},
            'medium': {'B1', 'B2'},
            'hard': {'C1', 'C2'},
        }
        target_levels = LEVEL_MAP.get(difficulty)
        if not target_levels:
            return entries

        def get_level(e):
            lv = getattr(e, 'cefr_level', None)
            return lv.strip().upper() if lv and lv.strip() else None

        toml_entries = [e for e in entries if get_level(e) is not None]
        target_entries = [e for e in toml_entries if get_level(e) in target_levels]

        # Mevcut dağılımı logla
        from collections import Counter
        dist = Counter(get_level(e) for e in toml_entries if get_level(e))
        logger.info(f"  CEFR dağılımı: {dict(sorted(dist.items()))}")
        logger.info(f"  Hedef {target_levels}: {len(target_entries)}/{len(toml_entries)}")

        # Fallback kaldırıldı - yetersiz kelime varsa boş liste döndür
        return target_entries
    
    def _select_words_by_session(self, filtered_entries, difficulty):
        """Cümle bazlı gruplama ve rastgele kelime seçimi"""
        logger.info(f"🎯 Oturum bazlı kelime seçimi: difficulty={difficulty}, entries={len(filtered_entries)}")

        # Boş entries kontrolü
        if not filtered_entries:
            logger.warning("⚠️ Filtrelenmiş entries boş, geri dönülüyor")
            return []

        # Hata 11 (Option A): session_words feature kaldırıldı - önceki oturum hariç tutma yapılmıyor
        available_entries = filtered_entries

        logger.info(f"📊 Mevcut kelimeler: {len(available_entries)}/{len(filtered_entries)}")
        
        # Cümle bazlı gruplama
        sentence_groups = {}
        for entry in available_entries:
            sentence = getattr(entry, 'sentence', '')
            if not sentence:
                sentence = 'no_sentence'
            if sentence not in sentence_groups:
                sentence_groups[sentence] = []
            sentence_groups[sentence].append(entry)
        
        logger.info(f"📊 Cümle grupları: {len(sentence_groups)} farklı cümle")

        # Bilinemeyen kelimeleri önceliklendir (mastery < 50)
        weak_ids = set()
        strong_ids = set()
        for entry in available_entries:
            word = getattr(entry, 'english', '').lower()
            mastery = self.learning_stats.get_mastery_level(word)
            if mastery < 50:
                weak_ids.add(id(entry))
            else:
                strong_ids.add(id(entry))

        logger.info(f"📈 Bilinemeyen kelimeler: {len(weak_ids)}, Bilinen kelimeler: {len(strong_ids)}")

        # Her cümleden rastgele kelime seç
        selected_words = []
        # HATA-K2: sentence_groups boşsa erken dön
        if not sentence_groups:
            logger.warning("⚠️ Cümle grubu bulunamadı, mevcut tüm kelimeler seçiliyor")
            return available_entries
        words_per_sentence = max(1, min(3, len(available_entries) // len(sentence_groups)))

        for sentence, words in sentence_groups.items():
            # Önce bu cümleden bilinemeyen kelimeleri seç (O(1) lookup with sets)
            weak_in_sentence = [w for w in words if id(w) in weak_ids]
            strong_in_sentence = [w for w in words if id(w) in strong_ids]
            
            # Bilinemeyen kelimeleri öncelikli seç
            if weak_in_sentence:
                selected = random.sample(weak_in_sentence, min(words_per_sentence, len(weak_in_sentence)))
                selected_words.extend(selected)
            # Yeterli bilinemeyen yoksa bilinenlerden seç
            elif strong_in_sentence:
                selected = random.sample(strong_in_sentence, min(words_per_sentence, len(strong_in_sentence)))
                selected_words.extend(selected)
        
        # Yeterli kelime yoksa geriye kalanlardan rastgele seç
        if len(selected_words) < len(available_entries):
            remaining = [e for e in available_entries if e not in selected_words]
            needed = min(len(available_entries) - len(selected_words), len(remaining))
            if needed > 0:
                selected_words.extend(random.sample(remaining, needed))

        # Hata 11 (Option A): session tracking kaldırıldı

        # Karıştır, sonra tekrar zamanı gelmiş/zayıf kelimeleri öne al
        random.shuffle(selected_words)
        selected_words.sort(key=self._review_priority_key)
        
        logger.info(f"✅ Seçilen kelimeler: {len(selected_words)}/{len(available_entries)}")
        return selected_words

    def _review_priority_key(self, entry):
        """Kart sırası: önce tekrar zamanı gelmiş, sonra en yakın vadeli, sonra zayıf."""
        word = (getattr(entry, 'english', '') or '').strip().lower()
        now = time.time()
        due_at = self.learning_stats.get_due_timestamp(word)
        mastery = self.learning_stats.get_mastery_level(word)
        return (0 if due_at <= now else 1, due_at, mastery)

    def _filter_entries_by_mode(self, entries, mode):
        """Tekrar veya zayıf kelime modu için entry'leri seç ve sırala."""
        valid = [
            e for e in entries
            if (getattr(e, 'english', '') or '').strip() and len(e.english.strip()) >= 2
        ]
        if mode == 'weak':
            weak_words = set(self.learning_stats.get_weak_words())
            selected = [e for e in valid if e.english.strip().lower() in weak_words]
            selected.sort(key=lambda e: (
                self.learning_stats.get_mastery_level(e.english.strip().lower()),
                self.learning_stats.get_due_timestamp(e.english.strip().lower()),
            ))
            return selected
        if mode == 'review':
            now = time.time()
            studied = self.learning_stats.stats
            selected = [
                e for e in valid
                if e.english.strip().lower() in studied
                and self.learning_stats.is_word_due(e.english.strip().lower(), now)
            ]
            selected.sort(key=lambda e: self.learning_stats.get_due_timestamp(e.english.strip().lower()))
            return selected
        return valid
    
    def show_enhanced_pronunciation_display(self, word) -> None:
        """Gelişmiş telaffuz gösterimi"""
        # Mevcut telaffuz
        current_pron = self.get_pronunciation(word)
        # Gelişmiş telaffuz (yeni sistem)
        enhanced_pron = self.data_loader.get_phonetic_pronunciation(word)
        # Eğer gelişmiş sistem daha iyi sonuç veriyorsa onu kullan
        if enhanced_pron and len(enhanced_pron) > 3 and '/' in enhanced_pron:
            return enhanced_pron
        else:
            return current_pron
    
    def center_window(self):
        """Pencereyi ekranın ortasına konumlandır"""
        try:
            if not self.window.winfo_exists(): return
        except tk.TclError: return
        self.window.update_idletasks()
        w = self.window.winfo_width()
        h = self.window.winfo_height()
        x = (self.window.winfo_screenwidth() // 2) - (w // 2)
        y = (self.window.winfo_screenheight() // 2) - (h // 2)
        self.window.geometry(f"{w}x{h}+{x}+{y}")
    
    def show_card(self) -> None:
        # v90-DUZELTME: Kelime tablosu/chunk otomatik render KALDIRILDI
        if self.current_index >= len(self.entries):
            self.show_final_results()
            return
        if hasattr(self, 'canvas_unbind') and self.canvas_unbind:
            try:
                self.canvas_unbind()
            except Exception as e:
                logger.debug(f"canvas_unbind hatası: {e}")
            self.canvas_unbind = None
        entry = self.entries[self.current_index]
        self.window.title(f"Flashcard Modu — Kart {self.current_index+1}/{len(self.entries)}")
        word = entry.english if hasattr(entry, 'english') else ""
        if len(self.card_history) == self.current_index:
            self.card_history.append({
                'index': self.current_index,
                'answered': False,
                'answer_shown': False
            })
        # HATA-O18: winfo_children race condition guard
        try:
            if self.window.winfo_exists():
                for widget in self.window.winfo_children():
                    widget.destroy()
        except tk.TclError:
            return
        self.time_left = self.time_per_card
        self.selected_choice = None
        if self.timer_id:
            try:
                self.window.after_cancel(self.timer_id)
            except tk.TclError:
                pass
        main_frame = tk.Frame(self.window)
        main_frame.pack(fill=tk.BOTH, expand=True)
        canvas = tk.Canvas(main_frame)
        scrollbar = ttk.Scrollbar(main_frame, orient="vertical", command=canvas.yview)
        canvas.configure(yscrollcommand=scrollbar.set)
        scrollable_frame = tk.Frame(canvas)
        scrollable_frame.bind("<Configure>", lambda e: canvas.configure(scrollregion=canvas.bbox("all")))
        canvas.create_window((0, 0), window=scrollable_frame, anchor="nw")
        canvas.configure(yscrollcommand=scrollbar.set)
        frame = tk.Frame(scrollable_frame, padx=15, pady=15)
        frame.pack(fill=tk.BOTH, expand=True)
        top_frame = tk.Frame(frame)
        top_frame.pack(fill='x', pady=(0, 10))
        card_info = tk.Label(top_frame, text=f"Kart: {self.current_index + 1}/{len(self.entries)}",
                            font=("Arial", 12, "bold"), fg="navy")
        card_info.pack(side=tk.LEFT)
        # ✅ YENİ: Kelime öğrenme durumu (mastery level)
        if hasattr(self, 'learning_stats'):
            mastery = self.learning_stats.get_mastery_level(word)
            if mastery > 0:
                difficulty_color = "#27ae60" if mastery > 70 else "#f39c12" if mastery > 40 else "#e74c3c"
                difficulty_text = "Öğrenildi" if mastery > 70 else "Orta" if mastery > 40 else "Zor"
                tk.Label(top_frame, text=f"Durum: {difficulty_text} ({int(mastery)}%)",
                        font=("Arial", 10), fg=difficulty_color).pack(side=tk.LEFT, padx=10)
        right_info_frame = tk.Frame(top_frame)
        right_info_frame.pack(side=tk.RIGHT)
        score_label = tk.Label(right_info_frame, text=f"Skor: {self.correct_count}", font=("Arial", 12, "bold"))
        score_label.pack(side=tk.LEFT, padx=10)
        timer_label = tk.Label(right_info_frame, text=f"Kalan Süre: {self.time_left}s",
                              font=("Arial", 12, "bold"), fg="purple")
        timer_label.pack(side=tk.LEFT, padx=10)
        # ✅ GÜNCELLENDİ: Gelişmiş telaffuz gösterimi
        eng_label = tk.Label(frame, text=f"{word.capitalize()} ({self.show_enhanced_pronunciation_display(word)})",
                             font=("Arial", 16, "bold"), cursor="hand2", fg="darkblue")
        eng_label.pack(anchor='w', pady=5)
        
        # İngilizce cümle göster
        sentence = entry.sentence if hasattr(entry, 'sentence') else ""
        if sentence:
            sent_text = tk.Text(frame, font=("Arial", 13), fg="blue", wrap='word', height=4, width=90, bg="#f0f8ff")
            sent_text.insert('end', sentence)
            sent_text.config(state='disabled')
            sent_text.pack(anchor='w', pady=5)
            eng_label.bind('<Button-1>', self.make_highlight(sent_text, word))
        else:
            logger.warning(f"Cümle bulunamadı: {word}")
        
        # Türkçe anlam göster (başlangıçta gizli, "Cevabı Göster" ile açılır)
        turkish = entry.turkish if hasattr(entry, 'turkish') else ""
        turkish_sentence = entry.turkish_sentence if hasattr(entry, 'turkish_sentence') else ""
        
        # Cevap çerçevesi — cümlenin hemen altında sabit, içerik gizli başlar
        self.answer_frame = tk.Frame(frame, bg="#e8f5e9", padx=10, pady=5)
        self.answer_frame.pack(fill="x", pady=5)  # Sabit konum — cümlenin hemen altı

        self.answer_var = tk.StringVar(value="")  # Başlangıçta boş
        self.answer_label = tk.Label(self.answer_frame, textvariable=self.answer_var,
                                     font=("Arial", 12), bg="#e8f5e9", fg="#2e7d32",
                                     wraplength=700, justify="left")
        self.answer_label.pack(anchor="w")

        # Gösterilecek metni hazırla ama StringVar'ı boş bırak (buton ile doldurulacak)
        if turkish or turkish_sentence:
            self._pending_answer = f"🇹🇷 {turkish}"
            if turkish_sentence:
                self._pending_answer += f"\n📝 {turkish_sentence}"
        else:
            logger.warning(f"Türkçe anlam bulunamadı: {word}")
            self._pending_answer = "Türkçe anlam bulunamadı"
        
        # Kelime tablosu ve chunk analizi yalnızca buton ile popup'ta gösterilir
        # (show_inline_toml_info metodu ile — aşağıdaki button_frame'de buton mevcut)

        button_frame = tk.Frame(frame)
        button_frame.pack(fill='x', pady=5)
        tk.Button(button_frame, text="Detaylı Açıklama",
                 command=lambda: self.explanation_viewer.show_explanation_window(word, entry.sentence if hasattr(entry, 'sentence') else ""),
                 font=("Arial", 10), bg="#0984e3", fg="white").pack(side=tk.LEFT, padx=5)
        tk.Button(button_frame, text="📋 Kelime Tablosu & Chunk",
                 command=lambda: self.show_inline_toml_info(frame, entry),
                 font=("Arial", 10), bg="#8e44ad", fg="white").pack(side=tk.LEFT, padx=5)
        tk.Button(button_frame, text="Cevabı Göster",
                 command=self.show_answer,
                 font=("Arial", 10), bg="#27ae60", fg="white").pack(side=tk.LEFT, padx=5)
        # ✅ YENİ: Telaffuz detayları butonu
        tk.Button(button_frame, text="🔊 Telaffuz Detayları",
                 command=lambda: self.show_pronunciation_details(word, entry.sentence if hasattr(entry, 'sentence') else ""),
                 font=("Arial", 9), bg="#16a085", fg="white").pack(side=tk.LEFT, padx=5)
        # Çoktan seçmeli için tüm kelime havuzunu kullan (filtrelenmiş olsa bile)
        if len(self.all_entries) >= 4:
            self.setup_multiple_choice(frame, entry)
        self.setup_guess_input(frame, entry)
        self.setup_navigation_buttons(frame, entry)
        self.canvas = canvas
        canvas.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")
        
        # HATA 25 DÜZELTMESİ: Hem Windows/Mac (MouseWheel) hem Linux (Button-4/5) scroll desteği
        def _on_mousewheel(event):
            try:
                if event.num == 5 or getattr(event, 'delta', 0) < 0:
                    canvas.yview_scroll(1, "units")
                elif event.num == 4 or getattr(event, 'delta', 0) > 0:
                    canvas.yview_scroll(-1, "units")
            except tk.TclError:
                pass  # Canvas yok edildi, sessizce yoksay
        
        # Scoped mousewheel binding
        _bind_scroll, _unbind_scroll = _make_scoped_scroll(canvas)
        _bind_scroll()
        self.canvas_unbind = _unbind_scroll  # stop_timer'da çağır
        self.setup_timer(timer_label, entry)
    
    def show_inline_toml_info(self, parent_frame, entry) -> None:
        """kelimeler.toml'den kelime tablosu ve chunk analizini popup'ta göster"""
        sentence = entry.sentence if hasattr(entry, 'sentence') else ""
        word = entry.english if hasattr(entry, 'english') else ""
        
        info_win = tk.Toplevel(self.window)
        info_win.title(f"📋 Kelime Tablosu & Chunk Analizi — {word}")
        info_win.geometry("780x600")
        info_win.configure(bg="#f0f4f8")
        
        header = tk.Label(info_win, text=f"📋 {word.upper()} — Kelime Tablosu & Chunk Analizi",
                          font=("Arial", 13, "bold"), bg="#2c3e50", fg="white", pady=8)
        header.pack(fill="x")
        
        # Cümle göster
        if sentence:
            sent_frame = tk.Frame(info_win, bg="#d6eaf8", pady=6, padx=10)
            sent_frame.pack(fill="x", padx=10, pady=(8, 0))
            tk.Label(sent_frame, text="📝 İngilizce Cümle:", font=("Arial", 10, "bold"), bg="#d6eaf8").pack(anchor="w")
            tk.Label(sent_frame, text=sentence, font=("Arial", 11), bg="#d6eaf8",
                     wraplength=740, justify="left").pack(anchor="w", pady=(2, 0))
        
        notebook = ttk.Notebook(info_win)
        notebook.pack(fill="both", expand=True, padx=10, pady=8)

        loading_lbl = tk.Label(info_win, text="Yükleniyor...", font=("Arial", 11), bg="#f0f4f8")
        loading_lbl.pack()

        def _io_worker():
            """Sadece disk IO — UI yok."""
            result = {
                'words_list': [],
                'chunks_list': [],
                'sentence_elements_list': [],
                'turkish_sentence': '',
                'error': None
            }
            try:
                import re
                
                toml_data = {}
                entry_data = None
                
                logger.info(f"🔍 TOML arama başlıyor: sentence={sentence[:50] if sentence else 'YOK'}...")
                
                if sentence:
                    # Hata 7 düzeltmesi: Önce kullanıcının açtığı dosyayı dene
                    filepath = (
                        getattr(self.data_loader, 'last_file_path', None)
                        or data_path("kelimeler.toml")
                    )
                    if os.path.exists(filepath):
                        try:
                            import tomllib
                            with open(filepath, 'rb') as f:
                                toml_data = tomllib.load(f)
                        except ImportError:
                            try:
                                import tomli as tomllib
                                with open(filepath, 'rb') as f:
                                    toml_data = tomllib.load(f)
                            except ImportError:
                                import toml
                                with open(filepath, 'r', encoding='utf-8') as f:
                                    toml_data = toml.load(f)
                        
                        logger.info(f"📊 TOML yapısı: {type(toml_data)}, keys: {list(toml_data.keys())[:5]}")
                        
                        # Cümle eşleştirme - flat yapıyı destekle
                        search_normalized = re.sub(r'\s+', ' ', sentence.strip().lower())
                        
                        # Flat yapı: toml_data direkt olarak entry'dir
                        if 'original_sentence' in toml_data:
                            stored = toml_data.get('original_sentence', '').strip()
                            stored_normalized = re.sub(r'\s+', ' ', stored.lower())
                            logger.info(f"🔍 Flat yapı - Stored: {repr(stored[:50])}")
                            logger.info(f"🔍 Flat yapı - Search: {repr(search_normalized[:50])}")
                            if stored_normalized == search_normalized:
                                entry_data = toml_data
                                logger.info(f"✅ Cümle eşleşti (flat yapı)")
                        else:
                            # Nested yapı: dict of dicts
                            for key, value in toml_data.items():
                                if isinstance(value, dict) and value.get('original_sentence'):
                                    stored = value.get('original_sentence', '').strip()
                                    stored_normalized = re.sub(r'\s+', ' ', stored.lower())
                                    if stored_normalized == search_normalized:
                                        entry_data = value
                                        logger.info(f"✅ Cümle eşleşti: key={key}")
                                        break
                        
                        # Verileri çek — [[s_xxx.words]] ve [[s_xxx.chunks]] → liste formatı
                        if entry_data:
                            # Words verisini çek
                            w_val = entry_data.get('words')
                            if isinstance(w_val, list):
                                result['words_list'] = w_val
                            elif isinstance(w_val, dict):
                                result['words_list'] = w_val.get('words', [])
                            # Chunks verisi çek
                            c_val = entry_data.get('chunk')
                            if isinstance(c_val, list):
                                result['chunks_list'] = c_val
                            elif isinstance(c_val, dict):
                                result['chunks_list'] = c_val.get('chunk', [])
                            # cumle_ogeleri verisi çek
                            if 'cumle_ogeleri' in entry_data:
                                result['sentence_elements_list'] = entry_data.get('cumle_ogeleri', [])
                            elif 'chunks' in entry_data:
                                result['sentence_elements_list'] = entry_data.get('chunks', [])
                            # Türkçe çeviri
                            translation_data = entry_data.get('translation', {})
                            if isinstance(translation_data, dict):
                                result['turkish_sentence'] = translation_data.get('turkish', '')
                
                # Entry'den de çeviri al (TOML yoksa)
                if not result['turkish_sentence'] and hasattr(entry, 'turkish_sentence'):
                    result['turkish_sentence'] = entry.turkish_sentence
                
                logger.info(f"📊 words_list: {len(result['words_list'])} items, chunks_list: {len(result['chunks_list'])} items")
                
            except Exception as e:
                result['error'] = str(e)
                logger.error(f"_io_worker hatası: {e}", exc_info=True)

            # UI oluşturmayı ANA THREAD'E yönlendir
            info_win.after(0, lambda r=result: _build_ui(r))

        def _build_ui(result) -> None:
            """Sadece UI oluşturma — ana thread'de çalışır."""
            try:
                if loading_lbl.winfo_exists():
                    loading_lbl.destroy()
            except tk.TclError:
                pass

            if result['error']:
                tk.Label(info_win, text=f"Hata: {result['error']}", 
                         font=("Arial", 11), fg="red", bg="#f0f4f8").pack(expand=True)
                return

            words_list = result['words_list']
            chunks_list = result['chunks_list']
            sentence_elements_list = result['sentence_elements_list']
            turkish_sentence = result['turkish_sentence']

            # --- Kelime Tablosu sekmesi ---
            table_tab = ttk.Frame(notebook, padding=8)
            notebook.add(table_tab, text="📊 Kelime Tablosu")
            
            if words_list:
                cols = ("Kelime", "Türkçe Anlam", "Cümle Öğesi")
                tree_frame = tk.Frame(table_tab)
                tree_frame.pack(fill="both", expand=True)
                tree = ttk.Treeview(tree_frame, columns=cols, show="headings", height=12)
                for col in cols:
                    tree.heading(col, text=col)
                    tree.column(col, width=240, anchor="w")
                for w_data in words_list:
                    if isinstance(w_data, dict):
                        w = w_data.get('word', '')
                        m = w_data.get('meaning', '')
                        e = w_data.get('element', '')
                        tree.insert("", "end", values=(w, m, e))
                yscroll = ttk.Scrollbar(tree_frame, orient="vertical", command=tree.yview)
                tree.configure(yscrollcommand=yscroll.set)
                tree.pack(side="left", fill="both", expand=True)
                yscroll.pack(side="right", fill="y")
                # Seçili kelimeyi vurgula
                for item in tree.get_children():
                    vals = tree.item(item, 'values')
                    if vals and word.lower() in vals[0].lower():
                        tree.selection_set(item)
                        tree.see(item)
                        break
            else:
                tk.Label(table_tab,
                         text="Bu kelime için kayıtlı tablo verisi yok.\n\n"
                              "kelimeler.toml dosyasına tablo verisi ekleyin.",
                         font=("Arial", 11), fg="#7f8c8d", justify="center").pack(expand=True)
            
            # --- Cümle Analizi sekmesi (eski chunk) ---
            sentence_elements_tab = ttk.Frame(notebook, padding=8)
            notebook.add(sentence_elements_tab, text="🔍 Cümle Analizi")

            if sentence_elements_list:
                elem_cols = ("Kelime Grubu", "Tür", "İşlev", "Türkçe Çeviri")
                elem_frame = tk.Frame(sentence_elements_tab)
                elem_frame.pack(fill="both", expand=True)
                etree = ttk.Treeview(elem_frame, columns=elem_cols, show="headings", height=12)
                etree.column("Kelime Grubu", width=200)
                etree.column("Tür", width=80)
                etree.column("İşlev", width=130)
                etree.column("Türkçe Çeviri", width=200)
                for col in elem_cols:
                    etree.heading(col, text=col)
                for ch in sentence_elements_list:
                    elem_text = ch.get('text', ch.get('chunk', ''))
                    elem_type = ch.get('type', '')
                    elem_func = ch.get('function', '')
                    elem_trans = ch.get('translation', '')
                    etree.insert("", "end", values=(elem_text, elem_type, elem_func, elem_trans))
                escroll = ttk.Scrollbar(elem_frame, orient="vertical", command=etree.yview)
                etree.configure(yscrollcommand=escroll.set)
                etree.pack(side="left", fill="both", expand=True)
                escroll.pack(side="right", fill="y")
            else:
                msg = ("Bu cümle için cümle analizi bulunamadı.\n\n"
                       "kelimeler.toml dosyasında [cümle_öğeleri] bölümü olmayabilir.")
                tk.Label(sentence_elements_tab, text=msg, font=("Arial", 11),
                         fg="#7f8c8d", justify="center").pack(expand=True)

            # --- Chunk Analizi sekmesi (yeni format) ---
            chunk_tab = ttk.Frame(notebook, padding=8)
            notebook.add(chunk_tab, text="🧩 Chunk Analizi")

            # Scrollable canvas
            canvas = tk.Canvas(chunk_tab, bg="#f8f9fa", highlightthickness=0)
            scrollbar = ttk.Scrollbar(chunk_tab, orient="vertical", command=canvas.yview)
            scrollable_frame = tk.Frame(canvas, bg="#f8f9fa")

            scrollable_frame.bind(
                "<Configure>",
                lambda e: canvas.configure(scrollregion=canvas.bbox("all"))
            )

            canvas.create_window((0, 0), window=scrollable_frame, anchor="nw")
            canvas.configure(yscrollcommand=scrollbar.set)

            canvas.pack(side="left", fill="both", expand=True)
            scrollbar.pack(side="right", fill="y")

            # Mouse wheel scroll
            def _on_mousewheel(event):
                try:
                    if event.num == 5 or getattr(event, 'delta', 0) < 0:
                        canvas.yview_scroll(1, "units")
                    elif event.num == 4 or getattr(event, 'delta', 0) > 0:
                        canvas.yview_scroll(-1, "units")
                except tk.TclError:
                    pass

            # Scoped mousewheel binding
            _bind_scroll, _unbind_scroll = _make_scoped_scroll(canvas)
            _bind_scroll()
            chunk_tab.bind("<Destroy>", lambda e: _unbind_scroll())

            logger.info(f"📊 chunk_new_list: {len(chunks_list)} items")

            if chunks_list:
                for idx, ch in enumerate(chunks_list, 1):
                    chunk_frame = tk.Frame(scrollable_frame, bg="white", relief="ridge", borderwidth=2)
                    chunk_frame.pack(fill="x", padx=10, pady=8)

                    chunk_text = ch.get('text', ch.get('chunk', ''))
                    chunk_meaning = ch.get('meaning', '')

                    tk.Label(chunk_frame, text=f"Chunk {idx}",
                            font=("Arial", 11, "bold"), fg="#3498db", bg="white").pack(anchor="w", padx=10, pady=(8, 2))
                    tk.Label(chunk_frame, text=chunk_text,
                            font=("Arial", 12), fg="#2c3e50", bg="white", wraplength=600).pack(anchor="w", padx=10, pady=(2, 5))

                    meaning_frame = tk.Frame(chunk_frame, bg="#ecf0f1")
                    meaning_frame.pack(fill="x", padx=10, pady=(0, 8))
                    tk.Label(meaning_frame, text=f"Anlamı: {chunk_meaning}",
                            font=("Arial", 11), fg="#27ae60", bg="#ecf0f1", wraplength=580).pack(anchor="w", padx=10, pady=5)
            else:
                msg = ("Bu cümle için chunk analizi bulunamadı.\n\n"
                       "kelimeler.toml dosyasında [chunk] bölümü olmayabilir.")
                tk.Label(chunk_tab, text=msg, font=("Arial", 11),
                         fg="#7f8c8d", justify="center").pack(expand=True)
            
            # --- Türkçe Çeviri sekmesi ---
            trans_tab = ttk.Frame(notebook, padding=8)
            notebook.add(trans_tab, text="🇹🇷 Türkçe Çeviri")
            
            if turkish_sentence:
                tk.Label(trans_tab, text="Türkçe Cümle Çevirisi:",
                         font=("Arial", 11, "bold"), fg="#2c3e50").pack(anchor="w", pady=(0, 5))
                trans_text = scrolledtext.ScrolledText(trans_tab, font=("Arial", 12), 
                                                        wrap="word", height=4, bg="#eafaf1")
                trans_text.insert("1.0", turkish_sentence)
                trans_text.config(state="disabled")
                trans_text.pack(fill="x", pady=(0, 10))
            else:
                tk.Label(trans_tab, text="Türkçe çeviri bulunamadı.",
                         font=("Arial", 11), fg="#7f8c8d").pack(expand=True)
            
            tk.Label(info_win, text="✅ kelimeler.toml'den yüklendi", 
                     font=("Arial", 9), fg="#27ae60", bg="#f0f4f8").pack(pady=(0, 5))

        threading.Thread(target=_io_worker, daemon=True).start()
        
        tk.Button(info_win, text="Kapat", command=info_win.destroy,
                  font=("Arial", 10), bg="#e74c3c", fg="white").pack(pady=5)

    def show_pronunciation_details(self, word, context="") -> None:
        """Telaffuz detaylarını göster - tüm araçları içerir"""
        pron_details = self.data_loader.get_pronunciation_with_details(word, context)
        details_window = tk.Toplevel(self.window)
        details_window.title(f"Telaffuz Detayları: {word}")
        details_window.geometry("600x550")
        details_window.configure(bg="#f8f9fa")
        
        # Scrollable frame
        canvas = tk.Canvas(details_window, bg="#f8f9fa")
        scrollbar = tk.Scrollbar(details_window, orient="vertical", command=canvas.yview)
        scrollable_frame = tk.Frame(canvas, bg="#f8f9fa", padx=20, pady=20)
        
        scrollable_frame.bind(
            "<Configure>",
            lambda e: canvas.configure(scrollregion=canvas.bbox("all"))
        )
        canvas.create_window((0, 0), window=scrollable_frame, anchor="nw")
        canvas.configure(yscrollcommand=scrollbar.set)
        
        canvas.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")
        
        # Başlık
        tk.Label(scrollable_frame, text=f"🔊 {word.upper()} - Telaffuz Analizi", 
                font=("Arial", 14, "bold"), bg="#f8f9fa", fg="#2c3e50").pack(pady=(0, 15))
        
        # === Temel Telaffuz ===
        basic_frame = tk.LabelFrame(scrollable_frame, text="📌 Temel Telaffuz", 
                                   font=("Arial", 11, "bold"), bg="#f8f9fa", fg="#3498db", padx=10, pady=10)
        basic_frame.pack(fill="x", pady=5)
        
        # IPA (context-aware gösterimi)
        ipa_frame = tk.Frame(basic_frame, bg="#f8f9fa")
        ipa_frame.pack(fill="x", pady=3)
        ipa_label = "IPA (Context-aware):" if pron_details['context'] else "IPA:"
        tk.Label(ipa_frame, text=ipa_label, font=("Arial", 10, "bold"), bg="#f8f9fa", width=18, anchor="w").pack(side=tk.LEFT)
        tk.Label(ipa_frame, text=pron_details['ipa'], font=("Arial", 10), bg="#f8f9fa", fg="#e74c3c").pack(side=tk.LEFT)
        if pron_details['context']:
            tk.Label(ipa_frame, text=f"[{pron_details['pos']}]", font=("Arial", 9, "italic"), bg="#f8f9fa", fg="#7f8c8d").pack(side=tk.LEFT, padx=5)
        
        # Türkçe yaklaşık
        turkish_frame = tk.Frame(basic_frame, bg="#f8f9fa")
        turkish_frame.pack(fill="x", pady=3)
        tk.Label(turkish_frame, text="Türkçe Yaklaşık:", font=("Arial", 10, "bold"), bg="#f8f9fa", width=15, anchor="w").pack(side=tk.LEFT)
        tk.Label(turkish_frame, text=pron_details['turkish_approx'], font=("Arial", 10), bg="#f8f9fa", fg="#27ae60").pack(side=tk.LEFT)
        
        # Kural tabanlı
        rule_frame = tk.Frame(basic_frame, bg="#f8f9fa")
        rule_frame.pack(fill="x", pady=3)
        tk.Label(rule_frame, text="Kural Tabanlı:", font=("Arial", 10, "bold"), bg="#f8f9fa", width=15, anchor="w").pack(side=tk.LEFT)
        tk.Label(rule_frame, text=pron_details['rule_based'], font=("Arial", 10), bg="#f8f9fa", fg="#9b59b6").pack(side=tk.LEFT)
        
        # Ses durumu
        audio_frame = tk.Frame(basic_frame, bg="#f8f9fa")
        audio_frame.pack(fill="x", pady=3)
        tk.Label(audio_frame, text="Ses Kaydı:", font=("Arial", 10, "bold"), bg="#f8f9fa", width=15, anchor="w").pack(side=tk.LEFT)
        audio_status = "✅ Mevcut" if pron_details['audio_available'] else "❌ Mevcut Değil"
        audio_color = "#27ae60" if pron_details['audio_available'] else "#e74c3c"
        tk.Label(audio_frame, text=audio_status, font=("Arial", 10), bg="#f8f9fa", fg=audio_color).pack(side=tk.LEFT)
        
        # === Dil Analizi (spaCy) ===
        spacy_frame = tk.LabelFrame(scrollable_frame, text="🧠 Dil Analizi (spaCy)", 
                                   font=("Arial", 11, "bold"), bg="#f8f9fa", fg="#e67e22", padx=10, pady=10)
        spacy_frame.pack(fill="x", pady=5)
        
        # POS (Türkçe map)
        pos_map = {
            'VERB': 'Fiil',
            'NOUN': 'İsim',
            'ADJ': 'Sıfat',
            'ADV': 'Zarf',
            'PROPN': 'Özel İsim',
            'DET': 'Belirteç',
            'PRON': 'Zamir',
            'ADP': 'Edat',
            'CONJ': 'Bağlaç',
            'NUM': 'Sayı',
            'AUX': 'Yardımcı Fiil',
            'PART': 'Parçacık',
            'INTJ': 'Ünlem',
            'X': 'Diğer',
            'UNKNOWN': 'Bilinmiyor'
        }
        pos_display = pos_map.get(pron_details['pos'], pron_details['pos'])
        pos_frame = tk.Frame(spacy_frame, bg="#f8f9fa")
        pos_frame.pack(fill="x", pady=3)
        tk.Label(pos_frame, text="Sözcük Türü:", font=("Arial", 10, "bold"), bg="#f8f9fa", width=15, anchor="w").pack(side=tk.LEFT)
        tk.Label(pos_frame, text=pos_display, font=("Arial", 10), bg="#f8f9fa", fg="#e67e22").pack(side=tk.LEFT)
        
        # Context (tüm cümle)
        if pron_details['context']:
            ctx_frame = tk.Frame(spacy_frame, bg="#f8f9fa")
            ctx_frame.pack(fill="x", pady=3)
            tk.Label(ctx_frame, text="Bağlam:", font=("Arial", 10, "bold"), bg="#f8f9fa", width=15, anchor="w").pack(side=tk.LEFT)
            # Bağlamı tüm cümle olarak göster (satır kaydırma ile)
            ctx_text_widget = tk.Text(ctx_frame, height=3, width=50, font=("Arial", 9), bg="#f8f9fa", fg="#7f8c8d", 
                                      wrap="word", relief="flat", bd=0, highlightthickness=0)
            ctx_text_widget.insert("1.0", pron_details['context'])
            ctx_text_widget.config(state="disabled")
            ctx_text_widget.pack(side=tk.LEFT, fill="x", expand=True)
        
        # === Zorluk Analizi (wordfreq) ===
        diff_frame = tk.LabelFrame(scrollable_frame, text="📊 Zorluk Analizi (wordfreq)", 
                                   font=("Arial", 11, "bold"), bg="#f8f9fa", fg="#9b59b6", padx=10, pady=10)
        diff_frame.pack(fill="x", pady=5)
        
        # Zipf skoru
        zipf_frame = tk.Frame(diff_frame, bg="#f8f9fa")
        zipf_frame.pack(fill="x", pady=3)
        tk.Label(zipf_frame, text="Zipf Skoru:", font=("Arial", 10, "bold"), bg="#f8f9fa", width=15, anchor="w").pack(side=tk.LEFT)
        tk.Label(zipf_frame, text=str(pron_details['zipf_score']), font=("Arial", 10), bg="#f8f9fa", fg="#9b59b6").pack(side=tk.LEFT)
        
        # CEFR seviyesi
        cefr_frame = tk.Frame(diff_frame, bg="#f8f9fa")
        cefr_frame.pack(fill="x", pady=3)
        tk.Label(cefr_frame, text="CEFR Seviyesi:", font=("Arial", 10, "bold"), bg="#f8f9fa", width=15, anchor="w").pack(side=tk.LEFT)
        cefr_color = {"A1": "#27ae60", "A2": "#2ecc71", "B1": "#f39c12", "B2": "#e67e22", "C1": "#e74c3c", "C2": "#c0392b"}.get(pron_details['cefr_level'], "#7f8c8d")
        tk.Label(cefr_frame, text=pron_details['cefr_level'], font=("Arial", 10, "bold"), bg="#f8f9fa", fg=cefr_color).pack(side=tk.LEFT)
        
        # === AI Analizi ===
        ai_frame = tk.LabelFrame(scrollable_frame, text="🤖 AI Telaffuz Analizi", 
                                font=("Arial", 11, "bold"), bg="#f8f9fa", fg="#8e44ad", padx=10, pady=10)
        ai_frame.pack(fill="x", pady=5)
        
        # AI zorluk
        ai_diff_frame = tk.Frame(ai_frame, bg="#f8f9fa")
        ai_diff_frame.pack(fill="x", pady=3)
        tk.Label(ai_diff_frame, text="Zorluk (1-10):", font=("Arial", 10, "bold"), bg="#f8f9fa", width=15, anchor="w").pack(side=tk.LEFT)
        tk.Label(ai_diff_frame, text=str(pron_details['ai_difficulty']), font=("Arial", 10), bg="#f8f9fa", fg="#8e44ad").pack(side=tk.LEFT)
        
        # Kapat butonu
        tk.Button(scrollable_frame, text="Kapat", command=details_window.destroy,
                 font=("Arial", 11), bg="#e74c3c", fg="white", padx=20, pady=8).pack(pady=15)
    
    def get_pronunciation(self, word) -> str:
        """Kelimenin telaffuzunu getir"""
        try:
            return self.data_loader.get_phonetic_pronunciation(word)
        except Exception as e:
            logger.error(f"Telaffuz alınamadı: {e}")
            return self.data_loader.generate_approximate_pronunciation(word)
    
    def generate_multiple_choice_options(self, correct_answer) -> list:
        # HATA-O27: correct_answer normalize et (case-insensitive karşılaştırma için)
        correct_answer_lower = correct_answer.lower().strip() if correct_answer else ""

        # Tüm kelime havuzundan yanlış cevapları seç
        # HATA-18: Geliştirilmiş filtre - geçerli Türkçe çevirileri kontrol et
        other_entries = []
        for entry in self.all_entries:
            # Türkçe çeviri var mı ve boş mu?
            if not (hasattr(entry, 'turkish') and entry.turkish):
                continue
            turkish_stripped = entry.turkish.strip()
            if not turkish_stripped:
                continue

            # Doğru cevapla aynı mı?
            if turkish_stripped.lower() == correct_answer_lower:
                continue

            # İngilizce kelime mi? (english == turkish)
            if hasattr(entry, 'english') and entry.english:
                english_stripped = entry.english.strip()
                if english_stripped.lower() == turkish_stripped.lower():
                    continue

            # Sadece noktalama veya tek karakter mi?
            if len(turkish_stripped) == 1 and turkish_stripped in '.,;:!?\'"-_()[]{}':
                continue

            # Sadece rakam mı?
            if turkish_stripped.isdigit():
                continue

            other_entries.append(entry)
        if len(other_entries) >= 3:
            # HATA-O27: Case-insensitive unique - "o" ve "O" aynı sayılır
            seen = set()
            unique_turkish = []
            for e in other_entries:
                if hasattr(e, 'turkish') and e.turkish:
                    turkish_lower = e.turkish.lower().strip()
                    if turkish_lower not in seen:
                        seen.add(turkish_lower)
                        unique_turkish.append(e.turkish)  # Orijinal case'i koru
            if len(unique_turkish) >= 3:
                wrong_answers = random.sample(unique_turkish, 3)
            else:
                # Yeterli benzersiz anlam yoksa, varsayılan seçeneklere dön
                # FORM #5 DÜZELTMESİ: Doğru cevabı fallback listesinden çıkar
                wrong_options = ["kitap", "araba", "masa", "pencere", "kapı", "telefon", "bilgisayar", "kalem"]
                wrong_options = [w for w in wrong_options if w != correct_answer]
                wrong_answers = random.sample(wrong_options, 3)
        else:
            # FORM #5 DÜZELTMESİ: Doğru cevabı fallback listesinden çıkar
            wrong_options = ["kitap", "araba", "masa", "pencere", "kapı", "telefon", "bilgisayar", "kalem"]
            wrong_options = [w for w in wrong_options if w != correct_answer]
            wrong_answers = random.sample(wrong_options, 3)
        options = [correct_answer] + wrong_answers
        random.shuffle(options)
        return options
    
    def setup_multiple_choice(self, parent_frame, entry) -> None:
        mc_frame = tk.LabelFrame(parent_frame, text="Çoktan Seçmeli", font=("Arial", 12, "bold"))
        mc_frame.pack(pady=15, fill="x")
        options = self.generate_multiple_choice_options(entry.turkish if hasattr(entry, 'turkish') else "")
        self.choice_var = tk.StringVar()
        for i, option in enumerate(options):
            radio = tk.Radiobutton(mc_frame, text=f"{chr(65+i)}) {option}",
                                 variable=self.choice_var, value=option,
                                 font=("Arial", 11), bg="white")
            radio.pack(anchor='w', padx=20, pady=2)
        tk.Button(mc_frame, text="Kontrol Et", command=lambda: self.check_multiple_choice(entry),
                 font=("Arial", 11), bg="#27ae60", fg="white").pack(pady=5)
    
    def setup_guess_input(self, parent_frame, entry) -> None:
        guess_frame = tk.Frame(parent_frame)
        guess_frame.pack(pady=15)
        tk.Label(guess_frame, text="Tahmininiz:", font=("Arial", 12)).pack(side=tk.LEFT, padx=5)
        self.guess_entry = tk.Entry(guess_frame, width=30, font=("Arial", 12))
        self.guess_entry.pack(side=tk.LEFT, padx=5)
        self.guess_entry.bind('<Return>', lambda e: self.check_guess(entry))
        tk.Button(guess_frame, text="Tahmin Et", command=lambda: self.check_guess(entry),
                 font=("Arial", 11), bg="#4CAF50", fg="white").pack(side=tk.LEFT, padx=5)
        self.result_label = tk.Label(parent_frame, text="", font=("Arial", 12), wraplength=700)
        self.result_label.pack(anchor='w', pady=5)
    
    def setup_navigation_buttons(self, parent_frame, entry) -> None:
        nav_frame = tk.Frame(parent_frame)
        nav_frame.pack(pady=15, fill="x")

        # Scrollable container for buttons - SCROLL KALDIRILDI
        button_container = tk.Frame(nav_frame, bg="#f8f9fa")
        button_container.pack()

        prev_button = tk.Button(button_container, text="← Önceki Kart", command=self.previous_card,
                               font=("Arial", 12), bg="#ff9500", fg="white", padx=20, pady=5)
        if self.current_index == 0:
            prev_button.config(state="disabled", bg="#cccccc")
        prev_button.pack(side=tk.LEFT, padx=10)
        next_button = tk.Button(button_container, text="Sonraki Kart →", command=self.next_card,
                               font=("Arial", 12), bg="#2196F3", fg="white", padx=20, pady=5)
        next_button.pack(side=tk.LEFT, padx=10)
        tk.Button(button_container, text="❌ Bu Kelimeyi Filtrele",
                 command=lambda e=entry: self.filter_current_word(e.english if hasattr(e, 'english') else "", e.sentence if hasattr(e, 'sentence') else ""),
                 font=("Arial", 10), bg="#e74c3c", fg="white").pack(side=tk.LEFT, padx=5)
        tk.Button(button_container, text="🗑️ Cümleyi Sil",
                 command=lambda e=entry: self.delete_current_sentence(e.sentence if hasattr(e, 'sentence') else ""),
                 font=("Arial", 10), bg="#c0392b", fg="white").pack(side=tk.LEFT, padx=5)
        tk.Button(button_container, text="Çıkış", command=self.close_flashcard,
                 font=("Arial", 12), bg="#e74c3c", fg="white", padx=20, pady=5).pack(side=tk.LEFT, padx=10)
    
    def setup_timer(self, timer_label, entry):
        def update_timer():
            if self.time_left > 0:
                self.time_left -= 1
                try:
                    timer_label.config(text=f"Kalan Süre: {self.time_left}s")
                except tk.TclError:
                    return
                self.timer_id = self.window.after(1000, update_timer)
            else:
                try:
                    if hasattr(self, 'result_label') and self.result_label.winfo_exists():
                        self.result_label.config(text=f"Süre Doldu! Doğrusu: {entry.turkish if hasattr(entry, 'turkish') else ''}", fg="red", font=("Arial", 12))
                except tk.TclError:
                    pass
                if hasattr(self, 'learning_stats'):
                    self.learning_stats.update_word_progress(entry.english if hasattr(entry, 'english') else "", False)
                self._auto_next_id = self.window.after(3000, self._safe_auto_next)
        self.timer_id = self.window.after(1000, update_timer)
    
    def show_answer(self) -> None:
        # Hazırlanmış metni göster — frame zaten doğru konumda
        if hasattr(self, '_pending_answer') and hasattr(self, 'answer_var'):
            self.answer_var.set(self._pending_answer)
    
    def check_multiple_choice(self, entry) -> bool:
        if self.time_left <= 0:
            return
        selected = self.choice_var.get()
        if not selected:
            messagebox.showwarning("Uyarı", "Lütfen bir seçenek seçin!")
            return
        # HATA-O27: Case-insensitive karşılaştırma ("O" == "o")
        turkish_answer = entry.turkish if hasattr(entry, 'turkish') else ""
        selected_norm = ' '.join(selected.strip().lower().split())
        turkish_norm = ' '.join(turkish_answer.strip().lower().split())
        is_correct = selected_norm == turkish_norm
        # ✅ İstatistik güncelleme
        if hasattr(self, 'learning_stats'):
            self.learning_stats.update_word_progress(entry.english if hasattr(entry, 'english') else "", is_correct)
        if is_correct:
            self.result_label.config(text="Doğru! 🎉", fg="green", font=("Arial", 14, "bold"))
            self.correct_count += 1
        else:
            self.result_label.config(text=f"Yanlış! Doğrusu: {entry.turkish if hasattr(entry, 'turkish') else ''}", fg="red", font=("Arial", 12))
        self.stop_timer()
        if self.current_index < len(self.card_history):
            self.card_history[self.current_index]['answered'] = True
    
    def check_guess(self, entry):
        if self.time_left <= 0:
            return
        user_guess = ' '.join(self.guess_entry.get().strip().lower().split())
        turkish = getattr(entry, 'turkish', None) or ""
        correct_answer = ' '.join(turkish.strip().lower().split())
        is_correct = user_guess == correct_answer and correct_answer != ""
        # ✅ İstatistik güncelleme
        if hasattr(self, 'learning_stats'):
            self.learning_stats.update_word_progress(entry.english if hasattr(entry, 'english') else "", is_correct)
        if is_correct:
            self.result_label.config(text="Doğru! 🎉", fg="green", font=("Arial", 14, "bold"))
            self.correct_count += 1
        else:
            self.result_label.config(text=f"Yanlış! Doğrusu: {entry.turkish if hasattr(entry, 'turkish') else ''}", fg="red", font=("Arial", 12))
        self.guess_entry.delete(0, tk.END)
        self.stop_timer()
        if self.current_index < len(self.card_history):
            self.card_history[self.current_index]['answered'] = True
    
    def show_final_results(self):
        if not self.entries:
            messagebox.showinfo("Bilgi", "Seçilen zorluk seviyesinde uygun kelime bulunamadı.")
            try:
                master = self.window.master
                self.window.destroy()
                master.deiconify()
            except (AttributeError, tk.TclError):
                self.window.destroy()
            return
            
        result_text = f"Tüm kartları tamamladınız!\n"
        result_text += f"Toplam doğru: {self.correct_count} / {len(self.entries)}\n"
        result_text += f"Başarı oranı: {(self.correct_count/len(self.entries)*100):.1f}%\n"
        # ✅ YENİ: İstatistik özeti
        if hasattr(self, 'learning_stats'):
            weak_words = self.learning_stats.get_weak_words()
            if weak_words:
                result_text += f"\n📈 Zorlandığınız kelimeler ({len(weak_words)}):\n"
                result_text += ", ".join(weak_words[:8])
                if len(weak_words) > 8:
                    result_text += f" ... ve {len(weak_words) - 8} kelime daha"
        messagebox.showinfo("Sonuç", result_text)
        
        # BACKUP-1: Oturum sonunda otomatik yedekleme
        try:
            master = self.window.master
            if hasattr(master, 'auto_backup'):
                master.auto_backup()
                logger.info("✅ Oturum sonu yedeklemesi tamamlandı")
        except Exception as e:
            logger.warning(f"⚠️ Oturum sonu yedekleme hatası: {e}")
        
        try:
            master = self.window.master
            self.window.destroy()
            master.deiconify()
        except (AttributeError, tk.TclError):
            pass  # Pencere zaten kapalı olabilir
    
    def stop_timer(self):
        if self.timer_id:
            try:
                self.window.after_cancel(self.timer_id)
            except tk.TclError:
                pass
            self.timer_id = None
        if self._auto_next_id:
            try:
                self.window.after_cancel(self._auto_next_id)
            except tk.TclError:
                pass
            self._auto_next_id = None

    def _safe_auto_next(self):
        self._auto_next_id = None
        self.next_card()
    
    def next_card(self):
        self.stop_timer()
        if self.current_index < len(self.entries) - 1:
            self.current_index += 1
            self.show_card()
        else:
            self.show_final_results()
    
    def previous_card(self):
        self.stop_timer()
        if self.current_index > 0:
            self.current_index -= 1
            self.show_card()
    
    def close_flashcard(self):
        try:
            # parent window olarak self.window vererek messagebox'ı öne getir
            result = messagebox.askyesno("Çıkış",
                                       f"Çalışmayı bitirmek istediğinizden emin misiniz?\nMevcut skorunuz: {self.correct_count}/{self.current_index + 1}",
                                       parent=self.window)
        except tk.TclError:
            # Pencere zaten kapatılmış, direkt çık
            result = True

        if result:
            self.stop_timer()
            try:
                master = self.window.master
                self.window.destroy()
                master.deiconify()
            except (AttributeError, tk.TclError):
                pass  # Pencere zaten kapalı olabilir
    
    def make_highlight(self, text_widget, word):
        def highlight(event):
            text_widget.config(state='normal')
            text_widget.tag_remove('highlight', '1.0', 'end')
            text_widget.tag_remove('highlight2', '1.0', 'end')
            start = '1.0'
            position = 0
            while True:
                pos = text_widget.search(rf'\m{re.escape(word)}\M', start, 'end', nocase=True, regexp=True)
                if not pos:
                    break
                end = f"{pos}+{len(word)}c"
                position += 1
                # İlk geçiş için kırmızı, ikinci geçiş için mavi renk
                if position == 1:
                    text_widget.tag_add('highlight', pos, end)
                else:
                    text_widget.tag_add('highlight2', pos, end)
                start = end
            text_widget.tag_config('highlight', foreground='red', font=("Arial", 13, "bold"), background='yellow')
            text_widget.tag_config('highlight2', foreground='blue', font=("Arial", 13, "bold"), background='lightblue')
            text_widget.config(state='disabled')
        return highlight
    
    def filter_current_word(self, word, sentence):
        if not hasattr(self, 'data_loader') or not self.data_loader:
            messagebox.showwarning("Uyarı", "Filtreleme sistemi şu anda kullanılamıyor.")
            return
        self.stop_timer()
        decision = self.data_loader.ask_user_during_study(word, sentence)
        # HATA 23 DÜZELTMESİ: True=filtrele (Evet), False=dahil et (Hayır)
        if decision:  # Kullanıcı "Evet" dediğinde filtrele (çıkar)
            # ask_user_during_study() içinde zaten TOML'a kaydediliyor
            messagebox.showinfo("✅ Filtrelendi", f"'{word}' kelimesi bir sonraki oturumlarda otomatik olarak filtrelenecek.")
            word_lower = word.lower().strip()
            self.entries = [e for e in self.entries if (hasattr(e, 'english') and e.english.lower().strip() != word_lower)]
            if hasattr(self, 'all_entries'):
                self.all_entries = [e for e in self.all_entries if (hasattr(e, 'english') and e.english.lower().strip() != word_lower)]
            if len(self.entries) == 0:
                messagebox.showinfo("Bitti", "Tüm kelimeler filtrelenerek çıkarıldı!")
                self.close_flashcard()
                return
            if self.current_index >= len(self.entries):
                self.current_index = len(self.entries) - 1
            self.show_card()

    def delete_current_sentence(self, sentence):
        """Cümleyi ve analizini TOML'dan siler"""
        if not sentence:
            messagebox.showwarning("Uyarı", "Cümle bilgisi bulunamadı!")
            return

        if not hasattr(self, 'data_loader') or not self.data_loader:
            messagebox.showwarning("Uyarı", "Veri yükleyici şu anda kullanılamıyor.")
            return

        # Onay dialog'u
        confirm = messagebox.askyesno(
            "Cümleyi Sil",
            f"Bu cümleyi ve analizini kalıcı olarak silmek istediğinizden emin misiniz?\n\nCümle: \"{sentence[:100]}...\"\n\nBu işlem geri alınamaz.",
            parent=self.window
        )

        if not confirm:
            return

                # Silme işlemi (eski MD5 anahtarlı kayıtlar için yedek anahtar da denenir)
        self.stop_timer()
        success = self.data_loader.delete_sentence_analysis(_sentence_key(sentence))
        if not success:
            legacy_key = "s_" + hashlib.md5(
                sentence.strip().encode("utf-8")
            ).hexdigest()[:12]
            success = self.data_loader.delete_sentence_analysis(legacy_key)

        if success:
            messagebox.showinfo("✅ Silindi", "Cümle analizi başarıyla silindi.")

            # Bu cümleye ait kelimeleri entries'den kaldır
            sentence_lower = sentence.lower().strip()
            original_count = len(self.entries)
            self.entries = [e for e in self.entries if (hasattr(e, 'sentence') and e.sentence.lower().strip() != sentence_lower)]
            if hasattr(self, 'all_entries'):
                self.all_entries = [e for e in self.all_entries if (hasattr(e, 'sentence') and e.sentence.lower().strip() != sentence_lower)]

            removed_count = original_count - len(self.entries)
            if removed_count > 0:
                messagebox.showinfo("Bilgi", f"{removed_count} kelime çalışma listesinden kaldırıldı.")

            # Boş kontrol
            if len(self.entries) == 0:
                messagebox.showinfo("Bitti", "Tüm kelimeler silindi!")
                self.close_flashcard()
                return

            # Index güncelle
            if self.current_index >= len(self.entries):
                self.current_index = len(self.entries) - 1

            self.show_card()
        else:
            messagebox.showerror("Hata", "Cümle analizi silinemedi. Log dosyasını kontrol edin.")

    def show_core_meaning(self, word):
        """✅ GÜNCELLENDİ: Model bilgisi de gösteriliyor"""
        # HATA 36 DÜZELTMESİ: ai_assistant None kontrolü
        if not self.explanation_viewer or not self.explanation_viewer.ai_assistant:
            messagebox.showwarning("Uyarı", "AI aktif değil. Önce API key ayarlayın.")
            return

        # Çevrimdışı: AI kapalıysa kayıtlı Zaman Gezgini analizini göster
        if not self.explanation_viewer.ai_assistant.has_available_provider():
            get_cached = getattr(self.explanation_viewer, "get_cached_core_meaning", None)
            cached = get_cached(word) if get_cached else None
            if cached:
                messagebox.showinfo(
                    f"Zaman Gezgini (çevrimdışı): {word}",
                    f"📦 Kayıtlı analiz gösteriliyor (çevrimdışı).\n\n{cached}",
                )
            else:
                messagebox.showwarning(
                    "Uyarı",
                    "AI kapalı (çevrimdışı) ve bu kelime için kayıtlı Zaman Gezgini analizi yok. "
                    "Yeni analiz için API key ayarlayın.",
                )
            return
            
        loading = tk.Toplevel(self.window)
        loading.title("AI Düşünüyor...")
        loading.geometry("350x120")
        loading.configure(bg="#f8f9fa")
        tk.Label(loading, text="Zaman Gezgini cevap bekliyor...", font=("Arial", 11), bg="#f8f9fa").pack(expand=True, pady=20)
        loading.update()

        def _show_result(core_meaning: str):
            try:
                if loading.winfo_exists():
                    loading.destroy()
            except tk.TclError:
                pass
            self.explanation_viewer.save_ai_content_auto(word, core_meaning, "core_meaning")
            popup = tk.Toplevel(self.window)
            popup.title(f"AI: {word.capitalize()}'in Temel Anlamı")
            popup.geometry("600x500")
            popup.configure(bg="#f8f9fa")
            
            # ✅ GELİŞTİRİLDİ: Model bilgisi de gösteriliyor
            provider_name = self.explanation_viewer.ai_assistant.client_preference.upper()
            if provider_name == "OLLAMA":
                model_name = self.explanation_viewer.ai_assistant.ollama_model
            elif provider_name == "COHERE":
                model_name = self.explanation_viewer.ai_assistant.cohere_model
            else:
                model_name = "Bilinmeyen"
            
            tk.Label(popup, text=f"🛸 ZAMAN GEZGİNİ'NDEN ({provider_name} - {model_name}): '{word.upper()}'",
                    font=("Arial", 12, "bold"), bg="#f8f9fa", fg="#e74c3c").pack(pady=10)
            
            text_widget = scrolledtext.ScrolledText(popup, font=("Arial", 11), wrap="word", padx=15, pady=15)
            text_widget.pack(fill="both", expand=True, padx=10, pady=10)
            text_widget.insert("1.0", core_meaning)
            text_widget.config(state="disabled")
            
            tk.Button(popup, text="Kapat", command=popup.destroy,
                     font=("Arial", 11), bg="#e74c3c", fg="white", padx=20, pady=5).pack(pady=10)
            
            popup.update_idletasks()
            x = (popup.winfo_screenwidth() // 2) - (popup.winfo_width() // 2)
            y = (popup.winfo_screenheight() // 2) - (popup.winfo_height() // 2)
            popup.geometry(f"+{x}+{y}")

        def fetch_and_display():
            try:
                core_meaning = self.explanation_viewer.ai_assistant.get_core_meaning(word)
            except Exception as e:
                core_meaning = f"AI'dan yanıt alınamadı: {str(e)}"
            self.window.after(0, lambda cm=core_meaning: _show_result(cm))
        threading.Thread(target=fetch_and_display, daemon=True).start()

    def show_ai_content_popup(self, word, sentence):
        # Önce loading popup aç
        loading = tk.Toplevel(self.window)
        loading.title("AI Yükleniyor...")
        loading.geometry("300x80")
        loading.configure(bg="#f8f9fa")
        tk.Label(loading, text="AI içeriği yükleniyor...",
                 font=("Arial", 11), bg="#f8f9fa").pack(expand=True, pady=20)
        loading.update()

        def _load_in_background():
            content = self.load_ai_enrichment(word, sentence)
            # UI güncellemesi ana thread'e
            self.window.after(0, lambda c=content: _show_popup(c))

        def _show_popup(content):
            # Loading penceresini kapat
            try:
                if loading.winfo_exists():
                    loading.destroy()
            except tk.TclError:
                pass

            # İçeriği otomatik kaydet
            if content:
                content_text = ""
                if content.get("visual_hint"):
                    content_text += f"Görsel İpucu: {content['visual_hint']}\n"
                if content.get("explanation"):
                    content_text += f"Açıklama:\n{content['explanation']}\n"
                if content.get("synonyms"):
                    content_text += f"Eş/Zıt Anlamlılar:\n{content['synonyms']}\n"
                if content.get("examples"):
                    content_text += "Örnek Cümleler:\n"
                    for ex in content["examples"]:
                        content_text += f"- {ex}\n"
                self.explanation_viewer.save_ai_content_auto(word, content_text, "explanation")

            # Popup oluştur
            popup = tk.Toplevel(self.window)
            popup.title(f"AI: {word.capitalize()}")
            popup.geometry("600x500")
            popup.configure(bg="#f8f9fa")
            popup.rowconfigure(0, weight=1)  # Text satırı genişlesin
            popup.rowconfigure(1, weight=0)  # Buton satırı sabit
            popup.columnconfigure(0, weight=1)
            
            # Text frame (satır 0 - üstte, tüm boşluğu kaplar)
            text_frame = tk.Frame(popup, bg="#f8f9fa")
            text_frame.grid(row=0, column=0, sticky="nsew", padx=10, pady=(10, 5))
            text_frame.columnconfigure(0, weight=1)  # Text sütunu genişlesin
            text_frame.columnconfigure(1, weight=0)  # Scrollbar sütunu sabit
            text_frame.rowconfigure(0, weight=1)
            
            # Text widget solda (genişleyen alan)
            text_widget = tk.Text(text_frame, font=("Arial", 11), wrap="word",
                                padx=10, pady=10, yscrollcommand=lambda f, l: None)
            text_widget.grid(row=0, column=0, sticky="nsew")
            
            # Scrollbar sağda (sabit genişlik)
            scrollbar = tk.Scrollbar(text_frame, command=text_widget.yview)
            scrollbar.grid(row=0, column=1, sticky="ns")
            
            # Scrollbar bağlantısını ayarla
            text_widget.config(yscrollcommand=scrollbar.set)
            
            # Buton frame (satır 1 - altta, sabit yükseklik)
            button_frame = tk.Frame(popup, bg="#f8f9fa")
            button_frame.grid(row=1, column=0, sticky="ew", padx=10, pady=(0, 10))
            close_btn = tk.Button(button_frame, text="Kapat", command=popup.destroy,
                                font=("Arial", 11), bg="#e74c3c", fg="white", padx=20, pady=5)
            close_btn.pack()
            
            if content:
                output = ""
                if content.get("visual_hint"):
                    output += f"🎨 Görsel İpucu: {content['visual_hint']}\n"
                if content.get("explanation"):
                    explanation = content["explanation"]
                    output += f"💡 Açıklama:\n{explanation}\n"
                if content.get("synonyms"):
                    output += f"🔗 Eş/Zıt Anlamlılar:\n{content['synonyms']}\n"
                if content.get("examples"):
                    output += "🔤 Örnek Cümleler:\n"
                    for ex in content["examples"]:
                        output += f"  • {ex}\n"
                    output += "\n"
                text_widget.insert("1.0", output.strip())
            else:
                text_widget.insert("1.0", "AI içeriği alınamadı.")
            # Scroll region güncelle
            text_widget.update_idletasks()
            # Text widget disabled yapma (scroll çalışması için)

        threading.Thread(target=_load_in_background, daemon=True).start()

    def load_ai_enrichment(self, word, sentence):
        viewer = self.explanation_viewer
        if not viewer or not viewer.ai_assistant:
            return {}
        word_lower = word.lower().strip()
        if not viewer.ai_assistant.has_available_provider():
            # Çevrimdışı: önbellekte kayıtlı açıklama varsa onu göster
            get_cached = getattr(viewer, "get_cached_explanation", None)
            cached = get_cached(word_lower) if get_cached else None
            if isinstance(cached, dict) and cached.get("explanation"):
                return {
                    "explanation": cached.get("explanation", ""),
                    "synonyms": cached.get("synonyms", ""),
                    "examples": cached.get("examples", []),
                    "visual_hint": cached.get("visual_hint", ""),
                }
            return {}
        try:
            explanation = viewer.ai_assistant.explain_word_usage(word, sentence)
            synonyms = viewer.ai_assistant.get_synonyms_antonyms(word)
            examples = viewer.ai_assistant.generate_example_sentences(word, count=2)
            visual_hint = self.generate_visual_hint_from_ai(word, sentence)
            save_to_cache = getattr(viewer, "_save_word_to_cache", None)
            if save_to_cache:
                save_to_cache(word_lower, {
                    "explanation": explanation or "",
                    "synonyms": synonyms if isinstance(synonyms, str) else "\n".join(synonyms or []),
                    "examples": list(examples or []),
                    "visual_hint": visual_hint or "",
                })
            return {
                "explanation": explanation,
                "synonyms": synonyms,
                "examples": examples,
                "visual_hint": visual_hint
            }
        except Exception as e:
            logger.error(f"AI zenginleştirme hatası: {e}", exc_info=True)
            return {}

    def generate_visual_hint_from_ai(self, word, sentence) -> str:
        """✅ GÜNCELLENDİ v99: prompts_v99 modülü kullanılıyor - optimize edilmiş görsel ipucu"""
        if (not self.explanation_viewer or not self.explanation_viewer.ai_assistant
                or not self.explanation_viewer.ai_assistant.has_available_provider()):
            return ""
        prompt = build_visual_hint_prompt(word, sentence or "")
        response = self.explanation_viewer.ai_assistant.make_request(prompt, max_tokens=200, system=SYSTEM_PROMPT)
        return response or "Görsel ipucu üretilemedi."

# Modül düzeyi sabit — her [[]] başlığı altında tek anahtar grubu
_DEMO_TOML = """\
[demo_sentence]
original_sentence = "The quick brown fox jumps over the lazy dog."
type = "sentence_analysis"
translation = "Hızlı kahverengi tilki tembel köpeğin üzerinden atlar."
grammar_structure = "Subject + Verb + Object"
grammar_tense = "Simple Present"
grammar_voice = "Active"

[[demo_sentence.words]]
word = "quick"
meaning = "hızlı"
element = "sıfat"

[[demo_sentence.words]]
word = "brown"
meaning = "kahverengi"
element = "sıfat"

[[demo_sentence.words]]
word = "fox"
meaning = "tilki"
element = "özne"

[[demo_sentence.words]]
word = "jumps"
meaning = "zıplar"
element = "yüklem"

[[demo_sentence.words]]
word = "over"
meaning = "üzerinden"
element = "edat"

[[demo_sentence.words]]
word = "lazy"
meaning = "tembel"
element = "sıfat"

[[demo_sentence.words]]
word = "dog"
meaning = "köpek"
element = "nesne"

[[demo_sentence.chunk]]
text = "The quick brown fox"
meaning = "Hızlı kahverengi tilki (özne grubu)"

[[demo_sentence.chunk]]
text = "jumps over"
meaning = "Üzerinden zıplar (eylem grubu)"

[[demo_sentence.chunk]]
text = "the lazy dog"
meaning = "Tembel köpek (nesne grubu)"
"""

class MainApp:
    def __init__(self):
        self.root = tk.Tk()

        # Tkinter callback istisnaları varsayılan olarak sadece stderr'e yazılır.
        # Bunları da app.log'a kaydet ki pencerede görünen hatalar log'da bulunabilsin.
        def _tk_callback_exception(exc_type, exc_value, exc_tb):
            logger.error(
                "Tkinter callback istisnası: %s",
                exc_value,
                exc_info=(exc_type, exc_value, exc_tb),
            )

        self.root.report_callback_exception = _tk_callback_exception

        self.root.title("Kelime Öğrenme Uygulaması")
        self.root.geometry("600x700")
        self.root.configure(bg="#e8f4fd")
        self.data_loader = WordDataLoader()
        self.entries = []
        self._offline_translator = None
        self._offline_translation_window = None
        self._offline_translator_lock = threading.Lock()
        self.explanation_viewer = WordExplanationViewer(self.root, data_loader=self.data_loader)
        self.explanation_viewer.set_ai_assistant(self.data_loader.ai_assistant)
        self.last_file_path = self.load_last_file_path()
        # ✅ YENİ: Öğrenme İstatistikleri
        # STATS-FIX: Dosya bazlı istatistik takibi - son dosya varsa kullan
        self.learning_stats = LearningStats(current_toml_file=None)  # Başlangıçta None, set_current_toml_file ile ayarla
        self.root.learning_stats = self.learning_stats  # Assign to root for cross-session access
        self.backup_manager = BackupManager()
        # STATS-FIX: Başlangıçta doğru istatistik dosyasını yükle
        if self.last_file_path:
            self.learning_stats.set_current_toml_file(self.last_file_path)
        self.create_main_interface()
        self.setup_keyboard_shortcuts()  # ✅ YENİ: Kısayol tuşları
        self.setup_auto_backup()  # ✅ YENİ: Otomatik yedekleme

    def _is_valid_kelime_toml_format(self, file_path: str) -> bool:
        """
        Dosya kelimeler.toml formatında mı kontrol et.

        kelimeler.toml formatı:
        - [s_...] section başlığı
        - original_sentence alanı
        - [meta] section opsiyonel (ilk section olabilir)
        """
        try:
            # WordDataLoader'ın _load_toml_safe metodunu kullan
            data = self.data_loader._load_toml_safe(file_path)
            if data is None:
                return False

            # Boş dosya geçersiz
            if not data:
                return False

            # İlk section başlığını kontrol et
            first_key = list(data.keys())[0]

            # Eğer ilk section [meta] ise, ikinci section'ı kontrol et
            if first_key == 'meta':
                if len(data) < 2:
                    return False
                # İkinci section'ı al
                second_key = list(data.keys())[1]
                check_key = second_key
            else:
                check_key = first_key

            # kelimeler.toml formatı: [s_...] ile başlar
            if check_key.startswith('s_'):
                # original_sentence alanı var mı kontrol et
                if 'original_sentence' in data[check_key]:
                    return True
            elif check_key.startswith('KELIME_'):
                # AI açıklama formatını reddet
                return False

            # Diğer formatları reddet
            return False

        except Exception as e:
            logger.warning(f"Dosya format kontrol hatası: {e}")
            return False

    def load_last_file_path(self):
        try:
            last_file_path = data_path("last_opened_file.txt")
            if os.path.exists(last_file_path):
                with open(last_file_path, 'r', encoding='utf-8') as f:
                    path = f.read().strip()
                    if os.path.isfile(path):
                        return path
        except Exception as e:
            logger.error(f"Son dosya yüklenemedi: {e}")
        return None

    def save_last_file_path(self, file_path):
        try:
            last_file_path = data_path("last_opened_file.txt")
            with open(last_file_path, 'w', encoding='utf-8') as f:
                f.write(file_path)
        except Exception as e:
            logger.error(f"Son dosya kaydedilemedi: {e}")

    def refresh_recent_files(self):
        """Son Dosyalar bölümünü yeniden çizer."""
        frame = getattr(self, "recent_files_frame", None)
        if frame is None or not frame.winfo_exists():
            return

        for child in frame.winfo_children():
            child.destroy()

        recent_files = self.data_loader.get_recent_files()
        if not recent_files:
            tk.Label(
                frame, text="Henüz son dosya yok",
                font=("Arial", 9, "italic"), bg="#e8f4fd", fg="#95a5a6"
            ).pack(pady=4)
            return

        for file_path in recent_files:
            row = tk.Frame(frame, bg="#e8f4fd")
            row.pack(pady=2, padx=10, fill="x")

            tk.Button(
                row, text=f"📄 {os.path.basename(file_path)}",
                command=lambda fp=file_path: self.load_specific_file(fp),
                font=("Arial", 9), bg="#bdc3c7", fg="black", anchor="w"
            ).pack(side=tk.LEFT, fill="x", expand=True)

            tk.Button(
                row, text="✕",
                command=lambda fp=file_path: self.remove_recent_file(fp),
                font=("Arial", 9, "bold"), bg="#e74c3c", fg="white",
                width=3, relief="flat", cursor="hand2"
            ).pack(side=tk.RIGHT, padx=(6, 0))

    def remove_recent_file(self, file_path):
        """Bir dosyayı Son Dosyalar listesinden kaldırır."""
        self.data_loader.remove_recent_file(file_path)

        # Kaldırılan dosya son açılan dosyaysa otomatik yüklemeyi de kapat
        if getattr(self, "last_file_path", None) == file_path:
            self.last_file_path = None
            try:
                last_path = data_path("last_opened_file.txt")
                if os.path.exists(last_path):
                    os.remove(last_path)
            except OSError as e:
                logger.warning(f"Son dosya kaydı silinemedi: {e}")

        self.refresh_recent_files()
        logger.info(f"📄 Son dosyalardan kaldırıldı: {file_path}")

    def save_current_session(self):
        """Mevcut oturumu kaydet"""
        try:
            session_file = data_path("last_session.toml")
            session_data = {
                'last_file': self.last_file_path or "",
                'entries_count': len(self.entries),
                'save_time': int(time.time()),
                'stats_summary': self.learning_stats.get_stats_summary(),
            }
            import tempfile
            fd, tmp_path = tempfile.mkstemp(dir=os.path.dirname(session_file), suffix='.tmp')
            try:
                import tomli_w
                with os.fdopen(fd, 'wb') as f:
                    tomli_w.dump(session_data, f)
                    f.flush()
                    os.fsync(f.fileno())
            except ImportError:
                with os.fdopen(fd, 'w', encoding='utf-8') as f:
                    for k, v in session_data.items():
                        f.write(f'{k} = {json.dumps(v, ensure_ascii=False)}\n')
            os.replace(tmp_path, session_file)
            messagebox.showinfo("Başarılı", "Oturum kaydedildi!")
        except Exception as e:
            messagebox.showerror("Hata", f"Oturum kaydedilemedi: {e}")

    def setup_keyboard_shortcuts(self):
        """Klavye kısayolları"""
        self.root.bind('<F1>', lambda e: self.load_file())
        self.root.bind('<F2>', lambda e: self.start_study() if self.entries else None)
        self.root.bind('<F3>', lambda e: self.open_sentence_analysis())
        self.root.bind('<F5>', lambda e: self.quick_review() if self.entries else None)
        self.root.bind('<Control-s>', lambda e: self.save_current_session())
        self.root.protocol("WM_DELETE_WINDOW", self.on_closing)

    def on_closing(self):
        """Uygulama kapanırken"""
        if hasattr(self, 'backup_timer') and self.backup_timer:
            try:
                self.root.after_cancel(self.backup_timer)
            except tk.TclError:
                pass
            self.backup_timer = None
        try:
            self.auto_backup(reschedule=False)
        except Exception as e:
            logger.error(f"Otomatik yedekleme hatası (shutdown): {e}")
        self.root.destroy()

    def setup_auto_backup(self):
        """Oturum bazlı yedekleme sistemi - zamanlayıcı kaldırıldı (BACKUP-1)"""
        self.backup_timer = None  # Zamanlayıcı artık kullanılmıyor
        # BACKUP-1: Zamanlayıcı tabanlı yedekleme kaldırıldı - sadece oturum sonu/manuel

    def start_auto_backup(self):
        """BACKUP-1: Zamanlayıcı tabanlı yedekleme devre dışı - sadece oturum sonunda yedekle"""
        # Artık otomatik zamanlayıcı yok - sadece manuel çağrılabilir
        pass

    def auto_backup(self, reschedule: bool = False):
        """Oturum sonu / manuel gerçek yedek: kelime ve istatistik dosyalarını zip'ler."""
        try:
            if not self.entries:
                return
            backup_file = self.backup_manager.create_backup(
                last_file=self.last_file_path,
                stats_summary=self.learning_stats.get_stats_summary(),
            )
            deleted = self.backup_manager.cleanup_old_backups(keep=10)
            if deleted:
                logger.info(f"Yedek temizliği: {deleted} eski yedek silindi, son 10 korundu")
            logger.info(f"Oturum yedeklemesi oluşturuldu: {backup_file}")
        except Exception as e:
            logger.error(f"Yedekleme hatası: {e}")

    def manual_backup(self):
        """Kullanıcının istediği anda gerçek yedek alır."""
        try:
            backup_file = self.backup_manager.create_backup(
                last_file=self.last_file_path,
                stats_summary=self.learning_stats.get_stats_summary(),
            )
            self.backup_manager.cleanup_old_backups(keep=10)
            messagebox.showinfo(
                "Yedek Alındı",
                f"Kelime ve istatistik dosyaları yedeklendi:\n{backup_file}",
            )
        except Exception as e:
            logger.error(f"Manuel yedek hatası: {e}")
            messagebox.showerror("Hata", f"Yedek oluşturulamadı: {e}")

    def show_restore_dialog(self):
        """Yedek listesini gösterir ve seçilen yedeği geri yükler."""
        backups = self.backup_manager.list_backups()
        if not backups:
            messagebox.showinfo(
                "Yedek Yok",
                "Henüz yedek bulunmuyor.\n\nÖnce 'Yedek Al' butonunu kullanın.",
            )
            return

        win = tk.Toplevel(self.root)
        win.title("Yedekten Geri Yükle")
        win.geometry("480x380")
        win.configure(bg="#f8f9fa")
        tk.Label(win, text="Geri Yüklenecek Yedeği Seçin",
                 font=("Arial", 13, "bold"), bg="#f8f9fa").pack(pady=12)
        tk.Label(
            win,
            text="Mevcut kelime ve istatistik dosyalarının üzerine yazılır.\nAPI anahtarları korunur.",
            font=("Arial", 9), bg="#f8f9fa", fg="#7f8c8d", justify="center",
        ).pack()
        listbox = tk.Listbox(win, font=("Arial", 10), height=10)
        for name in backups:
            listbox.insert(tk.END, name)
        listbox.pack(fill="both", expand=True, padx=20, pady=10)
        listbox.selection_set(0)

        def do_restore():
            sel = listbox.curselection()
            if not sel:
                messagebox.showwarning("Uyarı", "Bir yedek seçin.", parent=win)
                return
            name = backups[sel[0]]
            if name.endswith('.toml'):
                messagebox.showwarning(
                    "Uyarı",
                    "Eski özet yedeği (.toml) kelime verisi içermez.\nBu yedek geri yüklenemez.",
                    parent=win,
                )
                return
            if not messagebox.askyesno("Onay", f"'{name}' yedeği geri yüklensin mi?", parent=win):
                return
            try:
                result = self.backup_manager.restore_backup(name)
                self.learning_stats.stats = self.learning_stats.load_stats()
                word_file = result.get('word_file')
                win.destroy()
                msg = f"{result['files']} dosya geri yüklendi."
                if word_file and os.path.exists(word_file):
                    messagebox.showinfo(
                        "Başarılı",
                        msg + f"\nKelime dosyası açılıyor: {os.path.basename(word_file)}",
                    )
                    self.load_specific_file(word_file)
                else:
                    messagebox.showinfo(
                        "Başarılı",
                        msg + "\nKelime dosyanızı 'Son Dosya' ile açabilirsiniz.",
                    )
            except Exception as e:
                logger.error(f"Geri yükleme hatası: {e}")
                messagebox.showerror("Hata", f"Yedek geri yüklenemedi: {e}", parent=win)

        tk.Button(win, text="♻️ Bu Yedeği Geri Yükle", command=do_restore,
                 font=("Arial", 11), bg="#27ae60", fg="white", padx=15, pady=5).pack(pady=6)
        tk.Button(win, text="Kapat", command=win.destroy,
                 font=("Arial", 10), bg="#e74c3c", fg="white", padx=15, pady=4).pack(pady=5)

    def _cleanup_old_backups(self, backup_dir: str, keep: int = 10):
        """Eski yedekleri temizler (zip yedekleri ve eski toml özetleri)."""
        try:
            manager = BackupManager(user_dir=os.path.dirname(os.path.abspath(backup_dir)))
            deleted = manager.cleanup_old_backups(keep=keep)
            if deleted:
                logger.info(f"Yedek temizliği: {deleted} eski yedek silindi, son {keep} korundu")
        except Exception as e:
            logger.error(f"Yedek temizliği beklenmeyen hata: {type(e).__name__}: {e}")

    def create_main_interface(self):
        self.root.resizable(True, True)
        self.root.minsize(550, 650)
        container = tk.Frame(self.root, bg="#e8f4fd")
        container.pack(fill="both", expand=True)
        canvas = tk.Canvas(container, bg="#e8f4fd", highlightthickness=0)
        v_scroll = ttk.Scrollbar(container, orient="vertical", command=canvas.yview)
        canvas.configure(yscrollcommand=v_scroll.set)
        v_scroll.pack(side="right", fill="y")
        canvas.pack(side="left", fill="both", expand=True)
        scrollable_frame = tk.Frame(canvas, bg="#e8f4fd")
        canvas.create_window((0, 0), window=scrollable_frame, anchor="nw")
        def on_frame_configure(event):
            canvas.configure(scrollregion=canvas.bbox("all"))
        scrollable_frame.bind("<Configure>", on_frame_configure)
        def _on_mousewheel(event):
            if event.num == 5 or getattr(event, 'delta', 0) < 0:
                canvas.yview_scroll(1, "units")
            elif event.num == 4 or getattr(event, 'delta', 0) > 0:
                canvas.yview_scroll(-1, "units")
        # Scoped mousewheel binding
        _bind_scroll, _ = _make_scoped_scroll(canvas)
        _bind_scroll()
        title_label = tk.Label(scrollable_frame, text="Kelime Öğrenme Uygulaması",
                              font=("Arial", 18, "bold"), bg="#e8f4fd", fg="#2c3e50")
        title_label.pack(pady=20)
        subtitle_label = tk.Label(scrollable_frame, text="TOML dosyanızdan kelimelerle öğrenin!",
                                 font=("Arial", 11), bg="#e8f4fd", fg="#7f8c8d")
        subtitle_label.pack(pady=5)
        # ✅ YENİ: Hızlı Erişim Butonları
        self.create_quick_access_buttons(scrollable_frame)
        api_frame = tk.Frame(scrollable_frame, bg="#e8f4fd")
        api_frame.pack(pady=10)
        
        # ✅ GELİŞTİRİLDİ: Model bilgisi de gösteriliyor
        provider_key = self.data_loader.ai_assistant.client_preference.lower()
        if provider_key == "ollama":
            model_name = self.data_loader.ai_assistant.ollama_model
            provider_display = "Ollama Cloud"
        elif provider_key == "cohere":
            model_name = self.data_loader.ai_assistant.cohere_model
            provider_display = "Cohere"
        elif provider_key == "groq":
            model_name = self.data_loader.ai_assistant.groq_model
            provider_display = "Groq"
        elif provider_key == "nim":
            model_name = self.data_loader.ai_assistant.nim_model
            provider_display = "NVIDIA NIM"
        else:
            model_name = "Bilinmeyen"
            provider_display = "Bilinmeyen"
        
        ai_ready = self._has_ai_client()
        self.api_status_label = tk.Label(
            api_frame, 
            text=f"✓ {provider_display}" if ai_ready else "⚠ Çevrimdışı mod: kayıtlı içeriklerle çalışılıyor (API key yok)",
            font=("Arial", 10),
            bg="#e8f4fd",
            fg="#27ae60" if ai_ready else "#e67e22"
        )
        self.api_status_label.pack(side=tk.LEFT, padx=5)
        
        self.set_api_key_btn = tk.Button(
            api_frame, 
            text="API Key Ayarla", 
            command=self.set_api_key,
            font=("Arial", 9),
            bg="#3498db",
            fg="white",
            padx=10
        )
        self.set_api_key_btn.pack(side=tk.RIGHT, padx=5)
        
        self.switch_provider_btn = tk.Button(
            api_frame, 
            text="🔄 Sağlayıcı Değiştir", 
            command=self.switch_ai_provider,
            font=("Arial", 9),
            bg="#f39c12", 
            fg="white",
            padx=10
        )
        self.switch_provider_btn.pack(side=tk.RIGHT, padx=5)
        
        file_frame = tk.LabelFrame(scrollable_frame, text="Dosya Yükleme", font=("Arial", 12, "bold"),
                                  bg="#e8f4fd", fg="#2c3e50", padx=20, pady=15)
        file_frame.pack(pady=15, padx=30, fill="x")
        tk.Button(file_frame, text="Kelimeler Dosyası Seç", command=self.load_file,
                 font=("Arial", 12), bg="#3498db", fg="white", width=20, height=2).pack(pady=10)
        self.file_status_label = tk.Label(file_frame, text="Henüz dosya seçilmedi",
                                         font=("Arial", 10), bg="#e8f4fd", fg="#e74c3c")
        self.file_status_label.pack()
        tk.Button(file_frame, text="Debug: Dosya İçeriğini Göster", command=self.show_debug,
                 font=("Arial", 9), bg="#9b59b6", fg="white").pack(pady=5)
        
        # ✅ Son Dosyalar Menüsü (her satırda ✕ kaldırma butonu)
        self.recent_files_frame = tk.LabelFrame(
            scrollable_frame, text="Son Dosyalar",
            font=("Arial", 12, "bold"), bg="#e8f4fd"
        )
        self.recent_files_frame.pack(pady=10, padx=30, fill="x")
        self.refresh_recent_files()
        
        
        info_label = tk.Label(scrollable_frame, text="AI destekli öğrenme ile daha etkili kelime öğrenin!",
                             font=("Arial", 9), bg="#e8f4fd", fg="#95a5a6")
        info_label.pack(side="bottom", pady=10)
        
        self.root.after(100, self.auto_load_last_file)

    def create_quick_access_buttons(self, parent_frame):
        quick_frame = tk.LabelFrame(parent_frame, text="Hızlı Erişim", 
                               font=("Arial", 12, "bold"), bg="#e8f4fd")
        quick_frame.pack(pady=10, padx=30, fill="x")
        
        # 1. Satır
        btn_frame1 = tk.Frame(quick_frame, bg="#e8f4fd")
        btn_frame1.pack(pady=5)
        buttons1 = [
            ("📚 Son Dosya", self.load_last_file, "#3498db"),
            ("🔄 Tekrar Testi", self.quick_review, "#9b59b6"),
            ("📊 İstatistik", self.show_stats, "#27ae60"),
            ("⚡ Hızlı Analiz", self.quick_analysis, "#e67e22")
        ]
        for text, command, color in buttons1:
            tk.Button(btn_frame1, text=text, command=command,
                     font=("Arial", 10), bg=color, fg="white", 
                     width=12, height=1).pack(side=tk.LEFT, padx=5)
        tk.Button(btn_frame1, text="🔊 Sesli Okuma", command=self.speak_first_entry,
                 font=("Arial", 10), bg="#8e44ad", fg="white", width=12, height=1).pack(side=tk.LEFT, padx=5)
        tk.Button(btn_frame1, text="🎯 ML Kişiselleştirme", command=self.show_personalization,
                 font=("Arial", 10), bg="#16a085", fg="white", width=18, height=1).pack(side=tk.LEFT, padx=5)
        tk.Button(btn_frame1, text="🔀 Çevrimdışı Çeviri", command=self.open_offline_translation,
                 font=("Arial", 10), bg="#2c3e50", fg="white", width=20, height=1).pack(side=tk.LEFT, padx=5)

        # 2. Satır
        btn_frame2 = tk.Frame(quick_frame, bg="#e8f4fd")
        btn_frame2.pack(pady=5)
        tk.Button(btn_frame2, text="🔧 Bakım Modu", command=self.show_maintenance_mode,
                 font=("Arial", 10), bg="#e67e22", fg="white", width=12, height=1).pack(side=tk.LEFT, padx=5)
        tk.Button(btn_frame2, text="⚙️ Dev Mod", command=self.show_dev_mode,
                 font=("Arial", 10), bg="#34495e", fg="white", width=12, height=1).pack(side=tk.LEFT, padx=5)
        self.dict_button = tk.Button(btn_frame2, text="📖 Yerel Sözlük Oluştur",
                                    command=self.open_dictionary_generator, font=("Arial", 10),
                                    bg="#8e44ad", fg="white", width=18, height=1, state="disabled")
        self.dict_button.pack(side=tk.LEFT, padx=5)
        self.ai_features_button = tk.Button(btn_frame2, text="🤖 AI Özellikleri",
                                           command=self.open_ai_features, font=("Arial", 10),
                                           bg="#8e44ad", fg="white", width=18, height=1, state="disabled")
        self.ai_features_button.pack(side=tk.LEFT, padx=5)

        # 3. Satır
        btn_frame3 = tk.Frame(quick_frame, bg="#e8f4fd")
        btn_frame3.pack(pady=5)
        tk.Button(btn_frame3, text="📝 Paragraf Bağlam", command=self.open_paragraph_analysis,
                 font=("Arial", 10), bg="#16a085", fg="white", width=20, height=1).pack(side=tk.LEFT, padx=5)
        tk.Button(btn_frame3, text="📜 Analiz Geçmişi", command=self.open_analysis_history,
                 font=("Arial", 10), bg="#2980b9", fg="white", width=18, height=1).pack(side=tk.LEFT, padx=5)

        # 4. Satır - Yedekleme
        btn_frame4 = tk.Frame(quick_frame, bg="#e8f4fd")
        btn_frame4.pack(pady=5)
        tk.Button(btn_frame4, text="💾 Yedek Al", command=self.manual_backup,
                 font=("Arial", 10), bg="#27ae60", fg="white", width=14, height=1).pack(side=tk.LEFT, padx=5)
        tk.Button(btn_frame4, text="♻️ Yedekten Geri Yükle", command=self.show_restore_dialog,
                 font=("Arial", 10), bg="#2980b9", fg="white", width=22, height=1).pack(side=tk.LEFT, padx=5)
 
    def test_universal_parser(self):
        """Evrensel parser'ı test et - DEVRE DIŞI (production'da kaldırıldı)"""
        pass

    def load_last_file(self):
        """Son kullanılan dosyayı yükle"""
        if self.last_file_path and os.path.exists(self.last_file_path):
            self.load_specific_file(self.last_file_path)
        else:
            messagebox.showinfo("Bilgi", "Son kullanılan dosya bulunamadı. Lütfen manuel olarak dosya seçin.")
            self.load_file()

    def quick_review(self):
        """Tüm kelimelerden CEFR seviyesine göre filtreleme ile hızlı tekrar"""
        if not self.entries:
            messagebox.showwarning("Uyarı", "Önce kelimeler yükleyin!")
            return
        # Tüm kelimeleri kullan (sadece son 20 değil)
        self.root.withdraw()
        DifficultySelection(self.root, self.entries, explanation_viewer=self.explanation_viewer, data_loader=self.data_loader)

    def show_stats(self):
        """Detaylı istatistikleri göster"""
        stats_window = tk.Toplevel(self.root)
        stats_window.title("Öğrenme İstatistikleri")
        stats_window.geometry("500x400")
        tk.Label(stats_window, text="📊 Detaylı Öğrenme İstatistikleri", 
                font=("Arial", 16, "bold")).pack(pady=20)
        stats_text = self.learning_stats.get_stats_summary()
        tk.Label(stats_window, text=stats_text, 
                font=("Arial", 12)).pack(pady=10)
        weak_words = self.learning_stats.get_weak_words()
        if weak_words:
            weak_text = f"Zorlandığınız Kelimeler ({len(weak_words)}):\n" + "\n".join([f"• {word}" for word in weak_words])
            text_widget = scrolledtext.ScrolledText(stats_window, height=12, width=50)
            text_widget.pack(pady=10, padx=20, fill="both", expand=True)
            text_widget.insert("1.0", weak_text)
            text_widget.config(state="disabled")
        tk.Button(stats_window, text="Kapat", command=stats_window.destroy,
                 font=("Arial", 11), bg="#e74c3c", fg="white").pack(pady=10)

    def show_simple_stats(self):
        """Basit istatistik penceresi"""
        stats_text = self.learning_stats.get_stats_summary()
        messagebox.showinfo("Öğrenme İstatistikleri", stats_text)

    def show_maintenance_mode(self):
        toml_path = data_path("kelimeler.toml")
        if not os.path.exists(toml_path):
            messagebox.showwarning("Uyarı", "kelimeler.toml bulunamadı!")
            return
        
        maintenance_window = tk.Toplevel(self.root)
        maintenance_window.title("Bakım Modu")
        maintenance_window.geometry("900x600")
        maintenance_window.configure(bg="#f8f9fa")
        
        main_frame = tk.Frame(maintenance_window, bg="#f8f9fa", padx=20, pady=20)
        main_frame.pack(fill="both", expand=True)
        
        tk.Label(main_frame, text="🔧 Bakım Modu", font=("Arial", 16, "bold"), bg="#f8f9fa", fg="#2c3e50").pack(pady=(0, 10))
        tk.Label(main_frame, text="TOML: kelimeler.toml",
                 font=("Arial", 11), bg="#f8f9fa", fg="#7f8c8d").pack(pady=(0, 15))
        
        columns = ("select", "section_id", "toml_name", "sentence", "error_type", "details")
        tree = ttk.Treeview(main_frame, columns=columns, show="headings", height=15)
        tree.heading("select", text="✓")
        tree.heading("section_id", text="Section ID")
        tree.heading("toml_name", text="TOML")
        tree.heading("sentence", text="Cümle")
        tree.heading("error_type", text="Hata")
        tree.heading("details", text="Detay")
        tree.column("select", width=40)
        tree.column("section_id", width=130)
        tree.column("toml_name", width=80)
        tree.column("sentence", width=220)
        tree.column("error_type", width=100)
        tree.column("details", width=180)
        
        scrollbar = ttk.Scrollbar(main_frame, orient="vertical", command=tree.yview)
        tree.configure(yscrollcommand=scrollbar.set)
        scrollbar.pack(side="right", fill="y", pady=(0, 15))
        tree.pack(fill="both", expand=True, pady=(0, 15))
        
        button_frame = tk.Frame(main_frame, bg="#f8f9fa")
        button_frame.pack(fill="x", pady=10)
        
        def start_analysis():
            error_analyzer = ErrorAnalyzer()
            errors = error_analyzer.scan_toml_file(toml_path)
            
            for item in tree.get_children():
                tree.delete(item)
            
            if not errors:
                tk.Label(main_frame, text="Hatalı analiz bulunamadı!", font=("Arial", 12), bg="#f8f9fa", fg="#27ae60").pack(pady=20)
                # Log kaydet - hata yok
                self._log_maintenance_action("scan", [], "Hata taraması: 0 hata bulundu")
                return
            
            # Hata raporunu log dosyasına kaydet
            error_summary = {}
            for err in errors:
                error_type = err['error_type']
                if error_type not in error_summary:
                    error_summary[error_type] = 0
                error_summary[error_type] += 1
            
            summary_str = ", ".join([f"{k}:{v}" for k, v in error_summary.items()])
            self._log_maintenance_action("scan", [e['section_id'] for e in errors], f"Hata taraması: {len(errors)} hata bulundu ({summary_str})")
            
            for error in errors:
                tree.insert("", "end", values=(
                    "☐", error['section_id'], error['toml_name'],
                    error['sentence'], error['error_type'], error['details']
                ))
        
        def get_selected_section_ids():
            selected_ids = []
            for item in tree.get_children():
                values = tree.item(item)['values']
                if values[0] == "☑":
                    selected_ids.append(values[1])
            return selected_ids
        
        def toggle_selection(event):
            item = tree.identify_row(event.y)
            if item:
                values = list(tree.item(item)['values'])
                values[0] = "☑" if values[0] == "☐" else "☐"
                tree.item(item, values=values)
        
        tree.bind("<Button-1>", toggle_selection)
        
        def delete_selected():
            selected_ids = get_selected_section_ids()
            if not selected_ids:
                messagebox.showwarning("Uyarı", "Seçim yok!")
                return
            if messagebox.askyesno("Onay", f"{len(selected_ids)} kayıt silinsin mi?"):
                self._delete_sections_from_toml(selected_ids, toml_path)
                maintenance_window.destroy()
                self.show_maintenance_mode()
        
        def fix_selected():
            selected_ids = get_selected_section_ids()
            if not selected_ids:
                messagebox.showwarning("Uyarı", "Seçim yok!")
                return
            
            success_count = 0
            for section_id in selected_ids:
                try:
                    data = self.data_loader._load_toml_safe(toml_path)
                    if not data or section_id not in data:
                        continue
                    sentence = data[section_id].get('original_sentence', '')
                    if not sentence:
                        continue
                    
                    response = self.data_loader.ai_assistant.generate_enhanced_sentence_analysis(sentence)
                    if not response:
                        logger.error(f"Section {section_id}: AI yanıt alınamadı")
                        continue
                    
                    try:
                        import tomli as tomllib
                        parsed_response = tomllib.loads(response)
                    except (tomllib.TOMLDecodeError, ValueError, TypeError) as e:
                        logger.error(f"Section {section_id}: TOML parse hatası: {e}")
                        continue
                    
                    if not parsed_response:
                        logger.error(f"Section {section_id}: Boş TOML yanıtı")
                        continue
                    
                    del data[section_id]
                    data.update(parsed_response)
                    
                    with open(toml_path, 'wb') as f:
                        tomli_w.dump(data, f)
                    success_count += 1
                    logger.info(f"Section {section_id} başarıyla düzeltildi")
                except Exception as e:
                    logger.error(f"Section {section_id} düzeltme hatası: {e}", exc_info=True)
            
            # Log kaydet
            if success_count > 0:
                self._log_maintenance_action("fix", selected_ids[:success_count], f"Bakım modu: {success_count} kayıt yeniden analiz edildi")
            messagebox.showinfo("Sonuç", f"{success_count}/{len(selected_ids)} kayıt başarıyla düzeltildi.")
            maintenance_window.destroy()
            self.show_maintenance_mode()
        
        tk.Button(button_frame, text="Analize Başla", command=start_analysis, bg="#27ae60", fg="white").pack(side=tk.LEFT, padx=5)
        tk.Button(button_frame, text="Seçilenleri Düzel", command=fix_selected, bg="#3498db", fg="white").pack(side=tk.LEFT, padx=5)
        tk.Button(button_frame, text="Seçilenleri Sil", command=delete_selected, bg="#e74c3c", fg="white").pack(side=tk.LEFT, padx=5)
        tk.Button(button_frame, text="Kapat", command=maintenance_window.destroy, bg="#95a5a6", fg="white").pack(side=tk.RIGHT, padx=5)

    def _analyze_errors(self, errors, toml_path, window):
        messagebox.showinfo("Hata Analizi", f"{len(errors)} hata bulundu")

    def show_dev_mode(self):
        w = tk.Toplevel(self.root)
        w.title("Dev Mod - Kod Analizi")
        w.geometry("1200x800")
        w.configure(bg="#2c3e50")
        
        # Başlık
        tk.Label(w, text="⚙️ Dev Mod - Kod Analizi Paneli", font=("Arial", 18, "bold"), 
                bg="#2c3e50", fg="#ecf0f1").pack(pady=15)
        
        # Ana container
        main_frame = tk.Frame(w, bg="#2c3e50")
        main_frame.pack(fill="both", expand=True, padx=20, pady=10)
        
        # Sol panel - Test butonları
        left_panel = tk.Frame(main_frame, bg="#34495e", width=350)
        left_panel.pack(side=tk.LEFT, fill="y", padx=5, pady=5)
        left_panel.pack_propagate(False)
        
        tk.Label(left_panel, text="🔍 Kod Analizi Testleri", font=("Arial", 12, "bold"), 
                bg="#34495e", fg="#ecf0f1").pack(pady=10)
        
        # Test butonları
        tests = [
            ("API Key Kontrolü", self._check_api_keys, "#e74c3c"),
            ("CacheManager Lock Kontrolü", self._check_cache_locks, "#e67e22"),
            ("Generic Exception Sayısı", self._count_generic_exceptions, "#f39c12"),
            ("Cohere Rate Limit Kontrolü", self._check_cohere_rate_limit, "#d35400"),
            ("Type Hint Coverage", self._check_type_hints, "#9b59b6"),
            ("Background Thread UI Kontrolü", self._check_thread_ui, "#3498db"),
            ("Encoding Kontrolü", self._check_encoding, "#1abc9c"),
            ("Tüm Testleri Çalıştır", self._run_all_tests, "#27ae60"),
        ]
        
        for text, command, color in tests:
            btn = tk.Button(left_panel, text=text, command=lambda c=command: c(w), 
                          font=("Arial", 10), bg=color, fg="white", 
                          width=30, height=2)
            btn.pack(pady=5, padx=10)
        
        # Sağ panel - Sonuçlar
        right_panel = tk.Frame(main_frame, bg="#ecf0f1")
        right_panel.pack(side=tk.RIGHT, fill="both", expand=True, padx=5, pady=5)
        
        tk.Label(right_panel, text="📊 Analiz Sonuçları", font=("Arial", 12, "bold"), 
                bg="#ecf0f1", fg="#2c3e50").pack(pady=10)
        
        # Sonuç text alanı
        result_text = tk.Text(right_panel, font=("Consolas", 10), bg="white", 
                             wrap=tk.WORD, padx=10, pady=10)
        result_text.pack(fill="both", expand=True, padx=10, pady=10)
        
        # Renk tag'leri tanımla
        result_text.tag_config("header", foreground="#2c3e50", font=("Consolas", 11, "bold"))
        result_text.tag_config("error", foreground="#e74c3c")
        result_text.tag_config("warning", foreground="#f39c12")
        result_text.tag_config("success", foreground="#27ae60")
        result_text.tag_config("info", foreground="#3498db")
        
        # Scrollbar
        scrollbar = tk.Scrollbar(result_text)
        scrollbar.pack(side=tk.RIGHT, fill="y")
        result_text.config(yscrollcommand=scrollbar.set)
        scrollbar.config(command=result_text.yview)
        
        # Kapat butonu
        tk.Button(w, text="Kapat", command=w.destroy, bg="#e74c3c", fg="white",
                 font=("Arial", 11), width=15).pack(pady=15)
        
        # Text widget'ı global olarak sakla
        w.result_text = result_text
    
    def _append_result(self, window, text, color="black"):
        """Sonuç text alanına yazı ekle"""
        if hasattr(window, 'result_text'):
            window.result_text.insert(tk.END, text + "\n", color)
            window.result_text.see(tk.END)
            window.result_text.update()
    
    def _check_api_keys(self, window):
        """API key hard-coded kontrolü"""
        self._append_result(window, "=" * 60, "header")
        self._append_result(window, "🔍 API KEY KONTROLÜ", "header")
        self._append_result(window, "=" * 60, "header")
        
        try:
            with open(__file__, 'r', encoding='utf-8') as f:
                content = f.read()
            
            # Potansiyel API key pattern'leri
            patterns = [
                r'gsk_[a-zA-Z0-9]{32,}',  # Groq
                r'co-[a-zA-Z0-9]{32,}',   # Cohere
                r'sk-[a-zA-Z0-9]{32,}',   # OpenAI
                r'Bearer\s+[a-zA-Z0-9]{32,}',
            ]
            
            import re
            found = []
            for pattern in patterns:
                matches = re.findall(pattern, content)
                if matches:
                    found.extend(matches)
            
            if found:
                self._append_result(window, f"❌ {len(found)} adet potansiyel API key bulundu:", "error")
                for key in found:
                    masked = key[:8] + "*" * (len(key) - 12) + key[-4:] if len(key) > 12 else "***"
                    self._append_result(window, f"   - {masked}", "error")
                self._append_result(window, "\n⚠️ ÇÖZÜM: API key'leri environment variable'a taşıyın", "warning")
            else:
                self._append_result(window, "✅ Hard-coded API key bulunamadı", "success")
                
        except Exception as e:
            self._append_result(window, f"❌ Hata: {e}", "error")
    
    def _check_cache_locks(self, window):
        """CacheManager lock kullanımı kontrolü"""
        self._append_result(window, "\n" + "=" * 60, "header")
        self._append_result(window, "🔍 CACHEMANAGER LOCK KONTROLÜ", "header")
        self._append_result(window, "=" * 60, "header")
        
        try:
            with open(__file__, 'r', encoding='utf-8') as f:
                lines = f.readlines()
            
            # CacheManager sınıfını bul
            in_cache_manager = False
            in_lock_block = False
            lock_usage = []
            cache_access_unsafe = []
            
            for i, line in enumerate(lines, 1):
                if 'class CacheManager' in line:
                    in_cache_manager = True
                elif in_cache_manager and line.strip().startswith('class '):
                    in_cache_manager = False
                    in_lock_block = False
                
                if in_cache_manager:
                    # Lock bloğu başlangıcı/sonu
                    if 'with self._lock' in line:
                        in_lock_block = True
                        lock_usage.append((i, line.strip()))
                    elif in_lock_block and line.strip() == '':
                        continue
                    elif in_lock_block and (line.strip().startswith('def ') or line.strip().startswith('return')):
                        in_lock_block = False
                    
                    # Cache erişimi kontrolü
                    if 'self.cache[' in line and 'save_cache' not in line:
                        if in_lock_block:
                            # Lock içinde - güvenli
                            pass
                        else:
                            # Lock dışı - güvensiz
                            cache_access_unsafe.append((i, line.strip()))
            
            if lock_usage:
                self._append_result(window, f"✅ Lock kullanımı: {len(lock_usage)} yerde", "success")
                for line_num, line in lock_usage[:5]:
                    self._append_result(window, f"   Satır {line_num}: {line[:60]}...", "info")
            else:
                self._append_result(window, "❌ Lock kullanımı bulunamadı!", "error")
            
            if cache_access_unsafe:
                self._append_result(window, f"\n❌ Lock dışı cache erişimi: {len(cache_access_unsafe)} yerde", "error")
                for line_num, line in cache_access_unsafe[:5]:
                    self._append_result(window, f"   Satır {line_num}: {line[:60]}...", "error")
                self._append_result(window, "\n⚠️ ÇÖZÜM: Bu erişimleri lock bloğu içine alın", "warning")
            else:
                self._append_result(window, "\n✅ Tüm cache erişimleri lock korumalı", "success")
                
        except Exception as e:
            self._append_result(window, f"❌ Hata: {e}", "error")
    
    def _count_generic_exceptions(self, window):
        """Generic exception sayısı"""
        self._append_result(window, "\n" + "=" * 60, "header")
        self._append_result(window, "🔍 GENERIC EXCEPTION SAYISI", "header")
        self._append_result(window, "=" * 60, "header")
        
        try:
            with open(__file__, 'r', encoding='utf-8') as f:
                content = f.read()
            
            count = content.count('except Exception')
            self._append_result(window, f"Toplam 'except Exception' kullanımı: {count}", "info")
            
            if count > 50:
                self._append_result(window, f"❌ Yüksek sayıda generic exception ({count})", "error")
                self._append_result(window, "\n⚠️ ÇÖZÜM: Spesifik exceptionlar kullanın:", "warning")
                self._append_result(window, "   - tomllib.TOMLDecodeError", "info")
                self._append_result(window, "   - requests.exceptions.HTTPError", "info")
                self._append_result(window, "   - tk.TclError", "info")
                self._append_result(window, "   - OSError, ValueError vb.", "info")
            elif count > 20:
                self._append_result(window, f"⚠️ Orta seviye generic exception ({count})", "warning")
            else:
                self._append_result(window, f"✅ İyi seviye ({count})", "success")
                
        except Exception as e:
            self._append_result(window, f"❌ Hata: {e}", "error")
    
    def _check_cohere_rate_limit(self, window):
        """Cohere rate limit kontrolü"""
        self._append_result(window, "\n" + "=" * 60, "header")
        self._append_result(window, "🔍 COHERE RATE LIMIT KONTROLÜ", "header")
        self._append_result(window, "=" * 60, "header")
        
        try:
            with open(__file__, 'r', encoding='utf-8') as f:
                content = f.read()
            
            # Rate limit error yakalama kontrolü
            has_too_many = 'TooManyRequestsError' in content or 'RateLimitError' in content
            has_retry = '@retry' in content or 'retry_if_exception_type' in content
            
            if has_too_many:
                self._append_result(window, "✅ Rate limit error yakalama mevcut", "success")
            else:
                self._append_result(window, "❌ Rate limit error (429) yakalama eksik", "error")
            
            if has_retry:
                self._append_result(window, "✅ Retry mekanizması mevcut", "success")
            else:
                self._append_result(window, "⚠️ Retry mekanizması kontrol edilmeli", "warning")
            
            if not has_too_many:
                self._append_result(window, "\n⚠️ ÇÖZÜM: Cohere.TooManyRequestsError'i retry listesine ekleyin", "warning")
                
        except Exception as e:
            self._append_result(window, f"❌ Hata: {e}", "error")
    
    def _check_type_hints(self, window):
        """Type hint coverage"""
        self._append_result(window, "\n" + "=" * 60, "header")
        self._append_result(window, "🔍 TYPE HINT COVERAGE", "header")
        self._append_result(window, "=" * 60, "header")
        
        try:
            with open(__file__, 'r', encoding='utf-8') as f:
                content = f.read()
            
            def_count = content.count('def ')
            hint_count = content.count('-> ')
            
            coverage = (hint_count / def_count * 100) if def_count > 0 else 0
            
            self._append_result(window, f"Toplam fonksiyon: {def_count}", "info")
            self._append_result(window, f"Type hint'li: {hint_count}", "info")
            self._append_result(window, f"Coverage: %{coverage:.1f}", "info")
            
            if coverage < 20:
                self._append_result(window, f"❌ Düşük type hint coverage (%{coverage:.1f})", "error")
                self._append_result(window, "\n⚠️ ÇÖZÜM: Kritik sınıflara type hint ekleyin:", "warning")
                self._append_result(window, "   - AIAssistant metodları", "info")
                self._append_result(window, "   - WordDataLoader metodları", "info")
                self._append_result(window, "   - CacheManager metodları", "info")
            elif coverage < 50:
                self._append_result(window, f"⚠️ Orta seviye coverage (%{coverage:.1f})", "warning")
            else:
                self._append_result(window, f"✅ İyi coverage (%{coverage:.1f})", "success")
                
        except Exception as e:
            self._append_result(window, f"❌ Hata: {e}", "error")
    
    def _check_thread_ui(self, window):
        """Background thread UI kontrolü"""
        self._append_result(window, "\n" + "=" * 60, "header")
        self._append_result(window, "🔍 BACKGROUND THREAD UI KONTROLÜ", "header")
        self._append_result(window, "=" * 60, "header")
        
        try:
            with open(__file__, 'r', encoding='utf-8') as f:
                lines = f.readlines()
            
            daemon_threads = []
            after_calls = []
            
            for i, line in enumerate(lines, 1):
                if 'daemon=True' in line:
                    daemon_threads.append((i, line.strip()))
                if '.after(0' in line or '.after(' in line:
                    after_calls.append((i, line.strip()))
            
            self._append_result(window, f"Daemon thread sayısı: {len(daemon_threads)}", "info")
            self._append_result(window, f".after() çağrısı sayısı: {len(after_calls)}", "info")
            
            if len(daemon_threads) > 0:
                self._append_result(window, "\nDaemon thread'ler:", "info")
                for line_num, line in daemon_threads[:5]:
                    self._append_result(window, f"   Satır {line_num}: {line[:60]}...", "info")
            
            if len(after_calls) >= len(daemon_threads):
                self._append_result(window, "\n✅ Thread'ler UI güncellemesi için .after() kullanıyor", "success")
            else:
                self._append_result(window, f"\n⚠️ Bazı thread'ler .after() kullanmıyor olabilir", "warning")
                self._append_result(window, "⚠️ ÇÖZÜM: Tüm background thread'lerde .after(0, callback) kullanın", "warning")
                
        except Exception as e:
            self._append_result(window, f"❌ Hata: {e}", "error")
    
    def _check_encoding(self, window):
        """Encoding kontrolü"""
        self._append_result(window, "\n" + "=" * 60, "header")
        self._append_result(window, "🔍 ENCODING KONTROLÜ", "header")
        self._append_result(window, "=" * 60, "header")
        
        try:
            with open(__file__, 'r', encoding='utf-8') as f:
                lines = f.readlines()
            
            no_encoding = []
            for i, line in enumerate(lines, 1):
                # open() çağrılarını kontrol et (binary mod hariç)
                if 'open(' in line and 'encoding' not in line:
                    # Binary mod kontrolü
                    if "'rb'" not in line and '"rb"' not in line and "'wb'" not in line and '"wb"' not in line:
                        # Yorum satırı kontrolü
                        if not line.strip().startswith('#'):
                            no_encoding.append((i, line.strip()))
            
            if no_encoding:
                self._append_result(window, f"❌ {len(no_encoding)} adet encoding'siz open() bulundu", "error")
                for line_num, line in no_encoding[:5]:
                    self._append_result(window, f"   Satır {line_num}: {line[:60]}...", "error")
                self._append_result(window, "\n⚠️ ÇÖZÜM: Tüm open() çağrılarına encoding='utf-8' ekleyin", "warning")
            else:
                self._append_result(window, "✅ Tüm open() çağrılarında encoding belirtilmiş", "success")
                
        except Exception as e:
            self._append_result(window, f"❌ Hata: {e}", "error")
    
    def _run_all_tests(self, window):
        """Tüm testleri çalıştır"""
        self._append_result(window, "\n" + "=" * 60, "header")
        self._append_result(window, "🚀 TÜM TESTLER ÇALIŞTIRILIYOR...", "header")
        self._append_result(window, "=" * 60, "header")
        
        tests = [
            self._check_api_keys,
            self._check_cache_locks,
            self._count_generic_exceptions,
            self._check_cohere_rate_limit,
            self._check_type_hints,
            self._check_thread_ui,
            self._check_encoding,
        ]
        
        for test in tests:
            test(window)
            self._append_result(window, "\n")
        
        self._append_result(window, "=" * 60, "header")
        self._append_result(window, "✅ TÜM TESTLER TAMAMLANDI", "header")
        self._append_result(window, "=" * 60, "header")

    def _log_maintenance_action(self, action: str, section_ids: list, details: str = ""):
        """Bakım modu işlemlerini log dosyasına kaydet"""
        try:
            import time
            log_path = data_path("maintenance_log.toml")
            
            # Mevcut logu oku veya yeni oluştur
            log_data = {}
            if os.path.exists(log_path):
                try:
                    with open(log_path, 'rb') as f:
                        log_data = tomli.load(f)
                except (tomli.TOMLDecodeError, OSError, FileNotFoundError):
                    log_data = {}
            
            # Yeni log entry oluştur
            timestamp = time.strftime("%Y-%m-%d_%H-%M-%S")
            log_key = f"log_{timestamp}"
            log_data[log_key] = {
                "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
                "action": action,
                "section_ids": section_ids,
                "count": len(section_ids),
                "details": details
            }
            
            # Kaydet
            with open(log_path, 'wb') as f:
                tomli_w.dump(log_data, f)
            
            logger.info(f"📝 Bakım logu kaydedildi: {action} - {len(section_ids)} kayıt")
        except Exception as e:
            logger.error(f"Bakım logu kaydetme hatası: {e}")

    def _delete_sections_from_toml(self, section_ids: list, toml_path: str):
        try:
            data = self.data_loader._load_toml_safe(toml_path)
            if not data:
                return
            for sid in section_ids:
                if sid in data:
                    del data[sid]
            import tempfile
            fd, tmp_path = tempfile.mkstemp(dir=os.path.dirname(toml_path), suffix='.tmp')
            try:
                with os.fdopen(fd, 'wb') as f:
                    tomli_w.dump(data, f)
                os.replace(tmp_path, toml_path)
                self._log_maintenance_action("delete", section_ids, "Bakım modu: hatalı kayıtlar silindi")
                messagebox.showinfo("Başarılı", f"{len(section_ids)} kayıt silindi.")
            except (OSError, PermissionError, IOError) as e:
                import contextlib
                with contextlib.suppress(OSError):
                    os.unlink(tmp_path)
                logger.error(f"Kayıt silme hatası: {e}")
                messagebox.showerror("Hata", f"Kayıt silinirken hata: {e}")
        except (OSError, tomli.TOMLDecodeError) as e:
            logger.error(f"TOML silme hatası: {e}")

    def set_api_key(self):
        """Ollama Cloud ve Cohere API key'lerini ayarla - gelişmiş dialog"""
        dialog = tk.Toplevel(self.root)
        dialog.title("🔑 API Key Ayarları")
        dialog.geometry("520x700")
        dialog.configure(bg="#f8f9fa")
        dialog.transient(self.root)
        dialog.grab_set()
        
        tk.Label(dialog, text="🔑 AI API Key Ayarları",
                 font=("Arial", 14, "bold"), bg="#f8f9fa", fg="#2c3e50").pack(pady=(15, 5))
        tk.Label(dialog, text="Kullanmak istediğiniz sağlayıcının API key'ini girin.",
                 font=("Arial", 10), bg="#f8f9fa", fg="#7f8c8d").pack(pady=(0, 15))
        
        # --- Groq ---
        groq_frame = tk.LabelFrame(dialog, text="⚡ Groq (llama-3.1-8b-instant)",
                                   font=("Arial", 10, "bold"), bg="#f8f9fa", padx=10, pady=8)
        groq_frame.pack(fill="x", padx=20, pady=5)
        
        tk.Label(groq_frame, text="API Key:", font=("Arial", 10), bg="#f8f9fa").pack(anchor="w")
        groq_key_var = tk.StringVar()
        current_groq = getattr(self.data_loader.ai_assistant, 'groq_api_key', '')
        if current_groq:
            groq_key_var.set('*' * min(len(current_groq), 20) + '...')
        groq_entry = tk.Entry(groq_frame, textvariable=groq_key_var, font=("Arial", 10),
                              show='*', width=55)
        groq_entry.pack(fill="x", pady=(2, 4))
        tk.Label(groq_frame,
                 text="🔗 API key: https://console.groq.com/keys",
                 font=("Arial", 8), bg="#f8f9fa", fg="#3498db").pack(anchor="w")
        
        # --- Ollama Cloud ---
        ollama_frame = tk.LabelFrame(dialog, text="☁️ Ollama Cloud",
                                     font=("Arial", 10, "bold"), bg="#f8f9fa", padx=10, pady=8)
        ollama_frame.pack(fill="x", padx=20, pady=5)
        
        tk.Label(ollama_frame, text="API Key:", font=("Arial", 10), bg="#f8f9fa").pack(anchor="w")
        ollama_key_var = tk.StringVar()
        # Mevcut key varsa göster
        current_ollama = getattr(self.data_loader.ai_assistant, 'ollama_api_key', '')
        if current_ollama:
            ollama_key_var.set('*' * min(len(current_ollama), 20) + '...')
        ollama_entry = tk.Entry(ollama_frame, textvariable=ollama_key_var, font=("Arial", 10),
                                show='*', width=55)
        ollama_entry.pack(fill="x", pady=(2, 4))
        tk.Label(ollama_frame,
                 text="🔗 API key: https://ollama.com/settings  |  Kurulum: pip install ollama",
                 font=("Arial", 8), bg="#f8f9fa", fg="#3498db").pack(anchor="w")
        
        # --- Cohere ---
        cohere_frame = tk.LabelFrame(dialog, text="🤖 Cohere (command-a-03-2025)",
                                     font=("Arial", 10, "bold"), bg="#f8f9fa", padx=10, pady=8)
        cohere_frame.pack(fill="x", padx=20, pady=5)
        
        tk.Label(cohere_frame, text="API Key:", font=("Arial", 10), bg="#f8f9fa").pack(anchor="w")
        cohere_key_var = tk.StringVar()
        current_cohere = getattr(self.data_loader.ai_assistant, 'cohere_api_key', '')
        if current_cohere:
            cohere_key_var.set('*' * min(len(current_cohere), 20) + '...')
        cohere_entry = tk.Entry(cohere_frame, textvariable=cohere_key_var, font=("Arial", 10),
                                show='*', width=55)
        cohere_entry.pack(fill="x", pady=(2, 4))
        tk.Label(cohere_frame,
                 text="🔗 API key: https://dashboard.cohere.com/api-keys",
                 font=("Arial", 8), bg="#f8f9fa", fg="#3498db").pack(anchor="w")
        
        # --- NVIDIA NIM ---
        nim_frame = tk.LabelFrame(dialog, text="🟢 NVIDIA NIM (meta/llama-3.1-8b-instruct)",
                                  font=("Arial", 10, "bold"), bg="#f8f9fa", padx=10, pady=8)
        nim_frame.pack(fill="x", padx=20, pady=5)
        
        tk.Label(nim_frame, text="API Key:", font=("Arial", 10), bg="#f8f9fa").pack(anchor="w")
        nim_key_var = tk.StringVar()
        current_nim = getattr(self.data_loader.ai_assistant, 'nim_api_key', '')
        if current_nim:
            nim_key_var.set('*' * min(len(current_nim), 20) + '...')
        nim_entry = tk.Entry(nim_frame, textvariable=nim_key_var, font=("Arial", 10),
                             show='*', width=55)
        nim_entry.pack(fill="x", pady=(2, 4))
        tk.Label(nim_frame,
                 text="🔗 API key: https://build.nvidia.com/  (OpenAI uyumlu endpoint)",
                 font=("Arial", 8), bg="#f8f9fa", fg="#3498db").pack(anchor="w")
        
        status_var = tk.StringVar(value="")
        status_label = tk.Label(dialog, textvariable=status_var,
                                font=("Arial", 10), bg="#f8f9fa", fg="#27ae60")
        status_label.pack(pady=5)
        
        def save_keys():
            def _is_masked_placeholder(key: str) -> bool:
                if not key or not key.strip():
                    return True
                return bool(re.fullmatch(r'\*{5,}(?:\.\.\.)?', key.strip()))

            groq_key = groq_entry.get().strip()
            ollama_key = ollama_entry.get().strip()
            cohere_key = cohere_entry.get().strip()
            nim_key = nim_entry.get().strip()

            if _is_masked_placeholder(groq_key):
                groq_key = getattr(self.data_loader.ai_assistant, 'groq_api_key', '')
            if _is_masked_placeholder(ollama_key):
                ollama_key = getattr(self.data_loader.ai_assistant, 'ollama_api_key', '')
            if _is_masked_placeholder(cohere_key):
                cohere_key = getattr(self.data_loader.ai_assistant, 'cohere_api_key', '')
            if _is_masked_placeholder(nim_key):
                nim_key = getattr(self.data_loader.ai_assistant, 'nim_api_key', '')

            if not groq_key and not ollama_key and not cohere_key and not nim_key:
                messagebox.showwarning("Uyarı", "En az bir API key girmelisiniz!", parent=dialog)
                return
            
            # data/user/api_keys.toml'a kaydet — mevcut dosyayı oku, güncelle, yaz
            keys_file = data_path("api_keys.toml")
            try:
                import tomli_w
            except ImportError:
                messagebox.showerror(
                    "Eksik Kütüphane",
                    "tomli_w kütüphanesi bulunamadı.\n\n"
                    "Terminalde şu komutu çalıştırın:\n"
                    "  pip install tomli-w\n\n"
                    "Ardından uygulamayı yeniden başlatın.",
                    parent=dialog
                )
                return

            # tomli_w başarıyla import edildi, devam et
            existing = {}
            try:
                if os.path.exists(keys_file):
                    try:
                        import tomllib
                    except ImportError:
                        import tomli as tomllib
                    with open(keys_file, 'rb') as f:
                        existing = tomllib.load(f)
                # Key'leri güncelle (boş olmayanları)
                if groq_key:
                    existing.setdefault('groq', {})['api_key'] = groq_key
                if ollama_key:
                    existing.setdefault('ollama', {})['api_key'] = ollama_key
                if cohere_key:
                    existing.setdefault('cohere', {})['api_key'] = cohere_key
                if nim_key:
                    existing.setdefault('nim', {})['api_key'] = nim_key
                # Model/parametre defaults (varsa dokunma)
                existing.setdefault('groq', {})['model'] = (
                    existing.get('groq', {}).get('model')
                    or 'llama-3.1-8b-instant'
                )
                existing.setdefault('cohere', {})['model'] = existing.get('cohere', {}).get('model', 'command-a-03-2025')
                existing.setdefault('ollama', {})['model'] = existing.get('ollama', {}).get('model', '')
                existing.setdefault('nim', {})['model'] = (
                    existing.get('nim', {}).get('model')
                    or 'meta/llama-3.1-8b-instruct'
                )
                existing.setdefault('settings', {})['max_tokens'] = existing.get('settings', {}).get('max_tokens', 2048)
                existing.setdefault('settings', {})['temperature'] = existing.get('settings', {}).get('temperature', 0.3)
                os.makedirs(os.path.dirname(keys_file), exist_ok=True)
                with open(keys_file, 'wb') as f:
                    tomli_w.dump(existing, f)
                logger.info(f"✅ API key'ler kaydedildi (TOML): {keys_file}")
            except Exception as e:
                messagebox.showerror("Hata", f"Key kaydedilemedi: {e}", parent=dialog)
                return
            
            # AI assistant'ı yeniden başlat
            self.data_loader.ai_assistant.groq_api_key = groq_key
            self.data_loader.ai_assistant.ollama_api_key = ollama_key
            self.data_loader.ai_assistant.cohere_api_key = cohere_key
            self.data_loader.ai_assistant.nim_api_key = nim_key
            self.data_loader.ai_assistant._init_groq_client()
            self.data_loader.ai_assistant._init_cohere_client()
            self.data_loader.ai_assistant._init_ollama_client()
            self.data_loader.ai_assistant._init_nim_client()
            self.data_loader.ai_assistant._validate_provider_model_compatibility()
            self.explanation_viewer.set_ai_assistant(self.data_loader.ai_assistant)
            
            # Durum güncelle
            parts = []
            if self.data_loader.ai_assistant.groq_client:
                parts.append("Groq ✅")
            if self.data_loader.ai_assistant.ollama_client:
                parts.append("Ollama ✅")
            if self.data_loader.ai_assistant.cohere_client:
                parts.append("Cohere ✅")
            if self.data_loader.ai_assistant.nim_client:
                parts.append("NVIDIA NIM ✅")
            
            if parts:
                active_key = self.data_loader.ai_assistant.client_preference.lower()
                if active_key == "ollama":
                    model = self.data_loader.ai_assistant.ollama_model
                    active_display = "Ollama Cloud"
                elif active_key == "cohere":
                    model = self.data_loader.ai_assistant.cohere_model
                    active_display = "Cohere"
                elif active_key == "groq":
                    model = self.data_loader.ai_assistant.groq_model
                    active_display = "Groq"
                elif active_key == "nim":
                    model = self.data_loader.ai_assistant.nim_model
                    active_display = "NVIDIA NIM"
                else:
                    model = "Unknown"
                    active_display = "Unknown"
                self.api_status_label.config(
                    text=f"✓ {active_display}", fg="#27ae60")
                status_var.set(f"✅ Kaydedildi: {', '.join(parts)}")
                messagebox.showinfo("Başarılı",
                    "API key'ler ayarlandı!\nAktif: " + ", ".join(parts), parent=dialog)
                try:
                    dialog.grab_release()
                except tk.TclError:
                    pass
                dialog.destroy()
            else:
                self.api_status_label.config(text="API Hatası", fg="#e74c3c")
                status_var.set("❌ Hiçbir sağlayıcı başlatılamadı")
        
        btn_frame = tk.Frame(dialog, bg="#f8f9fa")
        btn_frame.pack(pady=10)
        tk.Button(btn_frame, text="💾 Kaydet", command=save_keys,
                  font=("Arial", 11), bg="#27ae60", fg="white", padx=20).pack(side=tk.LEFT, padx=5)
        tk.Button(btn_frame, text="İptal", command=dialog.destroy,
                  font=("Arial", 11), bg="#e74c3c", fg="white", padx=20).pack(side=tk.LEFT, padx=5)

    def switch_ai_provider(self):
        """Ollama Cloud, Cohere, Groq ve NVIDIA NIM arasında geçiş - diskten model okuma"""
        if not hasattr(self.data_loader, 'ai_assistant'):
            messagebox.showwarning("Uyarı", "AI asistanı başlatılamadı!")
            return

        current = self.data_loader.ai_assistant.client_preference

        # Her iki yönde de diskten taze oku
        fresh_keys = self.data_loader.ai_assistant.load_api_keys()
        self.data_loader.ai_assistant.api_keys = fresh_keys

        # Üç seçenek: Ollama Cloud -> Cohere -> Groq -> Ollama
        if current == "ollama":
            # Ollama'dan Cohere'ye geç
            if not self.data_loader.ai_assistant.cohere_client:
                messagebox.showinfo("Bilgi", "Cohere sağlayıcısı kullanılamıyor.")
                return
            new_pref = "cohere"
            new_provider = "Cohere"
            new_model = fresh_keys.get("cohere_model", "command-a-03-2025").strip()
            self.data_loader.ai_assistant.cohere_model = new_model
        elif current == "cohere":
            # Cohere'den Groq'a geç
            if not self.data_loader.ai_assistant.groq_client:
                messagebox.showinfo("Bilgi", "Groq sağlayıcısı kullanılamıyor.")
                return
            new_pref = "groq"
            new_provider = "Groq"
            new_model = fresh_keys.get("groq_model", "llama-3.1-8b-instant").strip()
            self.data_loader.ai_assistant.groq_model = new_model
        elif current == "groq":
            # Groq'tan NVIDIA NIM'e geç
            if not self.data_loader.ai_assistant.nim_client:
                messagebox.showinfo("Bilgi", "NVIDIA NIM sağlayıcısı kullanılamıyor.")
                return
            new_pref = "nim"
            new_provider = "NVIDIA NIM"
            new_model = fresh_keys.get("nim_model", "").strip() or "meta/llama-3.1-8b-instruct"
            self.data_loader.ai_assistant.nim_model = new_model
        elif current == "nim":
            # NVIDIA NIM'den Ollama'ya geç
            if not self.data_loader.ai_assistant.ollama_client:
                messagebox.showinfo("Bilgi", "Ollama Cloud sağlayıcısı kullanılamıyor.")
                return
            new_pref = "ollama"
            new_provider = "Ollama Cloud"
            new_model = fresh_keys.get("ollama_model", "").strip()
            self.data_loader.ai_assistant.ollama_model = new_model
        else:
            messagebox.showinfo("Bilgi", "Geçersiz sağlayıcı.")
            return

        self.data_loader.ai_assistant.client_preference = new_pref

        # SAĞLAYICI BİLGİSİ GÜNCELLE
        self.api_status_label.config(
            text=f"✓ {new_provider}",
            fg="#27ae60"
        )

    def show_personalization(self):
        """Mevcut öğrenme istatistiklerinden kelime başarı oranlarıyla sıralama gösterir."""
        if not self.entries:
            messagebox.showwarning("Uyarı", "Önce bir dosya yükleyin.")
            return
        stats = getattr(getattr(self, "learning_stats", None), "stats", None) or {}
        engine = PersonalizationEngine(stats)
        words = [entry.english for entry in self.entries if hasattr(entry, "english")]
        ranked = engine.rank(words)
        lines = ["🎯 ML Kişiselleştirme (offline, öğrenme istatistiklerinden)"]
        if not ranked:
            lines.append("İstatistik bulunamadı; sıralama yok.")
        for word in ranked:
            score = engine.score(word)
            if score is None:
                lines.append(f"- {word} (veri yok)")
            else:
                lines.append(f"- {word} (başarı: {score:.0%})")
        messagebox.showinfo("ML Kişiselleştirme", "\n".join(lines))

    def speak_first_entry(self):
        """İlk yüklenen kelimenin anlamını sistem TTS ile okur."""
        if not self.entries:
            messagebox.showwarning("Uyarı", "Önce bir dosya yükleyin.")
            return
        entry = self.entries[0]
        text = getattr(entry, "turkish", "") or ""
        if not text:
            text = getattr(entry, "english", "") or ""
        if not text:
            return
        tts = TTSManager()
        if not tts.speak(text):
            messagebox.showwarning(
                "Uyarı",
                "Sesli okuma için sistem TTS komutu bulunamadı (espeak veya say gerekir).",
            )

    def _get_offline_translator(self):
        """Çevrimdışı çeviriciyi bir kez yükler ve önbellekten döndürür."""
        if self._offline_translator is None:
            with self._offline_translator_lock:
                if self._offline_translator is None:
                    self._offline_translator = OfflineTranslator()
        return self._offline_translator

    def open_offline_translation(self):
        """Çevrimdışı OPUS-MT modeliyle İngilizce metni Türkçeye çevirir."""
        existing = getattr(self, "_offline_translation_window", None)
        if existing is not None:
            try:
                if existing.winfo_exists():
                    existing.lift()
                    existing.focus_set()
                    return
            except tk.TclError:
                pass
        self._offline_translation_window = None

        translator = getattr(self, "_offline_translator", None)

        win = tk.Toplevel(self.root)
        self._offline_translation_window = win
        win.title("Çevrimdışı Çeviri")
        win.configure(bg="#f8f9fa")

        def on_close():
            self._offline_translation_window = None
            win.destroy()

        win.protocol("WM_DELETE_WINDOW", on_close)

        def window_open():
            try:
                return bool(win.winfo_exists())
            except tk.TclError:
                return False

        def schedule(callback):
            try:
                win.after(0, callback)
            except tk.TclError:
                pass

        tk.Label(win, text="İngilizce Metin:", font=("Arial", 12, "bold"), bg="#f8f9fa").pack(pady=10)
        input_frame = tk.Frame(win, bg="#f8f9fa")
        input_frame.pack(pady=5)
        input_text = tk.Text(input_frame, width=60, height=4, font=("Arial", 11), wrap="word")
        input_text.pack(side=tk.LEFT)
        input_scroll = tk.Scrollbar(input_frame, command=input_text.yview)
        input_scroll.pack(side=tk.RIGHT, fill=tk.Y)
        input_text.config(yscrollcommand=input_scroll.set)
        output_text = tk.Text(win, width=60, height=5, font=("Arial", 11), wrap="word", bg="#f8f9fa", relief="flat")
        output_text.pack(pady=10, padx=10)
        output_text.insert("1.0", "Model yükleniyor..." if translator is None else "Çeviri sonucu burada görünür.")
        output_text.config(state=tk.DISABLED)

        def set_output(text):
            output_text.config(state=tk.NORMAL)
            output_text.delete("1.0", tk.END)
            output_text.insert("1.0", text)
            output_text.config(state=tk.DISABLED)

        def show_result(text):
            if not window_open():
                return
            set_output(text)
            translate_button.config(state=tk.NORMAL)

        def on_model_ready():
            if window_open():
                set_output("Çeviri sonucu burada görünür.")
                translate_button.config(state=tk.NORMAL)

        def on_load_error(message):
            self._offline_translation_window = None
            if window_open():
                win.destroy()
            messagebox.showerror("Çevrimdışı Çeviri Hatası", f"Çevrimdışı çeviri başlatılamadı:\n{message}")

        def do_translate():
            text = input_text.get("1.0", tk.END).strip()
            if not text or translator is None:
                return
            translate_button.config(state=tk.DISABLED)
            set_output("Çeviriliyor...")

            def worker():
                try:
                    result = translator.translate(text)
                except Exception as exc:
                    schedule(lambda msg=str(exc): show_result(f"Hata: {msg}"))
                    return
                schedule(lambda res=result: show_result(res))

            threading.Thread(target=worker, daemon=True).start()

        button_row = tk.Frame(win, bg="#f8f9fa")
        button_row.pack(pady=10)
        translate_button = tk.Button(
            button_row,
            text="Çevir",
            command=do_translate,
            font=("Arial", 11),
            bg="#3498db",
            fg="white",
            state=tk.NORMAL if translator is not None else tk.DISABLED,
        )
        translate_button.pack(side=tk.LEFT, padx=5)

        def copy_result():
            try:
                text = output_text.get("1.0", tk.END).strip()
                self.root.clipboard_clear()
                self.root.clipboard_append(text)
            except tk.TclError:
                pass

        tk.Button(
            button_row,
            text="Kopyala",
            command=copy_result,
            font=("Arial", 11),
            bg="#2980b9",
            fg="white",
            padx=10,
            pady=2,
        ).pack(side=tk.LEFT, padx=5)

        if translator is None:
            def load_model():
                nonlocal translator
                try:
                    translator = self._get_offline_translator()
                except Exception as exc:
                    schedule(lambda msg=str(exc): on_load_error(msg))
                    return
                schedule(on_model_ready)

            threading.Thread(target=load_model, daemon=True).start()

    def load_file(self):
        file_path = filedialog.askopenfilename(
            title="Kelime dosyasını seçin",
            filetypes=[("TOML files", "*.toml"), ("Anki CSV", "*.csv"), ("Quizlet TXT", "*.txt")]
        )
        if not file_path:
            return
        lower = file_path.lower()
        if lower.endswith(".csv"):
            self.load_anki_csv_file(file_path)
            return
        if lower.endswith(".txt"):
            self.load_quizlet_txt_file(file_path)
            return
        if not self._is_valid_kelime_toml_format(file_path):
            messagebox.showerror(
                "Hata",
                "Seçilen dosya kelimeler.toml formatında değil.\n\n"
                "Lütfen sadece kelimeler.toml formatındaki dosyaları seçin."
            )
            return
        self.load_specific_file(file_path)

    def load_anki_csv_file(self, file_path):
        """Anki CSV dosyasını kelime listesine yükler."""
        try:
            entries = self.data_loader.load_entries_from_anki_csv(file_path)
        except (OSError, ValueError) as e:
            messagebox.showerror("Hata", f"Anki CSV dosyasından kelime yüklenemedi:\n{e}")
            return
        if not entries:
            messagebox.showwarning("Uyarı", "Anki CSV dosyasında geçerli kelime bulunamadı.")
            return
        self.entries = entries
        self.last_file_path = file_path
        self.save_recent_file(file_path)
        self.on_file_loaded_success()

    def load_quizlet_txt_file(self, file_path):
        """Quizlet TXT dosyasını kelime listesine yükler."""
        try:
            entries = self.data_loader.load_entries_from_quizlet_txt(file_path)
        except (OSError, ValueError) as e:
            messagebox.showerror("Hata", f"Quizlet TXT dosyasından kelime yüklenemedi:\n{e}")
            return
        if not entries:
            messagebox.showwarning("Uyarı", "Quizlet TXT dosyasında geçerli kelime bulunamadı.")
            return
        self.entries = entries
        self.last_file_path = file_path
        self.save_recent_file(file_path)
        self.on_file_loaded_success()

    def load_specific_file(self, file_path: str) -> None:
        """Belirtilen dosya yolundan kelime dosyasını yükler"""
        if file_path and os.path.exists(file_path):
            def on_file_loaded(success):
                if success:
                    # WordDataLoader'dan MainApp'e veri aktar
                    self.entries = self.data_loader.entries
                    self.last_file_path = file_path
                    self.on_file_loaded_success()
            
            self.data_loader.load_from_toml_file(file_path, parent_window=self.root, on_complete=on_file_loaded)

    def on_file_loaded_success(self):
        file_name = os.path.basename(self.last_file_path) if self.last_file_path else "Bilinmeyen dosya"
        self.file_status_label.config(
            text=f"✅ {len(self.entries)} kelime yüklendi: {file_name}",
            fg="#27ae60"
        )
        self.dict_button.config(state="normal")
        self.ai_features_button.config(state="normal")
        # STATS-FIX: Dosya bazlı istatistik takibi - yeni dosya için istatistik dosyasını güncelle
        self.learning_stats.set_current_toml_file(self.last_file_path)
        messagebox.showinfo("Başarılı", f"{len(self.entries)} kelime başarıyla yüklendi!")

    def on_file_loaded_error(self):
        self.file_status_label.config(text="❌ Dosya yüklenemedi", fg="#e74c3c")
        messagebox.showerror("Hata", "Dosya yüklenirken hata oluştu!")

    def on_file_loaded_exception(self, e):
        self.file_status_label.config(text=f"❌ Hata: {str(e)}", fg="#e74c3c")
        messagebox.showerror("Hata", f"Dosya yüklenirken beklenmeyen hata: {str(e)}")

    def auto_load_last_file(self):
        if self.last_file_path and os.path.exists(self.last_file_path):
            self.load_specific_file(self.last_file_path)
        else:
            # Son dosya yoksa otomatik olarak kelimeler.toml yüklemeyi dene
            logger.info("Son dosya bulunamadı, otomatik yükleniyor...")
            if self.data_loader.load_file_automatically():
                self.entries = self.data_loader.entries
                # Otomatik yüklenen dosyayı last_file_path olarak kaydet
                filepath = data_path("kelimeler.toml")
                self.last_file_path = filepath
                self.save_last_file_path(filepath)
                # STATS-FIX: Dosya bazlı istatistik takibi - otomatik yüklenen dosya için stats güncelle
                self.learning_stats.set_current_toml_file(filepath)
                self.on_file_loaded_success()
                logger.info(f"✅ Otomatik yükleme: {len(self.entries)} kelime")
            else:
                logger.info("ℹ️ Otomatik yüklemek için dosya bulunamadı")

    def load_explanation_file(self):
        success = self.explanation_viewer.load_explanations_file()
        if success:
            messagebox.showinfo("Başarılı", "Açıklama dosyası yüklendi!")

    def start_study(self):
        if not self.entries:
            messagebox.showwarning("Uyarı", "Önce bir dosya yükleyin!")
            return
        self.root.withdraw()
        DifficultySelection(self.root, self.entries, explanation_viewer=self.explanation_viewer, data_loader=self.data_loader)

    def load_demo_data(self):
        try:
            import tempfile
            from pathlib import Path

            # Geçici dosyaya yaz — native TOML parser gerektirir gerçek dosya
            tmp = Path(tempfile.gettempdir()) / "kelime_demo.toml"
            tmp.write_text(_DEMO_TOML, encoding="utf-8")

            self.data_loader.last_file_path = str(tmp)
            self.entries = self.data_loader.parse_kelimeler_toml_native(str(tmp))

            if not self.entries:
                # Fallback: universal parser
                self.entries = self.data_loader.parse_toml_content_universal(_DEMO_TOML)

            self.file_status_label.config(
                text=f"✅ Demo veriler yüklendi ({len(self.entries)} kelime)",
                fg="#27ae60",
            )
            self.dict_button.config(state="normal")
            self.ai_features_button.config(state="normal")
            messagebox.showinfo("Başarılı", f"{len(self.entries)} demo kelime yüklendi!")

        except Exception as e:
            messagebox.showerror("Hata", f"Demo veriler yüklenemedi: {e}")

    def open_dictionary_generator(self):
        if not self.entries:
            messagebox.showwarning("Uyarı", "Önce bir dosya yükleyin!")
            return
        DictionaryGenerator(self.root, self.data_loader).show_dictionary_window()

    def show_export_options(self):
        if not self.entries:
            messagebox.showwarning("Uyarı", "Önce bir dosya yükleyin!")
            return
        
        export_window = tk.Toplevel(self.root)
        export_window.title("Export Seçenekleri")
        export_window.geometry("400x300")
        export_window.configure(bg="#f8f9fa")
        
        tk.Label(export_window, text="Dışa Aktarım Formatı Seçin", 
                font=("Arial", 14, "bold"), bg="#f8f9fa").pack(pady=20)
        
        def export_anki():
            file_path = filedialog.asksaveasfilename(
                title="Anki CSV dosyasını kaydet",
                defaultextension=".csv",
                filetypes=[("CSV files", "*.csv")]
            )
            if file_path:
                exporter = DataExporter(self.entries)
                if exporter.export_to_anki(file_path):
                    messagebox.showinfo("Başarılı", f"Anki CSV dosyası kaydedildi:\n{file_path}")
                else:
                    messagebox.showerror("Hata", "Anki CSV dosyası kaydedilemedi!")
            export_window.destroy()
        
        def export_quizlet():
            file_path = filedialog.asksaveasfilename(
                title="Quizlet TXT dosyasını kaydet",
                defaultextension=".txt",
                filetypes=[("Text files", "*.txt")]
            )
            if file_path:
                exporter = DataExporter(self.entries)
                if exporter.export_to_quizlet(file_path):
                    messagebox.showinfo("Başarılı", f"Quizlet TXT dosyası kaydedildi:\n{file_path}")
                else:
                    messagebox.showerror("Hata", "Quizlet TXT dosyası kaydedilemedi!")
            export_window.destroy()
        
        tk.Button(export_window, text="Anki Formatı (CSV)", 
                 command=export_anki, font=("Arial", 12),
                 bg="#3498db", fg="white", width=20, height=2).pack(pady=10)
        
        tk.Button(export_window, text="Quizlet Formatı (TXT)", 
                 command=export_quizlet, font=("Arial", 12),
                 bg="#27ae60", fg="white", width=20, height=2).pack(pady=10)
        
        tk.Button(export_window, text="İptal", command=export_window.destroy,
                 font=("Arial", 11), bg="#e74c3c", fg="white", width=15).pack(pady=10)

    def _has_ai_client(self) -> bool:
        """En az bir AI sağlayıcısı hazır mı?"""
        ai = getattr(self.data_loader, "ai_assistant", None)
        if not ai:
            return False
        has_provider = getattr(ai, "has_available_provider", None)
        if callable(has_provider):
            return has_provider()
        return bool(ai.cohere_client or ai.ollama_client or ai.groq_client or ai.nim_client)

    def open_ai_features(self):
        if not self.entries:
            messagebox.showwarning("Uyarı", "Önce bir dosya yükleyin!")
            return
        
        if not self._has_ai_client():
            messagebox.showwarning("Uyarı", "AI özellikleri için API key ayarlayın!")
            return
        
        current_words = [entry.english for entry in self.entries if hasattr(entry, 'english')]
        AdvancedFeaturesWindow(self.root, self.data_loader.ai_assistant, current_words)

    def open_paragraph_analysis(self):
        """Paragraf bağlam analizi penceresi - dosya yüklemeden çalışır."""
        if not self._has_ai_client():
            messagebox.showwarning("Uyarı", "Paragraf analizi için API key ayarlayın!")
            return

        paragraph_window = tk.Toplevel(self.root)
        paragraph_window.title("Paragraf Bağlam Analizi")
        paragraph_window.geometry("760x700")
        paragraph_window.configure(bg="#f8f9fa")
        build_paragraph_context_ui(
            paragraph_window, self.data_loader.ai_assistant, paragraph_window
        )

    def quick_analysis(self):
        """Hızlı analiz - Cümle analizi penceresini aç"""
        self.open_sentence_analysis()

    def open_analysis_history(self):
        """Kayıtlı cümle analizlerinin listesi ve detay ekranı."""
        window = tk.Toplevel(self.root)
        window.title("📜 Cümle Analizi Geçmişi")
        window.geometry("920x640")
        window.configure(bg="#f8f9fa")

        main_frame = tk.Frame(window, bg="#f8f9fa", padx=15, pady=15)
        main_frame.pack(fill="both", expand=True)

        tk.Label(
            main_frame,
            text="📜 Cümle Analizi Geçmişi",
            font=("Arial", 15, "bold"), bg="#f8f9fa", fg="#2c3e50",
        ).pack(anchor="w")
        info_label = tk.Label(
            main_frame, text="", font=("Arial", 10), bg="#f8f9fa", fg="#7f8c8d",
        )
        info_label.pack(anchor="w", pady=(2, 10))

        content_frame = tk.Frame(main_frame, bg="#f8f9fa")
        content_frame.pack(fill="both", expand=True)

        list_frame = tk.Frame(content_frame, bg="#f8f9fa")
        list_frame.pack(side=tk.LEFT, fill="both", expand=False)
        list_scroll = ttk.Scrollbar(list_frame, orient="vertical")
        analysis_list = tk.Listbox(
            list_frame, width=46, font=("Arial", 10),
            yscrollcommand=list_scroll.set, selectmode=tk.SINGLE, exportselection=False,
        )
        list_scroll.config(command=analysis_list.yview)
        list_scroll.pack(side=tk.RIGHT, fill="y")
        analysis_list.pack(side=tk.LEFT, fill="both", expand=True)

        detail_frame = tk.Frame(content_frame, bg="#f8f9fa")
        detail_frame.pack(side=tk.LEFT, fill="both", expand=True, padx=(12, 0))
        detail_text = scrolledtext.ScrolledText(detail_frame, font=("Arial", 11), wrap="word")
        detail_text.pack(fill="both", expand=True)
        detail_text.insert("1.0", "Soldan bir analiz seçin.")
        detail_text.config(state="disabled")

        state = {"items": []}

        def show_details(index):
            items = state["items"]
            if not (0 <= index < len(items)):
                return
            detail_text.config(state="normal")
            detail_text.delete("1.0", tk.END)
            detail_text.insert("1.0", self.data_loader.format_saved_analysis(items[index]))
            detail_text.config(state="disabled")

        def refresh(select_sentence=None):
            get_all = getattr(self.data_loader, "list_saved_sentence_analyses", None)
            items = get_all() if callable(get_all) else []
            state["items"] = items
            analysis_list.delete(0, tk.END)
            for item in items:
                sentence = " ".join(str(item.get("sentence", "")).split())
                if len(sentence) > 55:
                    sentence = sentence[:55] + "…"
                date = item.get("timestamp") or "tarih yok"
                analysis_list.insert(tk.END, f"{sentence}  —  {date}")
            if items:
                info_label.config(text=f"{len(items)} kayıtlı analiz — birine tıklayınca detay sağda görünür")
            else:
                info_label.config(text="Henüz kayıtlı cümle analizi yok.")
            detail_text.config(state="normal")
            detail_text.delete("1.0", tk.END)
            detail_text.insert("1.0", "Soldan bir analiz seçin." if items else "Kayıtlı analiz yok. Cümle analizi yaptığınızda otomatik kaydedilir.")
            detail_text.config(state="disabled")
            if items:
                target = 0
                if select_sentence is not None:
                    for i, item in enumerate(items):
                        if item.get("sentence") == select_sentence:
                            target = i
                            break
                analysis_list.selection_clear(0, tk.END)
                analysis_list.selection_set(target)
                analysis_list.activate(target)
                show_details(target)

        def on_select(_event=None):
            selection = analysis_list.curselection()
            if selection:
                show_details(selection[0])

        def open_selected():
            selection = analysis_list.curselection()
            if not selection:
                messagebox.showinfo("Bilgi", "Önce listeden bir analiz seçin.", parent=window)
                return
            show_details(selection[0])

        def delete_selected():
            selection = analysis_list.curselection()
            if not selection:
                messagebox.showinfo("Bilgi", "Önce listeden bir analiz seçin.", parent=window)
                return
            item = state["items"][selection[0]]
            sentence = item.get("sentence", "")
            if not messagebox.askyesno(
                "Analizi Sil",
                f"Bu cümle analizini kalıcı olarak silmek istiyor musunuz?\n\nCümle: \"{sentence[:120]}\"",
                parent=window,
            ):
                return
            if self.data_loader.delete_sentence_analysis(item["key"]):
                logger.info(f"🗑️ Geçmişten cümle analizi silindi: {item['key']}")
                refresh()
            else:
                messagebox.showerror("Hata", "Analiz silinemedi. Log dosyasını kontrol edin.", parent=window)

        analysis_list.bind("<<ListboxSelect>>", on_select)
        analysis_list.bind("<Double-Button-1>", lambda _e: open_selected())

        def selected_item():
            selection = analysis_list.curselection()
            if not selection:
                messagebox.showinfo("Bilgi", "Önce listeden bir analiz seçin.", parent=window)
                return None
            return state["items"][selection[0]]

        def export_selected_html():
            item = selected_item()
            if not item:
                return
            file_path = filedialog.asksaveasfilename(
                parent=window,
                title="Analizi HTML olarak kaydet",
                defaultextension=".html",
                initialfile=f"analiz_{item.get('key', 'cumle')}.html",
                filetypes=[("HTML files", "*.html")],
            )
            if not file_path:
                return
            if self.data_loader.export_saved_analysis_to_html(item, file_path):
                messagebox.showinfo("Başarılı", f"HTML dosyası kaydedildi:\n{file_path}", parent=window)
            else:
                messagebox.showerror("Hata", "HTML dosyası kaydedilemedi. Log dosyasını kontrol edin.", parent=window)

        def export_selected_anki():
            item = selected_item()
            if not item:
                return
            file_path = filedialog.asksaveasfilename(
                parent=window,
                title="Kelimeleri Anki CSV olarak kaydet",
                defaultextension=".csv",
                initialfile=f"analiz_{item.get('key', 'cumle')}_anki.csv",
                filetypes=[("CSV files", "*.csv")],
            )
            if not file_path:
                return
            if self.data_loader.export_saved_analysis_to_anki_csv(item, file_path):
                messagebox.showinfo("Başarılı", f"Anki CSV dosyası kaydedildi:\n{file_path}", parent=window)
            else:
                messagebox.showerror("Hata", "Anki CSV dosyası kaydedilemedi. Log dosyasını kontrol edin.", parent=window)

        button_frame = tk.Frame(main_frame, bg="#f8f9fa")
        button_frame.pack(fill="x", pady=(12, 0))
        tk.Button(
            button_frame, text="🔄 Yenile", command=refresh,
            font=("Arial", 10), bg="#95a5a6", fg="white", padx=12, pady=4,
        ).pack(side=tk.LEFT, padx=4)
        tk.Button(
            button_frame, text="🌐 HTML Dışa Aktar", command=export_selected_html,
            font=("Arial", 10), bg="#3498db", fg="white", padx=12, pady=4,
        ).pack(side=tk.LEFT, padx=4)
        tk.Button(
            button_frame, text="🃏 Anki CSV", command=export_selected_anki,
            font=("Arial", 10), bg="#8e44ad", fg="white", padx=12, pady=4,
        ).pack(side=tk.LEFT, padx=4)
        tk.Button(
            button_frame, text="🗑️ Sil", command=delete_selected,
            font=("Arial", 10), bg="#e74c3c", fg="white", padx=12, pady=4,
        ).pack(side=tk.LEFT, padx=4)
        tk.Button(
            button_frame, text="Kapat", command=window.destroy,
            font=("Arial", 10), bg="#34495e", fg="white", padx=12, pady=4,
        ).pack(side=tk.RIGHT, padx=4)

        refresh()

    def show_saved_sentence_analysis(self, saved):
        """Çevrimdışı modda kayıtlı cümle analizini pencerede gösterir."""
        window = tk.Toplevel(self.root)
        window.title("Cümle Analizi (Çevrimdışı)")
        window.geometry("760x600")
        window.configure(bg="#f8f9fa")
        frame = tk.Frame(window, bg="#f8f9fa", padx=15, pady=15)
        frame.pack(fill="both", expand=True)
        tk.Label(
            frame,
            text="📦 Çevrimdışı mod: kayıtlı analiz gösteriliyor",
            font=("Arial", 12, "bold"), bg="#f8f9fa", fg="#e67e22",
        ).pack(anchor="w", pady=(0, 10))
        text = scrolledtext.ScrolledText(frame, font=("Arial", 11), wrap="word")
        text.pack(fill="both", expand=True)
        text.insert("1.0", self.data_loader.format_saved_analysis(saved))
        text.config(state="disabled")

        def export_html():
            file_path = filedialog.asksaveasfilename(
                parent=window,
                title="Analizi HTML olarak kaydet",
                defaultextension=".html",
                initialfile=f"analiz_{saved.get('key', 'cumle')}.html",
                filetypes=[("HTML files", "*.html")],
            )
            if not file_path:
                return
            if self.data_loader.export_saved_analysis_to_html(saved, file_path):
                messagebox.showinfo("Başarılı", f"HTML dosyası kaydedildi:\n{file_path}", parent=window)
            else:
                messagebox.showerror("Hata", "HTML dosyası kaydedilemedi. Log dosyasını kontrol edin.", parent=window)

        button_frame = tk.Frame(frame, bg="#f8f9fa")
        button_frame.pack(pady=(10, 0))
        tk.Button(
            button_frame, text="🌐 HTML Dışa Aktar", command=export_html,
            font=("Arial", 11), bg="#3498db", fg="white", padx=15, pady=5,
        ).pack(side=tk.LEFT, padx=5)
        tk.Button(
            button_frame, text="Kapat", command=window.destroy,
            font=("Arial", 11), bg="#e74c3c", fg="white", padx=20, pady=5,
        ).pack(side=tk.LEFT, padx=5)

    def _translate_sentence_offline(self, sentence):
        """AI sağlayıcısı yokken cümleyi çevrimdışı modelle çevirip sonucu gösterir."""
        win = tk.Toplevel(self.root)
        win.title("Çevrimdışı Çeviri")
        win.geometry("650x380")
        win.configure(bg="#f8f9fa")
        frame = tk.Frame(win, bg="#f8f9fa", padx=20, pady=20)
        frame.pack(fill="both", expand=True)
        status_label = tk.Label(
            frame, text="AI sağlayıcısı yok. Çevrimdışı model kullanılıyor...",
            font=("Arial", 10), fg="#7f8c8d", bg="#f8f9fa",
        )
        status_label.pack(anchor="w", pady=(0, 10))
        tk.Label(
            frame, text="İngilizce Cümle:", font=("Arial", 12, "bold"),
            fg="#2c3e50", bg="#f8f9fa",
        ).pack(anchor="w", pady=(0, 5))
        orig_text = tk.Text(frame, font=("Arial", 11), wrap="word", height=4, bg="#f8f9fa", relief="flat")
        orig_text.pack(fill="x", pady=(0, 15))
        orig_text.insert("1.0", sentence)
        orig_text.config(state="disabled")
        tk.Label(
            frame, text="Türkçe Çeviri:", font=("Arial", 12, "bold"),
            fg="#27ae60", bg="#f8f9fa",
        ).pack(anchor="w", pady=(0, 5))
        tr_text = tk.Text(frame, font=("Arial", 11), wrap="word", height=4, bg="#e8f6f3", relief="flat")
        tr_text.pack(fill="x", pady=(0, 15))

        button_row = tk.Frame(frame, bg="#f8f9fa")
        button_row.pack(pady=(10, 0))

        def copy_translation():
            try:
                text = tr_text.get("1.0", tk.END).strip()
                self.root.clipboard_clear()
                self.root.clipboard_append(text)
            except tk.TclError:
                pass

        tk.Button(
            button_row, text="Kopyala", command=copy_translation, font=("Arial", 11),
            bg="#2980b9", fg="white", padx=20, pady=5,
        ).pack(side=tk.LEFT, padx=5)
        tk.Button(
            button_row, text="Kapat", command=win.destroy, font=("Arial", 11),
            bg="#e74c3c", fg="white", padx=20, pady=5,
        ).pack(side=tk.LEFT, padx=5)

        def show_result(result=None, error=None):
            try:
                if not win.winfo_exists():
                    return
                status_label.config(
                    text="Çevrimdışı çeviri başarısız oldu." if error
                    else "AI sağlayıcısı yok. Çevrimdışı model kullanıldı."
                )
                tr_text.config(state=tk.NORMAL)
                tr_text.delete("1.0", tk.END)
                tr_text.insert("1.0", f"Hata: {error}" if error else (result or ""))
                tr_text.config(state=tk.DISABLED)
            except tk.TclError:
                pass

        def worker():
            try:
                translator = self._get_offline_translator()
                result = translator.translate(sentence)
            except Exception as exc:
                self.root.after(0, lambda msg=str(exc): show_result(error=msg))
                return
            self.root.after(0, lambda res=result: show_result(result=res))

        threading.Thread(target=worker, daemon=True).start()

    def open_sentence_analysis(self):
        """Cümle analizi penceresi - AI'ye gönderir"""
        sentence_window = tk.Toplevel(self.root)
        sentence_window.title("Cümle Analizi")
        sentence_window.geometry("600x400")
        sentence_window.configure(bg="#f8f9fa")
        
        main_frame = tk.Frame(sentence_window, bg="#f8f9fa", padx=20, pady=20)
        main_frame.pack(fill="both", expand=True)
        
        tk.Label(main_frame, text="İngilizce Cümle Analizi", 
                font=("Arial", 16, "bold"), bg="#f8f9fa", fg="#2c3e50").pack(pady=(0, 15))
        
        tk.Label(main_frame, text="Analiz edilecek İngilizce cümleyi yazın:", 
                font=("Arial", 11), bg="#f8f9fa").pack(anchor="w", pady=(0, 5))
        
        sentence_text = scrolledtext.ScrolledText(main_frame, height=6, font=("Arial", 11), wrap="word")
        sentence_text.pack(fill="both", expand=True, pady=(0, 15))
        
        button_frame = tk.Frame(main_frame, bg="#f8f9fa")
        button_frame.pack(fill="x", pady=10)
        
        def analyze_sentence():
            sentence = sentence_text.get("1.0", tk.END).strip()
            if not sentence:
                messagebox.showwarning("Uyarı", "Lütfen bir cümle girin!")
                return

            # Bitişik kelime şüphesi varsa kullanıcıya bildirim gösterilmez.
            # spaCy tespitleri otomatik olarak AI promptuna eklenir.
            
            if not self._has_ai_client():
                # Çevrimdışı: daha önce kaydedilmiş analiz varsa onu göster
                saved = None
                get_saved = getattr(self.data_loader, "get_saved_sentence_analysis", None)
                if callable(get_saved):
                    saved = get_saved(sentence)
                if saved:
                    sentence_window.destroy()
                    self.show_saved_sentence_analysis(saved)
                else:
                    # Kayıtlı analiz yoksa çevrimdışı model ile çevir
                    sentence_window.destroy()
                    self._translate_sentence_offline(sentence)
                return
            
            sentence_window.destroy()
            
            # Yükleme penceresi
            loading = tk.Toplevel(self.root)
            loading.title("AI Analiz Ediyor...")
            loading.geometry("350x120")
            loading.configure(bg="#f8f9fa")
            tk.Label(loading, text="AI cümleyi analiz ediyor...", 
                    font=("Arial", 11), bg="#f8f9fa").pack(expand=True, pady=20)
            loading.update()
            
            def perform_analysis():
                result = None
                error_msg = None
                
                def _finish():
                    # Loading'i her koşulda kapat
                    try:
                        if loading.winfo_exists():
                            loading.destroy()
                    except tk.TclError:
                        pass

                    if error_msg:
                        messagebox.showerror("Hata", f"Analiz sırasında hata oluştu: {error_msg}")
                        return

                    try:
                        EnhancedTableViewer(self.root, table_html="", sentence=result, data_loader=self.data_loader, save_on_confirm=True, parent_app=self)
                    except Exception as e:
                        messagebox.showerror("Hata", f"Analiz gösterilemedi: {e}")
                
                try:
                    result = self.data_loader.ai_assistant.generate_enhanced_sentence_analysis(sentence)
                    if result is None:
                        error_msg = "Cümle analizi başarısız oldu. AI'dan geçerli yanıt alınamadı. Lütfen tekrar deneyin veya farklı bir cümle deneyin."
                        logger.error("Cümle analizi başarısız: AI'dan geçerli yanıt alınamadı (cümle: %r)", sentence)
                    elif "Hata:" in result:
                        error_msg = "AI analizi alınamadı!"
                        logger.error("Cümle analizi AI hatası döndürdü: %s", result[:500])
                except Exception as e:
                    error_msg = str(e)
                    # Pencereye gösterilen hata mutlaka log dosyasına da yazılmalı
                    logger.error("Cümle analizi sırasında istisna: %s", e, exc_info=True)
                finally:
                    self.root.after(0, _finish)
            
            threading.Thread(target=perform_analysis, daemon=True).start()
        
        def clear_text():
            sentence_text.delete("1.0", tk.END)
        
        tk.Button(button_frame, text="Analiz Et", command=analyze_sentence,
                 font=("Arial", 11), bg="#27ae60", fg="white", padx=20).pack(side=tk.LEFT, padx=5)
        
        tk.Button(button_frame, text="Temizle", command=clear_text,
                 font=("Arial", 11), bg="#95a5a6", fg="white", padx=20).pack(side=tk.LEFT, padx=5)
        
        tk.Button(button_frame, text="İptal", command=sentence_window.destroy,
                 font=("Arial", 11), bg="#e74c3c", fg="white", padx=20).pack(side=tk.RIGHT, padx=5)
        
        # Örnek cümleler
        example_frame = tk.LabelFrame(main_frame, text="Örnek Cümleler", 
                                    font=("Arial", 10, "bold"), bg="#f8f9fa")
        example_frame.pack(fill="x", pady=(10, 0))
        
        examples = [
            "The students are studying hard for their final exams.",
            "She would have gone to the party if she had known about it.",
            "Despite the heavy rain, the hikers continued their journey."
        ]
        
        for example in examples:
            example_btn = tk.Button(example_frame, text=example, 
                                  font=("Arial", 9), bg="#e8f4fd", fg="#2c3e50",
                                  command=lambda e=example: (sentence_text.delete("1.0", tk.END), sentence_text.insert("1.0", e)),
                                  anchor="w", justify="left")
            example_btn.pack(fill="x", pady=2, padx=5)

    def show_debug(self):
        if not self.entries:
            messagebox.showinfo("Debug", "Henüz dosya yüklenmedi!")
            return
        
        debug_window = tk.Toplevel(self.root)
        debug_window.title("Debug: Dosya İçeriği")
        debug_window.geometry("800x600")
        
        text_widget = scrolledtext.ScrolledText(debug_window, wrap="word", font=("Arial", 10))
        text_widget.pack(fill="both", expand=True, padx=10, pady=10)
        
        debug_info = f"Toplam {len(self.entries)} kelime yüklendi:\n\n"
        for i, entry in enumerate(self.entries[:50], 1):  # İlk 50 kelime
            debug_info += f"{i}. {entry.english} = {entry.turkish}\n"
            debug_info += f"   Cümle: {entry.sentence}\n"
            if hasattr(entry, 'turkish_sentence') and entry.turkish_sentence:
                debug_info += f"   Türkçe: {entry.turkish_sentence}\n"
            debug_info += "\n"
        
        if len(self.entries) > 50:
            debug_info += f"... ve {len(self.entries) - 50} kelime daha\n"
        
        text_widget.insert("1.0", debug_info)
        text_widget.config(state="disabled")

    def run(self):
        self.root.mainloop()

if __name__ == "__main__":
    app = MainApp()
    # HATA 33 DÜZELTMESİ: Sadece debug/develop modunda parser testini başlat
    # Production'da bu satır yoruma alınmalı veya kaldırılmalı
    # app.auto_test_parsers()  # Parser testini başlat - SADECE DEBUG
    app.run()