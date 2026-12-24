"""Kelime Öğren - TOML ayrıştırma ve onarım yardımcıları (mixin)."""

import re
import time
from typing import List, Optional

try:
    import tomllib as tomli
except ImportError:
    import tomli

from .common import logger
from .models import WordEntry


class TomlParsingMixin:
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

    def _is_header_or_separator_row(self, english: str, turkish: str, sentence: str) -> bool:
        """Header ve separator satırlarını tespit eder"""
        
        # Boş alan kontrolü
        if not english or not turkish:
            return True
        
        english_lower = english.lower().strip()
        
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

