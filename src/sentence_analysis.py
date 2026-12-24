"""Kelime Öğren - kayıtlı cümle analizi (geçmiş) yardımcıları (mixin)."""

import csv
import os
import re
import time

try:
    import tomllib as tomli
except ImportError:
    import tomli

from .analysis import (
    _spacy_helper,
    extract_chunks_from_analysis,
    extract_sentence_elements_from_analysis,
)
from .common import (
    _sentence_analysis_lock,
    _sentence_key,
    _toml_str,
    build_analysis_html,
    data_path,
    logger,
)


class SentenceAnalysisMixin:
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

