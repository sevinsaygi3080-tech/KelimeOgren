"""Kelime Öğren - veri yükleme, istatistik ve yedekleme."""

import csv
import hashlib
import json
import os
import re
import threading
import time
import tkinter as tk
from tkinter import filedialog, messagebox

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
)
from .models import WordEntry
from .pronunciation import PronunciationMixin
from .recent_files import RecentFilesMixin
from .sentence_analysis import SentenceAnalysisMixin
from .toml_parse import TomlParsingMixin
from .common import (
    data_path,
    logger,
)

_STATS_RESERVED_KEYS = frozenset({'_streak', '_last_study_date', 'session_words'})



class WordDataLoader(PronunciationMixin, RecentFilesMixin, SentenceAnalysisMixin, TomlParsingMixin):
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


__all__ = ["WordDataLoader"]
